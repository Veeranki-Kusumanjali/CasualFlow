# Casual Flow – public portfolio accounts

## How to use

Run `python app.py --port 8001` and visit http://localhost:8001. A new visitor sees the sign-in screen. Choose **Create account** and enter a full name, a demo email address, optional organization, a unique 15-character-or-longer demo password, and its confirmation. A successful registration creates a member session and an isolated workspace. Sign out and sign back in with the email/password. A visitor may choose **Explore as guest** instead.

Email addresses are normalized, checked for conventional address syntax and stored uniquely. The app does not send email or verify mailbox ownership. Avoid real customer data or production passwords. For testing, use a made-up address such as `demo@example.test`. There is no email-based password reset or MFA. No account is required for guest entry.

## Modes and compatibility

- `python app.py`: public account/guest mode on loopback.
- `python app.py --public-demo --public-accounts`: explicit public account/guest mode.
- `python app.py --public-demo`: original guest-only mode.
- `python app.py --local-demo`: original loopback sandbox with imports and unrestricted simulation.
- `python app.py --accounts`: original loopback-only administrator/read-only analyst mode.

The public account database adds nullable email, full_name and organization columns to the original table. Existing public username accounts continue to sign in using their usernames. Their password hashes and workspace key derivation are retained. New sign-ups require email and full name. Legacy local administrator credentials remain separate.

Back up the complete existing data/workspaces tree before migrating it. The old JOURNEYIQ environment names, cookie names, workspace derivation prefix and browser preference storage key are kept as compatibility identifiers. The new names CASUALFLOW_WORKSPACES, CASUALFLOW_DB and CASUALFLOW_SECURE_COOKIE take precedence when set. These identifiers are not displayed as branding.

## Deployment and privacy

Follow DEPLOY_RENDER.md for a separate new repository/service. The Dockerfile binds to 0.0.0.0 and uses the provided PORT. Explicitly set CASUALFLOW_SECURE_COOKIE=1 on HTTPS deployments; Render detection also enables Secure cookies by default.

- Public users have member privileges only. Public sessions cannot list other accounts, create administrators, import private CSVs, or execute external connector tests. Member and guest workspaces are selected on the server. Each receives synthetic data.
- Password hashes use the existing salted PBKDF2-HMAC-SHA256 with 600,000 iterations in public mode; the eight-hour session token is hashed at rest and invalidated on sign-out.
- Public cookie settings: HttpOnly, SameSite=Strict, Secure for HTTPS. Cross-site browser writes blocked and JSON required for public requests.
- Per-process authentication throttles, concurrent KDF limits, and caps of 100 registered members and 100 guest workspaces are intended for bounded demos, not production traffic. Guest data expires after 24 hours of inactivity.
- Name, email and organization are returned only in the authenticated user's profile; the sample storefront data is separate. No actual customer communications or payment processing. 
- Free Render filesystem is ephemeral. New deployments and restarts may erase accounts and progress; this ZIP deliberately contains no user databases. Durable hosting requires a persistent database or managed identity system, verified email/recovery and production security/privacy review.

## Verification

Run `python -m unittest discover -s tests -v`. See TEST_RESULTS.md. The optional `python tests/browser_check_auth.py` needs Playwright with Chromium and starts a disposable public server. It checks desktop/mobile access and the signup/sign-in/guest sequence.
