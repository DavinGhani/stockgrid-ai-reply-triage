import csv
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

WEBHOOK_URL = "http://localhost:5678/webhook/stockgrid-reply"
CSV_CANDIDATES = [Path("data/stockgrid_initial_prospects_12.csv")]
DELAY_SECONDS = 5  # Menjaga batas aman Free Tier Gemini API (15 RPM)


def load_test_cases() -> list[dict]:
    csv_path = next((p for p in CSV_CANDIDATES if p.exists()), None)
    if not csv_path:
        raise FileNotFoundError(
            "File CSV prospek tidak ditemukan di folder ini. "
            "Pastikan 'stockgrid_initial_prospects_12.csv' berada di folder yang sama."
        )

    cases = []
    with csv_path.open(mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cases.append(
                {
                    "company": row["Company Name"],
                    "expected_intent": row["test_expected_intent"],
                    "payload": {
                        "sender_email": row["Email"],
                        "subject": row["test_reply_subject"],
                        "reply_body": row["test_reply_body"],
                    },
                }
            )

    # Skenario edge-case: email pengirim belum terdaftar di HubSpot
    cases.append(
        {
            "company": "Unknown Sender (Edge Case)",
            "expected_intent": "UNKNOWN_SENDER_ALERT",
            "payload": {
                "sender_email": "it.ops@nusantaracargo.id",
                "subject": "Re: Tanya integrasi API gudang",
                "reply_body": "Halo, email penawaran tadi di-forward oleh tim procurement kami. Bisa minta dokumentasi API-nya?",
            },
        }
    )
    return cases


def send_reply(payload: dict) -> tuple[int, str]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        WEBHOOK_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="ignore")


def main() -> None:
    test_cases = load_test_cases()
    total = len(test_cases)
    print(f"Memulai simulasi {total} balasan email masuk ke {WEBHOOK_URL}...\n")

    for idx, item in enumerate(test_cases, start=1):
        status, _ = send_reply(item["payload"])
        print(
            f"[{idx:02d}/{total:02d}] {item['company']} "
            f"| Target: {item['expected_intent']} "
            f"| HTTP Status: {status}"
        )
        if idx < total:
            time.sleep(DELAY_SECONDS)

    print("\nSelesai! Periksa tab 'Executions' di n8n, papan Deals di HubSpot, dan channel Discord.")


if __name__ == "__main__":
    main()