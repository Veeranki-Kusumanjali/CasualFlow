# Local connector contract
Default execution NEVER sends customer email or WhatsApp, creates actual provider tickets or changes outside CRM systems. The local scheduler records simulated messages, generated demo coupons, support tickets, CRM ledger updates and connector events. A real integration requires credentials and approved channel workflows.

1. Stop server. Run in local accounts mode: `python app.py --accounts --port 8001`. Create administrator.
2. Configure only test destinations in the terminal before starting the server. Keep secrets in environment variables; do not commit them to Git or share screenshots. Environment changes require restarting Python.
3. Set `CASUALFLOW_ENABLE_CONNECTORS=1` to allow explicit connectivity tests. This does not enable routine external dispatch.
4. Open Integrations, choose the configured adapter, confirm **Send explicit test**. If a provider accepts it, UI says accepted, not delivered. Inspect external tool logs. Tests are rate-limited. No real customer data is included.

## SMTP test
PowerShell example (replace placeholders locally; never paste real credentials into chat):
```powershell
$env:CASUALFLOW_ENABLE_CONNECTORS="1"
$env:CASUALFLOW_SMTP_HOST="smtp.your-provider.example"
$env:CASUALFLOW_SMTP_PORT="587"
$env:CASUALFLOW_SMTP_FROM="your-sender@example.com"
$env:CASUALFLOW_TEST_EMAIL="your-own-test-inbox@example.com"
$env:CASUALFLOW_SMTP_USER="your-provider-user"
# Set CASUALFLOW_SMTP_PASSWORD securely using your own credential management.
python app.py --accounts --port 8001
```
STARTTLS enforced by default; for implicit SSL use `CASUALFLOW_SMTP_SSL=1` and provider port, typically 465. Only one configured sender and one test recipient. Never use synthetic customer sessions as real recipients. Actual provider credentials, DNS, SMTP policies and delivery are not tested in this package.

## Webhook adapters
Configure one or more server-side HTTPS URLs:
- CASUALFLOW_WHATSAPP_WEBHOOK
- CASUALFLOW_SUPPORT_WEBHOOK
- CASUALFLOW_CRM_WEBHOOK
- CASUALFLOW_N8N_WEBHOOK
- CASUALFLOW_AUTOMATION_ANYWHERE_WEBHOOK

Optional bearer token: corresponding CASUALFLOW_WHATSAPP_TOKEN, CASUALFLOW_SUPPORT_TOKEN, CASUALFLOW_CRM_TOKEN, CASUALFLOW_N8N_TOKEN, CASUALFLOW_AUTOMATION_ANYWHERE_TOKEN. URLs are not accepted from browser input. No redirects. The connector tests POST a generic JSON event:
```json
{"event":"frictioniq.integration_test","channel":"n8n","idempotency_key":"fx-test-generated","test":true,"message":"Casual Flow connectivity test. No customer data."}
```
A successful 2xx is a transport acknowledgment, not confirmation that downstream automation or message delivery completed. Configure the n8n Webhook node or an approved Automation Anywhere HTTP endpoint / workflow adapter to accept this payload and handle test events without touching actual customers. WhatsApp requires your own approved WhatsApp Business provider/template, CRM/support requires your mapped authenticated provider. Nothing in the package makes claims about specific provider API versions or successful live connections.

## Workflow data
Integrations > View JSON opens `GET /api/automation/events`, which returns the latest 100 local simulated event records including `payload` JSON. Example event payload:
```json
{"event":"recovery.simulated","job_id":1,"journey_id":"LIVE-EXAMPLE","channel":"email","discount_percent":0,"idempotency_key":"fx-1","simulation_only":true,"test":true,"message":"Your demo cart is still available. Would you like assistance completing your purchase?","friction":"Payment failure","product":"Demo product"}
```
Use only for testing a workflow mapping. These are LOCAL pseudonymous demo IDs, not global provider idempotency IDs. Deduplicate by workspace + job ID. In a production integration add authenticated webhook delivery/orchestrator, consent evidence, opt-out cancellation, durable provider receipt, idempotency, bounded retries, backoff, reconciliation and a production-grade identity system. This prototype intentionally does not automatically forward synthetic customer data to third parties.

When a local admin has enabled a configured adapter and a simulated event exists, Integrations also offers an explicit single-event **Replay test**. Only generated demo event fields are forwarded (channel, simulated message, demo job ID, offer percentage; no customer contact or feedback). It supplies a stable workspace-scoped replay idempotency key and sets test/simulation_only to true. It never automatically forwards scheduled job execution. Verify your downstream test handler before using it.

For backward compatibility, the previous `FRICTIONIQ_*` configuration names and event names remain supported. New configuration uses `CASUALFLOW_*`.
