# StockGrid — AI Outbound Reply Triage & CRM Deal Stage Agent

![n8n](https://img.shields.io/badge/Orchestration-n8n%20Self--Hosted-EA4B71?logo=n8n&logoColor=white)
![Google Gemini](https://img.shields.io/badge/LLM-Gemini%203.5%20Flash%20Lite-4285F4?logo=google&logoColor=white)
![HubSpot CRM](https://img.shields.io/badge/CRM-HubSpot%20REST%20API%20v3-FF7A59?logo=hubspot&logoColor=white)
![Docker](https://img.shields.io/badge/Runtime-Docker%20Compose-2496ED?logo=docker&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)
![Zero Cost](https://img.shields.io/badge/Infrastructure-100%25%20Free%20Tier-2EA44F)

An event-driven **Middle-of-Funnel (MoFu) Go-to-Market (GTM) automation workflow** built with **self-hosted n8n**, **Google Gemini (`gemini-3.5-flash-lite`)**, **HubSpot CRM REST API v3**, and **Discord**.

Designed as a companion to [`fakturflow-gtm-pipeline`](https://github.com/DavinGhani/fakturflow-gtm-pipeline) (which handles Top-of-Funnel account qualification via Python and GitHub Actions), this repository addresses the **inbound reply triage and deal-progression bottleneck**. When a simulated prospect replies to an outbound sequence, the workflow hydrates account context from HubSpot, classifies buyer intent via schema-enforced JSON output, mutates CRM deal stages automatically, and dispatches tailored Bahasa Indonesia response drafts to Discord for **Human-in-the-Loop (HITL)** approval.

---

## Business Scenario: StockGrid

**StockGrid** is a simulated Indonesian B2B SaaS platform providing **Omnichannel Inventory & Warehouse Management** ($2,400–$4,800 ACV) for D2C brands and FMCG distributors managing multi-warehouse stock across Shopee, Tokopedia, TikTok Shop, and B2B wholesale channels.

| Tier | Annual Contract Value (ACV) | Operational Capacity & Scope |
| :--- | :--- | :--- |
| **Starter** | `$2,400 / year` | Up to 2 warehouses, 1,000 SKUs, real-time marketplace stock sync. |
| **Growth** | `$3,600 / year` | Up to 3 warehouses, 3,000 SKUs, batch/FEFO expiry & serial number tracking. |
| **Enterprise** | `$4,800+ / year` | 4+ warehouses, unlimited SKUs, two-way Accurate / Jurnal ERP integration. |

In manual outbound workflows, SDRs lose response velocity cross-referencing CRM records, updating pipeline stages, and writing contextual replies across heterogeneous responses (demo requests, pricing/ERP inquiries, competitor objections against Jubelio or Odoo, contract timing delays, and opt-outs). This pipeline automates context retrieval, intent classification, CRM updates, and draft generation at **$0 infrastructure cost**.

---

## End-to-End Architecture & Data Flow

```mermaid
flowchart LR
    A[POST /webhook/stockgrid-reply] --> B[HubSpot: Search Contact]
    B --> C{Contact Found?\ntotal > 0}
    C -- False --> D[Discord: Unknown Sender Alert]
    C -- True --> E[HubSpot: Get Associations\ndeals, companies]
    E --> F[HubSpot: Get Company\nwarehouse_context]
    F --> G[HubSpot: Get Deal\ndealstage, reply_intent]
    G --> H[Gemini 3.5 Flash Lite\nStructured JSON Output]
    H --> I[Code Node: Parse AI Decision]
    I --> J[HubSpot: PATCH Deal\ndealstage & reply_intent]
    J --> K{Switch: Route by Urgency}
    K -- High --> L[Discord: Hot Lead Approval]
    K -- Medium --> M[Discord: Medium Lead Approval]
    K -- Fallback / Low --> N[Discord: Low Priority / Opt-Out]
```

### Step-by-Step Execution Flow (12 Nodes)

1. **Stage 1 — Webhook Ingress & Contact Lookup:**
   * **`Webhook` (`POST /webhook/stockgrid-reply`)** accepts incoming JSON payloads containing `sender_email`, `subject`, and `reply_body`, responding immediately (`200 OK`) to decouple ingestion from downstream LLM latency.
   * **`HubSpot - Search Contact`** queries `POST /crm/v3/objects/contacts/search` using an exact `EQ` filter on `email` to retrieve `firstname`, `lastname`, `email`, and `jobtitle`.
   * **`Contact Found?` (`IF`)** checks whether `total > 0`. Unrecognized senders immediately branch to **`Discord - Unknown Sender`** without consuming downstream HubSpot or Gemini API quota.
2. **Stage 2 — CRM Context Hydration:**
   * **`HubSpot - Get Associations`** resolves linked `companies` and `deals` record IDs for the matched contact (`GET /crm/v3/objects/contacts/{id}?associations=deals,companies`).
   * **`HubSpot - Get Company`** fetches `name`, `domain`, `industry`, and the custom property `warehouse_context` (warehouse count, SKU volume, active marketplaces, and current ERP/OMS stack).
   * **`HubSpot - Get Deal`** fetches `dealname`, `dealstage`, `amount`, and `reply_intent` to establish baseline pipeline state.
3. **Stage 3 — Playbook-Grounded LLM Triage & Drafting:**
   * **`Gemini - Classify & Draft Reply`** sends the combined product playbook, company `warehouse_context`, and incoming email text to `gemini-3.5-flash-lite` (`temperature: 0.2`) with a strict `responseSchema` enforcing `application/json` output.
   * **`Parse AI Decision` (JavaScript `Code` node)** extracts and parses `candidates[0].content.parts[0].text` into top-level JSON fields (`intent_category`, `target_deal_stage`, `urgency`, `summary_note`, and `draft_reply`).
4. **Stage 4 — Deterministic CRM Mutation:**
   * **`HubSpot - Update Deal`** executes `PATCH /crm/v3/objects/deals/{id}`, atomically updating `dealstage` and writing the classified category to the custom property `reply_intent`.
5. **Stage 5 — Urgency-Based Human-in-the-Loop Routing:**
   * **`Route by Urgency` (`Switch`)** inspects `urgency` (`High`, `Medium`, or `Fallback/Low`) and dispatches a formatted triage card—including AI summary, target stage transition, direct HubSpot record link, and a copy-ready Bahasa Indonesia email draft—to the corresponding Discord webhook node.

---

## Intent Classification & CRM Routing Matrix

| `intent_category` | Triggering Prospect Signal | Target HubSpot `dealstage` | Urgency Route | Automated Downstream Behavior |
| :--- | :--- | :--- | :--- | :--- |
| **`INTERESTED_DEMO`** | Requests a demo or discovery call (explicitly prioritized when combined with competitor or timing context). | `appointmentscheduled` | `High` | Advances deal stage, logs intent, sends Hot Lead approval card to Discord. |
| **`PRICING_INQUIRY`** | Asks for annual rate cards, user licensing, or Accurate/Jurnal integration details. | `presentationscheduled` | `High` | Recommends matching pricing tier ($2.4k–$4.8k) in draft reply and advances deal stage. |
| **`OBJECTION_COMPETITOR`** | Cites active usage of Jubelio or custom Odoo inventory modules. | `qualifiedtobuy` | `Medium` | Preserves pipeline stage and drafts differentiated positioning reply for SDR review. |
| **`TIMING_LATER`** | Locked into an existing vendor contract or undergoing warehouse relocation. | `qualifiedtobuy` | `Medium` | Keeps deal active and drafts polite next-quarter follow-up confirmation. |
| **`UNSUBSCRIBE`** | Requests removal from outbound follow-up sequences. | `closedlost` | `Low` | Moves deal to Closed Lost and flags `reply_intent = UNSUBSCRIBE`. |

---

## Tech Stack & Free-Tier Engineering Tradeoffs

| Layer | Tool / Service | Free-Tier Constraint | Architectural Workaround |
| :--- | :--- | :--- | :--- |
| **Workflow Orchestrator** | **n8n Community Edition** (Docker) | n8n Cloud requires paid plans after a 14-day trial. | Self-hosted locally via Docker Compose with persistent volume (`n8n_data`) for unlimited free workflow executions. |
| **LLM Inference** | **Google Gemini API** (`gemini-3.5-flash-lite`) | Free tier capped at 15 Requests Per Minute (RPM). | Enforced deterministic `responseSchema` JSON output (`temperature: 0.2`) and paced batch replay at 5-second intervals. |
| **CRM System of Record** | **HubSpot CRM Free** (REST API v3) | Native CRM workflow automation is locked behind paid tiers; 1 pipeline limit on Free. | Built external orchestration in n8n via Private App Bearer token, isolating records with `[StockGrid]` prefixes and 2 custom properties (`warehouse_context`, `reply_intent`). |
| **Approval Interface** | **Discord Webhooks** | 30 messages/minute rate limit per webhook. | Split alerts across 3 urgency tiers (`High`, `Medium`, `Low`) plus an unknown-sender fast-path alert with copy-ready reply blocks. |
| **CI Guardrails** | **GitHub Actions** | Cloud runners cannot reach local `localhost:5678` directly. | Configured CI (`ci_validation.yml`) to validate exported workflow JSON structure, scan for leaked secrets/webhooks, and verify CSV schema integrity on push. |

---

## Empirical Verification & Visual Evidence

The published production workflow was tested against **13 deterministic test cases** (`12` seeded Indonesian B2B accounts + `1` unregistered sender edge case) via `simulate_replies.py`:

* **100% Execution Completion (`13/13` Succeeded):** All webhook requests completed cleanly in n8n Production (`Published`) mode with zero HTTP 429 rate-limit errors.
* **Measured Latency Profile:**
  * *Unknown-Sender Fast Path (`it.ops@nusantaracargo.id`):* **`1.063s`** (terminates immediately after Contact Search).
  * *Full End-to-End Enrichment + LLM + CRM Patch:* **`5.961s – 9.949s`** per reply.
* **Multi-Intent Prioritization:** *CV Sumber Segar Distribusi* (mentioning both an expiring legacy contract and a request for a technical demo) was correctly classified as `INTERESTED_DEMO` and promoted to `Appointment Scheduled`.
* **Playbook-Grounded Tier Sizing:** *PT Cahaya Tekstilindo* (3 warehouses, 2,500 SKUs) automatically received a draft recommending the **Growth Tier ($3,600/year)**.
* **Automated Opt-Out Hygiene:** *PT Kilau Kosmetika* and *Rimba Outdoor Gear* were classified as `UNSUBSCRIBE` and moved to `Closed Lost` in HubSpot.

### 1. n8n Production Execution Logs & Workflow Graph
![n8n Execution Logs](assets/n8n_execution_logs.png)

### 2. HubSpot CRM Deals State (`Deal Stage` & `Reply Intent`)
![HubSpot Deals List](assets/hubspot_deals_list.png)

### 3. Discord Human-in-the-Loop Triage & Draft Approval Cards

| High Priority (`INTERESTED_DEMO` / `PRICING_INQUIRY`) | Medium Priority (`OBJECTION_COMPETITOR` / `TIMING_LATER`) | Low Priority (`UNSUBSCRIBE`) |
| :---: | :---: | :---: |
| ![High Priority Alert](assets/discord_high_priority.png) | ![Medium Priority Alert](assets/discord_medium_priority.png) | ![Low Priority Alert](assets/discord_low_priority.png) |

---

## Repository Structure

```text
stockgrid-ai-reply-triage/
├── .github/
│   └── workflows/
│       └── ci_validation.yml                  # Automated JSON, secret leak & CSV schema checks
├── assets/
│   ├── n8n_execution_logs.png                 # Production workflow graph & execution run logs
│   ├── hubspot_deals_list.png                 # HubSpot Sales Pipeline Deal Stage & Reply Intent sync
│   ├── discord_high_priority.png              # High-urgency Discord approval card (Demo / Pricing)
│   ├── discord_medium_priority.png            # Medium-urgency Discord approval card (Objection / Timing)
│   └── discord_low_priority.png               # Low-urgency Discord notification (Unsubscribe)
├── data/
│   └── stockgrid_initial_prospects_12.csv     # 12 simulated Indonesian B2B accounts + reply test payloads
├── workflows/
│   └── stockgrid_reply_triage_workflow.json   # Sanitized n8n workflow export
├── docker-compose.yml                         # Local self-hosted n8n container definition
├── simulate_replies.py                        # Inbound email reply batch simulator (13 test cases)
└── README.md
```

---

## Quickstart & Local Reproduction

1. **Start Local n8n via Docker Compose:**
   ```bash
   docker compose up -d
   ```
   Open `http://localhost:5678`, complete local owner setup, and import `workflows/stockgrid_reply_triage_workflow.json`.

2. **Configure Credentials in n8n:**
   * **`HubSpot Private App`** (*Header Auth*): `Authorization: Bearer <YOUR_HUBSPOT_PAT>` (scopes: `crm.objects.contacts`, `crm.objects.companies`, `crm.objects.deals` read/write).
   * **`Google Gemini API`** (*Header Auth*): `x-goog-api-key: <YOUR_GEMINI_API_KEY>`.
   * Replace `YOUR_DISCORD_WEBHOOK_URL` in the four Discord HTTP Request nodes (`Discord - Unknown Sender`, `Discord - Hot Lead Approval`, `Discord - Medium Lead Approval`, `Discord - Low Lead Approval`) with your Discord channel webhook URL.

3. **Seed HubSpot CRM & Publish Workflow:**
   * Create custom properties `warehouse_context` (Company, multi-line text) and `reply_intent` (Deal, single-line text) in HubSpot.
   * Import `data/stockgrid_initial_prospects_12.csv` into HubSpot (mapping Company, Contact, and Deal objects; ignore `test_*` columns).
   * Click **Publish** in the top-right corner of the n8n workflow editor.

4. **Run the Inbound Reply Simulator:**
   ```bash
   python simulate_replies.py
   ```

---

## Simulation Boundaries & Limitations 

To maintain strict engineering transparency, the following boundaries apply to this prototype:

1. **Simulated Webhook Ingress (No Live Mail Server / ESP Integration):** Because this project runs on $0 infrastructure without a paid corporate domain, Google Workspace/Microsoft 365 inbox, or third-party email sequencer (e.g., Instantly, Smartlead), inbound emails are replayed deterministically via `simulate_replies.py` rather than ingested from real IMAP polling or ESP reply webhooks.
2. **Small Synthetic Evaluation Corpus (`N = 13`):** Accuracy and routing behavior were verified against 12 handcrafted Indonesian B2B prospect replies plus 1 unknown-sender edge case. While sufficient to validate end-to-end orchestration and schema contracts, this sample size does not represent statistically significant production traffic, noisy quoted email threads, forwarded chains, or out-of-office auto-responders.
3. **Localhost Exposure Constraint:** Deploying n8n on `localhost:5678` restricts webhook accessibility to the local host machine. Receiving external webhooks from cloud email providers in production would require exposing the instance behind a reverse proxy with TLS or a secure tunnel (e.g., Cloudflare Tunnel) plus webhook signature verification.
4. **Single-Record Association Assumption:** The workflow resolves `associations.companies.results[0]` and `associations.deals.results[0]`. In enterprise CRM environments where a single contact is associated with multiple historical or concurrent deals, additional filtering by pipeline or open deal status would be required to prevent updating an unintended deal record.
5. **LLM Non-Determinism & Human-in-the-Loop Safeguard:** Although `responseSchema` and `temperature: 0.2` enforce structural JSON compliance, subtle sarcasm, ambiguous multi-topic replies, or edge-case technical questions outside the prompt playbook can still produce suboptimal intent classifications. Accordingly, the system intentionally halts at Discord approval cards rather than autonomously dispatching emails to external prospects.
