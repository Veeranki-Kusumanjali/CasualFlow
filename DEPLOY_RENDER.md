# Publish Casual Flow as a new website

## 1 — Run locally

Extract the ZIP, open the CasualFlow folder itself (the folder containing app.py) in VS Code, and use PowerShell:

```powershell
python app.py --port 8001
```

Open http://localhost:8001 in an Incognito window. Register using a test name, a demo email address such as demo@example.test, and a unique password of at least 15 characters. Confirm your password, optionally fill organization, and create the account. Check the dashboard, sign out, sign in again, and try guest access. Stop the process with Ctrl+C. If port 8001 is occupied, use --port 8002 and the matching URL.

## 2 — Create a fresh GitHub repository

Create a **new empty repository** in GitHub named casualflow (do not initialize with README, license or .gitignore; those files are supplied as appropriate). Do not remove your old FrictionIQ repository/service yet. In the extracted CasualFlow folder:

```powershell
git init
git add .
git status
git commit -m "Initial release of Casual Flow"
git branch -M main
git remote add origin https://github.com/Veeranki-Kusumanjali/casualflow.git
git push -u origin main
```

Use your own actual repo URL if the owner or spelling differs. Before committing, confirm git status has no .db, .env, or account/workspace data. The ZIP starts with an empty data folder and no .git directory. These steps are for a fresh empty repository. Do not run them inside the old repository.

## 3 — Create a new Render Web Service

Open https://dashboard.render.com and choose **New > Web Service**. Connect your GitHub account and select the new casualflow repository. Use:

| Setting | Value |
|---|---|
| Name | casualflow |
| Branch | main |
| Language / runtime | Docker |
| Region | Singapore if offered, or your preferred region |
| Root directory | Blank |
| Compute | Free (portfolio demo) |
| Docker build context | . |
| Dockerfile path | ./Dockerfile |
| Docker command | Blank (use the supplied CMD) |
| Health check path | /api/health |
| Environment variable | CASUALFLOW_SECURE_COOKIE = 1 |
| Auto-deploy | On Commit |

Render may assign the PORT variable. It is read at startup; do not replace the Docker command with localhost-only flags. No external API key is needed for the synthetic local assistant. With a successful deployment, copy the actual public URL shown at the top of the service. The desired URL is https://casualflow.onrender.com if available; Render assigns the final unique hostname.

## 4 — Confirm the live service

Open the new URL in a private window. Make a new demo account, sign out, sign back in, and try guest access. Open /api/health and check that its response identifies Casual Flow and the mode is public accounts. Verify the remaining analysis and automation pages with synthetic data. Once you are satisfied with the new URL, update your resume, GitHub About/README and wherever you shared the old link.

Keep the earlier FrictionIQ service until you are comfortable with the replacement. Removing the earlier service is optional and separate. A new free service does not transfer existing accounts; free filesystem storage can reset on redeploy/restart. Do not commit account or workspace databases to GitHub. This is a portfolio-grade simulated research demo, not a production customer identity system.

Official Render guides:
- https://render.com/docs/web-services
- https://render.com/docs/deploys
- https://render.com/docs/custom-domains
