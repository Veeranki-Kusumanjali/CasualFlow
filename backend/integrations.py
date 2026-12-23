"""Explicit, local administrator-only integration tests. Never sends demo customer data.
Runtime environments supply the endpoint, recipient and credentials. No UI secrets.
"""
import json,os,smtplib,ssl,secrets,time,re
from email.message import EmailMessage
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.parse import urlsplit

CHANNELS=("email","whatsapp","support","crm","n8n","automation_anywhere")
def env(key):return os.environ.get("CASUALFLOW_"+key,os.environ.get("FRICTIONIQ_"+key,""))
def enabled():return env("ENABLE_CONNECTORS")=="1"
def configured(channel):
    if channel=="email":return bool(env("SMTP_HOST") and env("SMTP_FROM") and env("TEST_EMAIL"))
    return bool(env(channel.upper()+"_WEBHOOK"))
def readiness(local_admin=False):
    return [{"channel":ch,"configured":configured(ch) if local_admin else False,"test_enabled":local_admin and enabled() and configured(ch),"transport":"SMTP (TLS)" if ch=="email" else "HTTPS webhook"} for ch in CHANNELS]
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None

def send_test(channel,event=None):
    if channel not in CHANNELS:raise ValueError("Unknown connector")
    if not enabled() or not configured(channel):raise ValueError("Connector is not explicitly enabled and configured")
    key="fx-test-"+secrets.token_hex(8)
    payload={"event":"frictioniq.integration_test","channel":channel,"idempotency_key":key,"test":True,"message":"Casual Flow connectivity test. No customer data."}
    if event is not None:
        # Only local generated demo event fields; no imported feedback or addresses.
        key=event["key"]
        payload={"event":"frictioniq.recovery_test","channel":channel,"original_channel":event["channel"],"idempotency_key":key,"test":True,"simulation_only":True,"demo_job":event["job"],"message":event["message"],"discount_percent":event["discount_percent"]}

    try:
        if channel=="email":
            msg=EmailMessage();msg["Subject"]="Casual Flow simulated recovery test" if event is not None else "Casual Flow integration test";msg["From"]=env("SMTP_FROM");msg["To"]=env("TEST_EMAIL");msg.set_content(payload["message"])
            if not all(re.fullmatch(r"[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+",x) for x in (env("SMTP_FROM"),env("TEST_EMAIL"))):raise ValueError("Configure exactly one sender and test recipient")
            port=int(env("SMTP_PORT") or "587");ctx=ssl.create_default_context()
            if env("SMTP_SSL")=="1":
                with smtplib.SMTP_SSL(env("SMTP_HOST"),port,timeout=10,context=ctx) as conn:
                    if env("SMTP_USER"):conn.login(env("SMTP_USER"),env("SMTP_PASSWORD"))
                    conn.send_message(msg)
            else:
                with smtplib.SMTP(env("SMTP_HOST"),port,timeout=10) as conn:
                    conn.ehlo();conn.starttls(context=ctx);conn.ehlo()
                    if env("SMTP_USER"):conn.login(env("SMTP_USER"),env("SMTP_PASSWORD"))
                    conn.send_message(msg)
        else:
            url=env(channel.upper()+"_WEBHOOK");parts=urlsplit(url)
            if parts.scheme!="https" or not parts.hostname or parts.username or parts.password:raise ValueError("Configure an HTTPS webhook without embedded credentials")
            headers={"Content-Type":"application/json","Idempotency-Key":key}
            token=env(channel.upper()+"_TOKEN")
            if token:headers["Authorization"]="Bearer "+token
            with build_opener(NoRedirect()).open(Request(url,data=json.dumps(payload).encode(),headers=headers,method="POST"),timeout=10) as resp:
                if not 200<=resp.status<300:raise RuntimeError("Webhook did not accept payload")
        return {"accepted":True,"idempotency_key":key,"channel":channel,"note":"Transport accepted test; downstream delivery or processing not verified."}
    except ValueError:raise
    except Exception as exc:
        # Never disclose provider error text, host names, recipient addresses or tokens.
        raise RuntimeError("Connector test not confirmed ("+type(exc).__name__+"). Check provider logs; do not blindly retry.") from None
