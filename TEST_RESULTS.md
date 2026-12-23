# Casual Flow — verification report

This release is based on the complete FrictionIQ 5.0 archive plus the later login update (all 15 update files applied), not a replacement application. Tests ran on isolated temporary databases; no account records, test databases or credentials are distributed.

| Test | Result |
|---|---|
| Python 3.12.16 unit/integration suite | **28 passed** |
| Node v24.24.0 live HTTP frontend smoke | **26/26 workspace pages rendered**, filtering, recovery and automation checks passed |
| Public authentication frontend wiring | **Passed**: registration fields, password mismatch validation, actual registration HTTP request, invalid login handling, email sign-in, current profile |
| Default startup | **Passed**: /api/health identifies Casual Flow in public accounts mode |
| Static assets | **Passed**: index, favicon, CSS and application JavaScript served successfully |
| JavaScript syntax | **Passed**: core.js, app.js, views.js, research.js, visuals.js |
| Hosted account isolation | **Passed**: independent members and guests, access denial, logout, same-filesystem restart continuity |
| Legacy account compatibility | **Passed**: migration from old public account schema, sign-in using username, unchanged workspace key |
| Authentication validation | **Passed**: email/name/password validation, duplicate emails, server-side login throttle, hashed passwords, CSRF/origin checks and secure-cookie configuration |
| Research/connector checks | **Passed**: existing synthetic research regression suite, mocked connector transports, workflow execution and persisted simulation |
| Real browser desktop/mobile layout | **Not executed**: Chromium executable unavailable in execution environment, Playwright browser download blocked. Test scripts are included. |
| Docker build / remote Render deployment | **Not executed**: Docker not installed in the environment; no change to the user's deployed service. |

## Reproduce the tests

```powershell
python -m unittest discover -s tests -v
```

Start a disposable loopback sandbox:

```powershell
python app.py --local-demo --port 8001 --db disposable.db
```

From a separate terminal with Node 18+ installed:

```powershell
node tests/frontend_smoke.js http://localhost:8001
```

Stop that server; start a separate public account test server using an isolated directory:

```powershell
$env:CASUALFLOW_WORKSPACES = "$env:TEMP\casualflow-test-workspaces"
python app.py --port 8001
```

From a separate terminal:

```powershell
node tests/auth_frontend.js http://localhost:8001
```

The Node harness executes the real UI submit handler with a DOM stub against the real server. It does not replace desktop/mobile browser verification. Optional real-browser tests on a machine with the browser installed:

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/browser_check_auth.py
python tests/browser_check.py
python tests/browser_check_v5.py
```

The previous rule-based assistant, simulated causal studies, simulated recovery and provider test adapters remain intact, and are not represented as real-world experimental evidence or LLM conversation capabilities. See README and DEPLOY_RENDER.md.
