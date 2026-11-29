# SlimmeKoppen — Zonder Hoofdpijn

A Dutch website for SME owners with a **live demo of a digital employee**. A visitor enters their website and a customer inquiry, quote request or document. The agent researches the company, does the work and streams every step into a live execution log. It then delivers a usable result, and a personalised ROI calculator leads into booking a call.

Styling is shared with FireDontHire: Plus Jakarta Sans, the orange gradient, white cards and the laptop hero.

```
web/     Next.js 16 site (Dutch UI): landing, live demo, ROI calculator, pricing, contact
agent/   Python service: LangGraph agent + Starlette API + SSE, PostgreSQL for runs/events/leads
deploy/  systemd units + nginx site
scripts/ after-deploy.sh (runs on the server)
```

## How a demo run works

```
browser ──POST /agent/runs (website, task, text, file)──▶ agent
browser ◀──SSE /agent/runs/{id}/events (live log)──────── agent
                                                           │
   intake → [read_document: Docling] → research_company: Crawl4AI (+httpx fallback)
          → [research_competitors: search + crawl]  (research task only)
          → analyze → execute → review ⟲ (max 1 revision) → finalize (result + ROI)
```

- **Tasks:** `inquiry` (reply email in the company's tone), `quote` (line items; prices from the website or marked *indicatief*; totals and 21% VAT are **computed in Python**, not by the LLM), `document` (structured extraction + action points), `research` (company and competitor report).
- **Live log:** every node emits `step / log / fact / source / warn / result / roi / done` events. They are persisted in `demo_events`, and the stream resumes by `Last-Event-ID` after a reconnect or a restart.
- **Leads:** `POST /agent/leads` stores the lead together with the `run_id` and the ROI figures the visitor saw. List them with `curl -H "Authorization: Bearer $ADMIN_TOKEN" https://slimmekoppenzonderkoppijn.nl/agent/admin/leads`.

### Guardrails built in (public demo)
- SSRF guard: only public http(s) hosts on ports 80/443; the hostname is resolved and private, loopback or link-local IPs are refused.
- Rate limit per hashed IP (5 runs/hour), a global concurrency cap (3) with a visible queue, a 240 s hard timeout and an 8 MB upload cap.
- Website and document text are wrapped as `<bron>` data, and the system prompt tells the model to ignore any instructions inside it (prompt-injection hygiene). `<think>` output is stripped.
- Uploads are deleted right after conversion. Demo runs are purged after `RETENTION_DAYS` (14); leads are kept. Raw IPs are never stored.

## Local development

```bash
# agent
cd agent
python3 -m venv .venv && . .venv/bin/activate
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
crawl4ai-setup                        # installs the headless browser
cp .env.example .env                  # set DEEPINFRA_API_KEY; leave DATABASE_URL empty for in-memory
set -a; . ./.env; set +a
uvicorn app.main:app --reload --port 8010

# web (second terminal) — /agent/* is rewritten to :8010
cd web && npm install && npm run dev   # http://localhost:3047

# smoke test without API key or heavy deps (fake LLM + fake web)
cd agent && python -m tests.smoke
```

## Deployment (same pattern as FireDontHire)

One-time on the server (`diskreta18`):

```bash
mkdir -p /srv/slimmekoppen/agent /srv/slimmekoppen/web
sudo -u postgres createuser slimmekoppen -P && sudo -u postgres createdb -O slimmekoppen slimmekoppen
cp agent/.env.example /srv/slimmekoppen/agent/.env    # fill in DEEPINFRA_API_KEY, DATABASE_URL, IP_SALT, ADMIN_TOKEN
cp deploy/slimmekoppen-*.service /etc/systemd/system/ && systemctl daemon-reload
systemctl enable slimmekoppen-agent slimmekoppen-web
cp deploy/nginx-slimmekoppen.conf /etc/nginx/sites-available/slimmekoppen
ln -s ../sites-available/slimmekoppen /etc/nginx/sites-enabled/ && nginx -t && systemctl reload nginx
certbot --nginx -d slimmekoppenzonderkoppijn.nl -d www.slimmekoppenzonderkoppijn.nl
```

GitHub: add the secrets `SSH_KEY` and `SSH_HOST` (the same values as firedonthire). Optional variables: `NEXT_PUBLIC_BOOKING_URL` (Calendly/Cal.com link), `NEXT_PUBLIC_CONTACT_EMAIL`.
### CI/CD

| Workflow | When | What | Cost |
|---|---|---|---|
| **Test, build & deploy** (`deploy.yml`) | every push to `main` | agent smoke/unit test (fake LLM + fake web), type check, `next build`, rsync, `scripts/after-deploy.sh` (restart + local health, routing and admin checks) | ~3–5 min, no LLM calls |
| **Live E2E (pre-release)** (`e2e.yml`) | manually, before a production release | probes (LLM speed, TenderNed/TED) · browser click-test of every skin · real wizard runs · step 1 + all 13 demos on the server | ~15–20 min, ≈ 20 LLM runs |

Run the E2E suite before a release: Actions → *Live E2E (pre-release)* → Run workflow, or

```bash
gh workflow run e2e.yml                                  # everything
gh workflow run e2e.yml -f all_demos=false               # click-test + wizard runs only
gh workflow run e2e.yml -f real_demos=false -f all_demos=false   # buttons/links only, no LLM
gh workflow run e2e.yml -f demo_site=hago.nl             # all demos against another company
```

Results are written to the run summary (no need to read logs). Both workflows share the `live-site` concurrency group, so a test run never overlaps a deploy. `after-deploy.sh` installs Python deps only when `requirements.txt` changed (the first run is slow: Docling + Chromium).

Skins: the bare domain (and `www.` or any unknown subdomain) shows `default`, the original orange SlimmeKoppen look with the laptop hero; `sanne.`, `henk.`, `noor.` and `felix.` (German) subdomains pick the other looks. Leads and runs record the skin in `source`/`utm.skin`. Locally: `henk.localhost:3047` or `SKIN=henk npm run dev`.

Ports: web **3047**, agent **8010**. Change them in the two services and the nginx file if they are taken.

## Not production-ready yet (deliberately out of MVP scope)
- GDPR for paying customers: DPA (verwerkersovereenkomst), an EU-hosted model/region choice, a data retention policy per customer.
- Customer-specific integrations (mailbox, agenda, accounting) and approval flows.
- Admin dashboard for leads (the API endpoint exists; FireDontHire's dashboard can be reused).
- Redirect targets of crawled pages are not re-checked against the SSRF guard (start host is).
