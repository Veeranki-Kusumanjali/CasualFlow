# Casual Flow — Customer Journey Intelligence & Recovery Studio

**Explainable AI-driven customer journey intelligence, adaptive recovery and research sandbox**

Casual Flow is the renamed full continuation of FrictionIQ 5.0 (originally JourneyIQ Studio). It retains all 26 workspace pages, eight research modules, automation center, integrations, SQLite journey/recovery workflows, and guest access. The new release adds email-based accounts, profile details, and a redesigned authentication experience.

## Start in VS Code (Windows)

1. Extract the ZIP into a new folder. Open the extracted **CasualFlow** directory in VS Code.
2. Run `python app.py --port 8001` in PowerShell. No pip/npm installation is needed for runtime (Python 3.9+).
3. Open http://localhost:8001. The sign-in and create-account screen appears by default. Keep the terminal running. Do not use Live Server.
4. Stop a previous server with Ctrl+C if it is using port 8001. Alternatively use `python app.py --port 8080`.
5. Account and workspace databases are created automatically under `data/workspaces/`. The archive contains no database or secrets. To reuse a legacy local data file, back it up and use `--local-demo --db PATH`; see account docs for migration.

## Five-minute walkthrough

- Open **Demo lab** and run a payment or shipping scenario.
- Open a journey's detail panel and choose **Compare recovery interventions**, or select **RecoveryIQ** in the sidebar.
- Inspect the synthetic treatment/control estimates, uncertainty and cost. Select an action and queue it.
- Open **Automation center**. Approve it, then choose **Run now (demo)** to advance a scheduled simulation without waiting hours. An actual background scheduler checks due jobs every five seconds while the server runs.
- Inspect generated support tickets, CRM activity, coupon records or the integration event stream. Enable a second contact and choose a short follow-up delay to demonstrate scheduled follow-up.
- Experiment with campaign budget and limits under Automation center, then review **ProfitGuard**.
- Open **ExperimentIQ** and run an independent 3-arm synthetic trial. Open **LearnLoop** to add a training batch, then compare new evaluation results with identical evaluation seed and configuration. Open **TrustGuard** for governance and audit history.

## What is implemented

| Research module | Actual implementation |
|---|---|
| RecoveryIQ | Balanced randomized synthetic training data; stratum-level treatment/control rates, uplift, approximate intervals, ranked net gain |
| TimingIQ | Discrete action delays (0, 60, 1440 minutes); Kaplan–Meier remaining-unconverted curves from right-censored synthetic times |
| ProfitGuard | Multiple-choice knapsack on the top 40 unqueued high-risk eligible journeys, rounded-up INR 20 units, conservative reservations, budget/discount/margin guard |
| FrictionDNA | Actual workspace sequence variants, directly-follows edges, co-occurring text and event signals, keyword evidence |
| WhatIfIQ | Synthetic cohort-level counterfactual treatment/control comparison, intervals and expected net gain; not individual causal proof |
| LearnLoop | Versioned, independently seeded batch training; immutable base training seed; persisted batch lineage, explicit evaluation |
| ExperimentIQ | Persisted independently seeded randomized synthetic three-policy simulation, per-arm rates, incremental effect, approximate intervals, exploratory two-proportion test, net profit per case |
| TrustGuard | Consent switch (demo), channel gates, approval mode, frequency and budget caps, audit logs, non-sensitive friction-group coverage diagnostic; no demographic fairness claims |

| Business automation | Implementation status |
|---|---|
| Abandoned-cart email | Persistent scheduled simulated email action and message payload; SMTP explicit test adapter |
| WhatsApp recovery | Scheduled simulated message; HTTPS webhook test adapter (configure your provider/n8n flow) |
| Support ticket | Local persistent ticket creation and resolve operation; HTTPS connector test adapter |
| Personalized discount | Locally generated demo-only code, 5%/10% treatment options, budget/margin/discount constraints |
| CRM | Local persistent journey interaction ledger, purchase-observed update; HTTPS connector test adapter |
| Recovery triggers | Explicit abandon events / scenarios automatically queue chosen action when enabled |
| Follow-up scheduling | Bounded second touch; configurable delay, approval, purchase cancellation, persistent background scheduler |
| n8n / Automation Anywhere | Simulated JSON event stream at /api/automation/events, configured HTTPS connectivity tests and event schema (requires external workflow mapping) |

**Customer communications and purchases are simulated.** Live customer channels, real discounts, outside ticket/CRM writes, true demographic fairness analysis and real-world causal validation are not configured or proven. A real test connector can accept a test request only when local administrator mode and explicit server environment configuration are enabled. No routine simulation calls an external provider.

## Local connector tests

Read [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md). No external credentials are bundled. No outbound transport is enabled by default. Do not enter real customer contact data in this demo. Real messaging requires service credentials and permissions, platform-approved templates where applicable, consent, unsubscribes and appropriate compliance controls.

## Research design and evaluation

Read [docs/RESEARCH_BLUEPRINT.md](docs/RESEARCH_BLUEPRINT.md) for assumptions, equations, experiment design, limitations and references. Raw observational risk score is not a treatment effect. Simulator-generated effects and p-values are not evidence of real-world conversion lift.

## Account access and public deployment

- `python app.py --public-demo --public-accounts --port 8001` explicitly previews the hosted login/register screen, also the default for `python app.py`. Every account has its own synthetic workspace; guests can explore without registration. Registration collects full name, email, optional organization, password and confirmation. Email is normalized for sign-in; existing username accounts can use their old username.
- `python app.py --local-demo` opens the original unrestricted, loopback-only research sandbox (including CSV import).
- `python app.py --accounts` retains the existing **local-only** administrator and read-only analyst account mode.
- `python app.py --public-demo` retains the older isolated guest-only demo without a login gate.
- Docker now starts in public-account mode by default. On Render set `CASUALFLOW_SECURE_COOKIE=1` (HTTPS), configure `/api/health` and leave the Docker command empty. A push to the configured main branch can automatically redeploy.
- Public registered accounts cannot create administrators, import CSVs, or send real connector messages; they can use the research and simulated automation features within their own workspace.
- Accounts are stored in `data/workspaces/members/` with their workspace databases, never in Git. Render Free's ephemeral filesystem can reset accounts and progress after a restart/redeploy. Use a unique demo password, a non-sensitive email address, and do not use real customers or sensitive records in this demo.
- This is bounded prototype authentication: email format is checked but ownership is not verified; no email delivery, password recovery, MFA or production-grade abuse protection is included. For durable production accounts, use a managed identity provider and persistent database, plus operational security and privacy controls. See [docs/PUBLIC_ACCOUNTS.md](docs/PUBLIC_ACCOUNTS.md).

## Tests

```powershell
python -m unittest discover -s tests -v
```

With a disposable local sandbox running (`python app.py --local-demo --port 8001 --db disposable.db`) and Node 18+ installed:

```powershell
node tests/frontend_smoke.js http://localhost:8001
```

The smoke test creates synthetic sessions, jobs, research experiments and a batch; do not run against your main data. A second JavaScript harness tests the real authorization form/request wiring: run `node tests/auth_frontend.js http://localhost:8001` against a disposable public-account server. Optional real-browser tests:

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/browser_check.py
python tests/browser_check_v5.py
python tests/browser_check_auth.py
```

See TEST_RESULTS.md for tests actually executed. The browser executable was unavailable and the installer download was blocked; run the Playwright scripts on your machine for layout verification. External connector transport tests are mocked; live Render deployment was not attempted. Read [DEPLOY_RENDER.md](DEPLOY_RENDER.md) to publish a fresh copy.

## Code map

- `app.py`: localhost HTTP server, routes, account permissions, scheduler.
- `backend/research.py`: randomized simulator, treatment-effect estimates, Kaplan–Meier, optimizer, process mining, experiment.
- `backend/automation.py`: policy, durable jobs, audit, ticket/CRM/coupon/event records, batch/experiment persistence.
- `backend/integrations.py`: explicitly enabled local test SMTP / HTTPS connectors.
- `static/research.js`: ten integrated research and automation pages.
- Legacy `backend/`, `static/` and existing test workflows are retained.

For historical workspace details and older features, see [docs/V4_REFERENCE.md](docs/V4_REFERENCE.md).
