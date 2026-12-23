> Historical reference for JourneyIQ Studio v4.0 (the predecessor of Casual Flow). For current startup and deployment instructions, use the main README and DEPLOY_RENDER.md.

# Historical v4 setup and feature reference

This is preserved historical documentation. Use the main v5 README for current behavior and verification.

### Preserved v4 reference

**AI-powered customer journey friction detection & recovery assistant**

A portfolio-oriented full-stack **demonstration** with no runtime package dependencies for retail and e-commerce. JourneyIQ turns observed customer events into friction evidence, explainable risk scores, prioritized recovery actions and recorded simulated outcomes.

### Legacy quick start

1. Stop the previous JourneyIQ Pro server using Ctrl+C.
2. Extract this ZIP into a **new** folder and open **JourneyIQ_Studio** in VS Code.
3. In the terminal run:

   ```powershell
   python app.py
   ```

   Python 3.9+ is required. The default port is **8001** to avoid the earlier Windows 8000 conflict. If occupied, use `python app.py --port 8080`.

4. Open http://localhost:8001 (or the port printed by the terminal).
5. Keep the terminal running. Do not use VS Code Live Server.
6. Click **Run 90-second demo** in Overview.

You can also use `start_windows.bat`. No npm, pip packages, special API key or account is required. The initial SQLite database is generated automatically.

The prior app remains untouched. If you want to migrate its local demo database, stop both servers, back up your old file, and pass its absolute path with `--db`. The new app adds tables on startup. The default is a separate new database.

## Observatory features

| Area | Function |
|---|---|
| Overview | Signal flow, clickable funnel stages, radial risk distribution, friction heatmap, seven-day pulse, risk and value signals |
| Journey explorer | Chart-driven cohort exploration, filter/sort/paginate, filtered CSV export, detail timeline, timed replay, evidence and log-odds contributions |
| Friction radar | Interactive stage-by-friction heatmap, team routing and relevant cart value |
| Product intelligence | Product conversion, abandonment, friction rate and value comparison |
| Opportunity radar | Interactive opportunity constellation; transparent unique-session triage: 60% model risk, 25% relative cart value, 15% evidence |
| Case desk | Approval pipeline, simulated actions and outcomes, persistent status history and notes |
| Impact simulator | Actual eligible carts + explicitly hypothetical coverage, recovery and cost assumptions |
| AI assistant | Local deterministic, data-grounded summaries; no paid API and no fabricated LLM |
| Feedback & model transparency | Clickable keyword themes; model evaluation, confusion matrix, score limitations |
| Data workspace | Local-only validated CSV preview, atomic import, content deduplication, source labels, CSV export |
| Storefront & Demo Lab | Six sample products, interactive events and seven scenario templates |
| Quick start | Guided demo, technical architecture overview, keyboard search and navigation |
| Reports | Structured analytics and print/PDF output using the browser |
| Settings | Theme, density, motion, refresh preferences and optional local account management |

The design includes responsive desktop/tablet/mobile layouts, dark and light themes, reduced-motion support, a skip link, keyboard-visible controls, Ctrl+K search and dialog focus management. Physical viewport, screen-reader and full browser checks still need verification. See docs/DESIGN_AUDIT.md for the design rationale.

## Recommended recruiter walkthrough (90 seconds)

1. Run the guided payment-failure example.
2. Replay the journey and inspect the observed payment events, inferred cause, risk and feature contributions.
3. Review the recommended intervention and queue it.
4. Open Case desk. Approve, simulate send, and simulate purchase.
5. Open case history to see persisted decisions. Add an internal note.
6. Return to Overview and inspect attributed recovered value.
7. Open Opportunity Radar and Impact Simulator; demonstrate what-if assumptions.
8. Open Product Intelligence, Data Workspace and Model Transparency for technical discussion.

## Project architecture

Browser UI (HTML/CSS/JS)
→ same-origin JSON requests
→ Python request validation and event processing
→ SQLite (sessions, events, actions, history, import fingerprints, optional account database)
→ rules-based friction engine + logistic regression
→ prioritized opportunity recommendations
→ human-approved recovery simulation
→ analytics and outcome reporting.

ML training uses 1,800 reproducible synthetic journeys and evaluation uses 500 separately generated examples. The risk score uses pre-purchase event features. This illustrates explainable prediction, not verified real-world accuracy.

## Optional local account workspace

Stop the running server, then start:

```powershell
python app.py --accounts
```

Open http://localhost:8001. On first use, create an administrator with a username and password of at least 12 characters. In Settings, administrators can create additional read-only analyst users. Authentication uses a separate SQLite account database, salted PBKDF2 password hashes, random session cookies, expiration, and login throttling. An analyst can inspect journeys and use read-only analytical operations, but cannot import records, generate live/scenario sessions or change recovery cases. The server independently checks these permissions.

This is a local account demonstration, not a production identity provider. It binds to loopback and cannot be combined with public-demo mode. Do not share your local database or authentication database. Keep the guest demo for anonymous recruiter access.

## Publish a recruiter-accessible guest demo

The default local mode is available only on your laptop. A hosted version needs a publicly reachable Python or container host with HTTPS.

The included **public demo mode** seeds a separate synthetic SQLite workspace for each browser using a random HttpOnly cookie. It automatically expires old demo workspaces (24-hour inactivity), limits workspaces and live data, blocks cross-site writes, and disables CSV import. A guest can try the workflow without signing up. Real data and credentials must never be entered. This is not an authentication or production multi-tenant solution.

To try guest isolation locally:

```powershell
python app.py --public-demo --port 8001
```

Open the URL in normal and incognito windows. Changing one guest workspace should not change the other.

### Container hosting

Build and run locally, if Docker is available:

```sh
docker compose up --build
```

The included Dockerfile starts guest mode. The container reads `PORT` (default 8001) and stores guest databases under `JOURNEYIQ_WORKSPACES`. Container-local Compose is bound to loopback only.

For a public container host, deploy the repository as a single service using the Dockerfile. Configure the service's provided HTTP port using `PORT`, a health check at `/api/health`, HTTPS at the host/reverse proxy, and `JOURNEYIQ_SECURE_COOKIE=1` **when the external URL uses HTTPS**. For direct HTTP local tests, leave that variable unset. If persistent storage is provided, mount a writable volume at `/app/data`. Limit anonymous resource consumption at the hosting layer, including request rate, size and concurrency. Use a single app replica for this SQLite demo. The host provides a URL that you can add to your resume.

Docker and public hosting are supplied as a deployment scaffold, not an already deployed or production-tested service. Never expose the local mutable SQLite mode on the internet.

## Local data import

Download `static/sample_journeys.csv` or via the Data Workspace. Required columns: `product_id,events,feedback`. The event sequence is pipe-separated and starts with visit. Valid product IDs are P101–P106. Validate before commit. Duplicate valid rows are skipped if previously imported; invalid files are rejected as a whole. Limits: 100 rows per import, 50,000 characters, 1,000 total imported records. Only use synthetic or properly anonymized non-personal records. Imports are disabled in public mode. Reset live demo preserves imported sessions.

## Verification

```sh
python -m unittest discover -s tests -v
node --check static/core.js
node --check static/visuals.js
node --check static/views.js
node --check static/app.js
```

The Node render test uses actual backend data, not mocked journey values. With the server running in a **disposable** demo database, run:

```powershell
node tests/frontend_smoke.js http://localhost:8001
```

This creates a sample journey and recovery action. Use a temporary database to avoid affecting your normal workspace. The optional real-browser test requires Node only for the render smoke test; the browser test itself is Python:

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/browser_check.py
```

The browser test starts an independent temporary database. Browser-level testing and Docker execution were not possible in the builder's environment. See TEST_RESULTS.md and run the manual checklist before sharing publicly.

## Code map

- `app.py`: same-origin REST endpoints, HTTP server, validation, consolidated bootstrap data.
- `backend/`: SQLite store, seeded data, rules, predictive model, analytics and local authentication.
- `static/index.html`: app shell and modal containers.
- `static/core.js`: app state, data access, preferences and shared rendering helpers.
- `static/visuals.js`: data-driven visualizations.
- `static/views.js`: sixteen workspace pages and detail panels.
- `static/app.js`: event handlers, navigation and workflow coordination.
- `static/style.css`: shared responsive visual system.
- `static/fonts/`: locally bundled, OFL-licensed fonts.
- `tests/`: regression tests, live API-backed render checks and optional browser check.
- `docs/DESIGN_AUDIT.md`: original architecture audit and design direction.

## Limitations and honest resume framing

This is a functional local/guest demo, not a production storefront. Payments and outbound communication are simulated. Optional local accounts have implemented and tested permission checks, but are not production authentication. There is no external LLM, learned sentiment classifier, commercial data feed, real payments or full production hosting assurance. The current stack is Python standard library, HTML/CSS/JS and SQLite, not React or FastAPI. Synthetic training/evaluation metrics do not validate the real-world model. Model scores are not calibrated probabilities; inferred root causes should not be treated as proven. Scenario impact is an assumption-based calculator; attributed recovery cart value is not causal revenue uplift or profit.

**Resume entry (truthful after you understand and verify the code):** Built an interactive customer-journey intelligence application with event ingestion, persistent SQLite workflows, explainable logistic-regression risk scoring, rule-based friction analysis, transparent opportunity ranking, audit trails, and a guest-isolated demo mode.

**Suggested skills:** Python, SQL/SQLite, REST APIs, JavaScript, CSS, Object-oriented programming, machine learning fundamentals, explainable AI, data validation, integration testing, Docker deployment fundamentals.
