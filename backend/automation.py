"""Persistent simulation scheduler, governance, and workflow connector events.
External test delivery is separate and explicitly opt-in (backend/integrations.py).
"""
import json, secrets, time
from . import research,engine

SCHEMA="""
CREATE TABLE IF NOT EXISTS fx_policy(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fx_batches(seed INTEGER PRIMARY KEY, count INTEGER NOT NULL, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS fx_experiments(id INTEGER PRIMARY KEY, result TEXT NOT NULL, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS fx_jobs(id INTEGER PRIMARY KEY,sid TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,channel TEXT NOT NULL,step INTEGER NOT NULL,discount INTEGER NOT NULL, due REAL NOT NULL, status TEXT NOT NULL, reserved INTEGER NOT NULL,campaign TEXT NOT NULL, created REAL NOT NULL,updated REAL NOT NULL, detail TEXT NOT NULL DEFAULT '', UNIQUE(sid,step));
CREATE INDEX IF NOT EXISTS fx_due ON fx_jobs(status,due);
CREATE TABLE IF NOT EXISTS fx_audit(id INTEGER PRIMARY KEY, job INTEGER REFERENCES fx_jobs(id) ON DELETE CASCADE,kind TEXT NOT NULL,detail TEXT NOT NULL,ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS fx_tickets(id INTEGER PRIMARY KEY,job INTEGER NOT NULL UNIQUE REFERENCES fx_jobs(id) ON DELETE CASCADE,sid TEXT NOT NULL,team TEXT NOT NULL,subject TEXT NOT NULL,status TEXT NOT NULL,ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS fx_crm(sid TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,stage TEXT NOT NULL,last_channel TEXT NOT NULL,touches INTEGER NOT NULL,updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS fx_coupons(code TEXT PRIMARY KEY,job INTEGER UNIQUE NOT NULL REFERENCES fx_jobs(id) ON DELETE CASCADE,sid TEXT NOT NULL,discount INTEGER NOT NULL,expires REAL NOT NULL,status TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fx_events(id INTEGER PRIMARY KEY,job INTEGER NOT NULL UNIQUE REFERENCES fx_jobs(id) ON DELETE CASCADE,kind TEXT NOT NULL,payload TEXT NOT NULL,ts REAL NOT NULL);
"""
def init(c):c.executescript(SCHEMA)
def settings(c):
    r=c.execute("SELECT body FROM fx_policy WHERE id=1").fetchone()
    return research.policy(json.loads(r[0]) if r else {})
def save_policy(store,body):
    p=research.policy(body)
    with store.conn() as c:
        c.execute("INSERT OR REPLACE INTO fx_policy VALUES(1,?)",(json.dumps(p),))
        audit(c,None,"policy","Recovery policy updated; simulation only")
    return p
def audit(c,job,kind,detail,now=None):
    c.execute("INSERT INTO fx_audit(job,kind,detail,ts) VALUES(?,?,?,?)",(job,kind,detail[:1000],time.time() if now is None else now))
def batches(c):return tuple((r[0],r[1]) for r in c.execute("SELECT seed,count FROM fx_batches ORDER BY ts,seed"))
def model(store):
    with store.conn() as c:return research.active_model(batches(c))
def train_batch(store,seed,count):
    seed=research.bounded(seed,1,999999,"Batch seed",True);count=research.bounded(count,10,100,"Examples per stratum / arm",True)
    if seed==4205:raise ValueError("Seed already used by baseline")
    with store.conn() as c:
        c.execute("BEGIN IMMEDIATE")
        if len(batches(c))>=5:raise ValueError("Five additional batches allowed in this demo")
        if c.execute("SELECT 1 FROM fx_batches WHERE seed=?",(seed,)).fetchone():raise ValueError("Batch seed already used")
        c.execute("INSERT INTO fx_batches VALUES(?,?,?)",(seed,count,time.time()))
        audit(c,None,"learning","Added independent synthetic randomized training batch "+str(seed))
        return {"n":10240+sum(x[1]*len(research.GROUPS)*len(research.ARMS) for x in batches(c)),"batches":len(batches(c))}
def save_experiment(store,seed,n):
    with store.conn() as c:
        p=settings(c);m=research.active_model(batches(c))
    result=research.experiment(seed,n,p,m)
    with store.conn() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT COUNT(*) FROM fx_experiments").fetchone()[0]>=30:raise ValueError("Research demo stores up to 30 experiments")
        cur=c.execute("INSERT INTO fx_experiments(result,ts) VALUES(?,?)",(json.dumps(result),time.time()))
        audit(c,None,"experiment","Stored independent synthetic experiment")
        return {**result,"id":cur.lastrowid}
def status(store):
    with store.conn() as c:
        p=settings(c); bs=batches(c)
        jobs=[dict(r) for r in c.execute("SELECT j.*,s.product,s.value FROM fx_jobs j JOIN sessions s ON s.id=j.sid ORDER BY j.id DESC LIMIT 100")]
        counts=dict(c.execute("SELECT status,COUNT(*) FROM fx_jobs GROUP BY status").fetchall())
        return {"policy":p,"jobs":jobs,"counts":counts,"reserved":reserved(c),"tickets":[dict(r) for r in c.execute("SELECT * FROM fx_tickets ORDER BY id DESC LIMIT 100")],"crm":[dict(r) for r in c.execute("SELECT * FROM fx_crm ORDER BY updated DESC LIMIT 100")],"coupons":[dict(r) for r in c.execute("SELECT * FROM fx_coupons ORDER BY expires DESC LIMIT 100")],"events":[dict(r) for r in c.execute("SELECT * FROM fx_events ORDER BY id DESC LIMIT 100")],"audit":[dict(r) for r in c.execute("SELECT * FROM fx_audit ORDER BY id DESC LIMIT 100")],"batches":[{"seed":a,"count":b} for a,b in bs],"training_n":10240+sum(b*len(research.GROUPS)*len(research.ARMS) for a,b in bs),"experiments":[{"id":r["id"],"ts":r["ts"],**json.loads(r["result"])} for r in c.execute("SELECT * FROM fx_experiments ORDER BY id DESC LIMIT 10")],"mode":"Simulation only for customer workflows"}
def reserved(c):
    # Lifetime demo campaign budget; executed cost reserved pessimistically, cancelled released.
    return c.execute("SELECT COALESCE(SUM(reserved),0) FROM fx_jobs WHERE status IN ('pending','scheduled','executed')").fetchone()[0]
def get_session(c,sid):
    s=c.execute("SELECT * FROM sessions WHERE id=?",(sid,)).fetchone()
    if not s:return None
    events=[r[0] for r in c.execute("SELECT type FROM events WHERE sid=? ORDER BY id",(sid,))]
    return engine.analyze({**dict(s),"events":events})
def guard(c,s,channel,discount,p,step,exclude_id=None):
    if not s:return "Unknown journey"
    if s["purchased"]:return "Journey already purchased"
    if "add_to_cart" not in s["events"]:return "No cart event"
    if not p["consent_demo"]:return "Demo communication consent disabled"
    if channel not in ("email","whatsapp","support","discount"):return "Unknown intervention"
    if not p["allow_"+channel]:return "Channel disabled"
    if discount>min(p["max_discount"],p["margin"]):return "Discount exceeds policy or margin"
    if step>p["max_contacts"]:return "Contact frequency limit"
    if exclude_id is None and c.execute("SELECT COUNT(*) FROM fx_jobs WHERE sid=? AND status IN ('pending','scheduled','executed')",(s["id"],)).fetchone()[0]>=p["max_contacts"]:return "Contact limit reached"
    return ""
def queue(store,sid,key=None,auto=False,now=None):
    now=time.time() if now is None else now
    with store.conn() as c:
        c.execute("BEGIN IMMEDIATE");p=settings(c);s=get_session(c,sid)
        if not s:raise ValueError("Session not found")
        if auto and not p["enabled"]:return {"queued":False,"reason":"Event triggers disabled"}
        if c.execute("SELECT 1 FROM fx_jobs WHERE sid=? AND step=1",(sid,)).fetchone():return {"queued":False,"reason":"Journey already has a recovery job"}
        if c.execute("SELECT COUNT(*) FROM fx_jobs").fetchone()[0]>=1000:raise ValueError("Demo job limit reached")
        m=research.active_model(batches(c));d=research.decision(s,p,m)
        a=next((x for x in d["alternatives"] if x["key"]==key),None) if key is not None else d["arm"]
        if a is None:raise ValueError("Unknown or disabled intervention")
        if a["channel"]=="none":return {"queued":False,"reason":"No intervention recommended"}
        reason=guard(c,s,a["channel"],a["discount"],p,1)
        if reason:return {"queued":False,"reason":reason}
        if reserved(c)+a["max_cost"]>p["budget"]:return {"queued":False,"reason":"Campaign budget exhausted"}
        status="scheduled" if auto and p["auto_approve"] else "pending"
        jid=c.execute("INSERT INTO fx_jobs(sid,channel,step,discount,due,status,reserved,campaign,created,updated,detail) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(sid,a["channel"],1,a["discount"],now+a["delay"]*60,status,a["max_cost"],"demo",now,now,a["label"]+" · simulated only")).lastrowid
        audit(c,jid,"queued","Event trigger" if auto else "Operator selected intervention",now)
        return {"queued":True,"id":jid,"status":status}
def move(store,jid,action,now=None):
    now=time.time() if now is None else now
    with store.conn() as c:
        c.execute("BEGIN IMMEDIATE");j=c.execute("SELECT * FROM fx_jobs WHERE id=?",(jid,)).fetchone()
        if not j:raise ValueError("Job not found")
        if action=="approve" and j["status"]=="pending":
            p=settings(c);s=get_session(c,j["sid"]);reason=guard(c,s,j["channel"],j["discount"],p,j["step"],jid)
            if not reason and reserved(c)>p["budget"]:reason="Campaign exceeds current budget"
            if reason:raise ValueError(reason)
            new="scheduled"
        elif action=="advance" and j["status"]=="scheduled":
            c.execute("UPDATE fx_jobs SET due=?,updated=? WHERE id=?",(now,now,jid));audit(c,jid,"clock","Operator advanced demo-only job to current time",now)
            return {"ok":True,"status":"scheduled"}
        elif action=="cancel" and j["status"] in ("pending","scheduled"):new="cancelled"
        else:raise ValueError("Invalid automation transition")
        c.execute("UPDATE fx_jobs SET status=?,updated=? WHERE id=?",(new,now,jid));audit(c,jid,new,"Operator "+action,now)
        return {"ok":True,"status":new}
def process_due(store,now=None):
    now=time.time() if now is None else now
    with store.conn() as c:
        c.execute("BEGIN IMMEDIATE");p=settings(c);executed=0;blocked=0;cancelled=0
        # cancel queued or pending reminders after observed purchase, including not-yet-due.
        for j in c.execute("SELECT j.id,j.sid FROM fx_jobs j WHERE j.status IN ('pending','scheduled') AND EXISTS(SELECT 1 FROM events e WHERE e.sid=j.sid AND e.type='purchase')").fetchall():
            c.execute("UPDATE fx_jobs SET status='cancelled',updated=?,detail='Purchase observed; no contact' WHERE id=?",(now,j["id"]));audit(c,j["id"],"cancelled","Purchase observed",now);cancelled+=1
        for j in c.execute("SELECT * FROM fx_jobs WHERE status='scheduled' AND due<=? ORDER BY due,id LIMIT 50",(now,)).fetchall():
            s=get_session(c,j["sid"]);reason=guard(c,s,j["channel"],j["discount"],p,j["step"],j["id"])
            if not reason and reserved(c)>p["budget"]:reason="Campaign budget reduced below reservation"
            if reason:
                c.execute("UPDATE fx_jobs SET status='blocked',updated=?,detail=? WHERE id=?",(now,reason,j["id"]));audit(c,j["id"],"blocked",reason,now);blocked+=1;continue
            channel=j["channel"];payload={"event":"recovery.simulated","job_id":j["id"],"journey_id":j["sid"],"channel":channel,"discount_percent":j["discount"],"idempotency_key":"fx-"+str(j["id"]),"simulation_only":True,"test":True}
            messages={"email":"Your demo cart is still available. Would you like assistance completing your purchase?","whatsapp":"Need help with your demo checkout? Reply to request assistance.","discount":"A demo recovery offer is available. No actual discount can be redeemed.","support":"Review the recorded friction evidence and assist the demo shopper."}
            payload["message"]=messages[channel];payload["friction"]=research.group(s);payload["product"]=s["product"]
            if channel=="support":
                team=s["friction"][0]["team"] if s["friction"] else "Customer service"
                c.execute("INSERT INTO fx_tickets(job,sid,team,subject,status,ts) VALUES(?,?,?,?,?,?)",(j["id"],j["sid"],team,"Review "+research.group(s),"open",now));payload["team"]=team
            if channel=="discount":
                code="DEMO-"+secrets.token_hex(4).upper()
                c.execute("INSERT INTO fx_coupons VALUES(?,?,?,?,?,?)",(code,j["id"],j["sid"],j["discount"],now+86400,"demo_only"));payload["demo_coupon"]=code
            c.execute("INSERT INTO fx_crm VALUES(?,?,?,?,?) ON CONFLICT(sid) DO UPDATE SET stage=excluded.stage,last_channel=excluded.last_channel,touches=fx_crm.touches+1,updated=excluded.updated",(j["sid"],"Recovery simulated",channel,1,now))
            c.execute("INSERT INTO fx_events(job,kind,payload,ts) VALUES(?,?,?,?)",(j["id"],payload["event"],json.dumps(payload),now))
            c.execute("UPDATE fx_jobs SET status='executed',updated=?,detail=? WHERE id=?",(now,"Simulated "+channel+"; CRM updated and connector event recorded",j["id"]));audit(c,j["id"],"executed","Simulated delivery; no external communication",now);executed+=1
            # Optional second touch is always bounded, and never sends a second discount.
            if j["step"]==1 and p["max_contacts"]>=2 and p["allow_email"] and reserved(c)+research.COST["email"]<=p["budget"]:
                nextstatus="scheduled" if p["auto_approve"] else "pending"
                cur=c.execute("INSERT OR IGNORE INTO fx_jobs(sid,channel,step,discount,due,status,reserved,campaign,created,updated,detail) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(j["sid"],"email",2,0,now+p["followup_minutes"]*60,nextstatus,research.COST["email"],"demo",now,now,"Follow-up email · simulated only"))
                if cur.rowcount:audit(c,cur.lastrowid,"queued","Bounded scheduled follow-up",now)
        c.execute("UPDATE fx_crm SET stage='Purchase observed',updated=? WHERE stage!='Purchase observed' AND EXISTS(SELECT 1 FROM events e WHERE e.sid=fx_crm.sid AND e.type='purchase')",(now,))
        return {"executed":executed,"blocked":blocked,"cancelled":cancelled}
def resolve_ticket(store,tid):
    with store.conn() as c:
        if not c.execute("UPDATE fx_tickets SET status='resolved' WHERE id=? AND status='open'",(tid,)).rowcount:raise ValueError("Open ticket not found")
        audit(c,None,"ticket","Resolved local support ticket "+str(tid))
        return {"ok":True}
def snapshot(store,rows):
    with store.conn() as c:p=settings(c);bs=batches(c);remaining=max(0,p["budget"]-reserved(c));already={r[0] for r in c.execute("SELECT sid FROM fx_jobs WHERE step=1")}
    m=research.active_model(bs)
    eligible=[s for s in rows if not s["purchased"] and "add_to_cart" in s["events"]]
    sample=sorted(eligible,key=lambda s:(s["risk"] or 0,s["value"]),reverse=True)[:15]
    coverage=[]
    for g in research.GROUPS:
        subset=[s for s in eligible if research.group(s)==g];recommended=sum(research.decision(s,p,m)["arm"]["channel"]!="none" for s in subset)
        coverage.append({"group":g,"eligible":len(subset),"recommended":recommended,"rate":round(recommended/max(1,len(subset))*100,1)})
    return {"training_n":m.n,"decisions":[{k:v for k,v in research.decision(s,p,m).items() if k!="alternatives"} for s in sample],"dna":research.dna(rows),"allocation":research.allocation([s for s in rows if s["id"] not in already],{**p,"budget":remaining},m),"groups":list(research.GROUPS),"coverage":coverage,"mode":"Synthetic randomized model, separate from observed journey risk"}
def session_analysis(store,sid):
    s=store.get(sid)
    if not s:raise ValueError("Session not found")
    s=engine.analyze(s)
    with store.conn() as c:p=settings(c);m=research.active_model(batches(c))
    d=research.decision(s,p,m);g=d["group"];a=d["arm"]
    d["survival"]=[{"label":"No intervention","points":m.curve(g,research.ARMS[0])},{"label":a["label"],"points":m.curve(g,(a["channel"],a["delay"],a["discount"]))}]
    d["factors"]=s["factors"];d["friction"]=s["friction"]
    d["governance"]={"consent":p["consent_demo"],"max_discount":p["max_discount"],"max_contacts":p["max_contacts"],"approval_required":not p["auto_approve"],"source":s.get("source","unknown"),"fairness":"No sensitive attributes collected; demographic parity/equal opportunity cannot be assessed."}
    return d
