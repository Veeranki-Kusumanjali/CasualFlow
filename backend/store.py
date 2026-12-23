"""Persistent SQLite store with per-operation connections and transaction boundaries."""
import sqlite3,time,uuid
from pathlib import Path
from contextlib import contextmanager
from . import data,automation

FLOW={"pending":("approved","rejected"),"approved":("sent",),"sent":("recovered","unsuccessful","resolved")}
EVENTS={e for s in data.SCENARIOS.values() for e in s["events"]}|{"feedback","purchase","visit","view_product","add_to_cart","checkout","payment_failed","check_delivery","view_specs","compare","cart_removed","support_chat"}
class Store:
    def __init__(self,path,limit_live=None):
        self.limit_live=limit_live
        self.path=str(path); Path(self.path).parent.mkdir(parents=True,exist_ok=True)
        with self.conn() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, product TEXT NOT NULL,value INTEGER NOT NULL,feedback TEXT DEFAULT '',created REAL NOT NULL,source TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,sid TEXT NOT NULL REFERENCES sessions(id),type TEXT NOT NULL,ts REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS event_sid ON events(sid,id);
            CREATE TABLE IF NOT EXISTS actions(id INTEGER PRIMARY KEY,sid TEXT NOT NULL REFERENCES sessions(id),type TEXT NOT NULL,team TEXT NOT NULL,message TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',ts REAL NOT NULL,updated REAL NOT NULL, UNIQUE(sid,type));
            CREATE TABLE IF NOT EXISTS imported_records(fingerprint TEXT PRIMARY KEY,sid TEXT NOT NULL REFERENCES sessions(id));
            CREATE TABLE IF NOT EXISTS action_audit(id INTEGER PRIMARY KEY,action_id INTEGER NOT NULL REFERENCES actions(id) ON DELETE CASCADE,kind TEXT NOT NULL,detail TEXT NOT NULL,ts REAL NOT NULL);
            """)
            automation.init(c)
            if not c.execute("SELECT 1 FROM sessions LIMIT 1").fetchone():
                for s in data.generate():
                    c.execute("INSERT INTO sessions VALUES(?,?,?,?,?,?)",(s["id"],s["product"],s["value"],s["feedback"],s["created"],"synthetic"))
                    c.executemany("INSERT INTO events(sid,type,ts) VALUES(?,?,?)",[(s["id"],e,s["created"]+j*45) for j,e in enumerate(s["events"])])
    @contextmanager
    def conn(self):
        c=sqlite3.connect(self.path,timeout=10); c.row_factory=sqlite3.Row; c.execute("PRAGMA foreign_keys=ON")
        try:
            with c: yield c
        finally: c.close()
    def sessions(self):
        with self.conn() as c:
            events={}
            for r in c.execute("SELECT sid,type,ts FROM events ORDER BY id"):
                events.setdefault(r["sid"],[]).append({"type":r["type"],"ts":r["ts"]})
            return [{**dict(r),"timeline":events.get(r["id"],[]),"events":[e["type"] for e in events.get(r["id"],[])]}
                    for r in c.execute("SELECT * FROM sessions ORDER BY created DESC")]
    def get(self,sid):
        with self.conn() as c:
            row=c.execute("SELECT * FROM sessions WHERE id=?",(sid,)).fetchone()
            if row is None:return None
            events=[dict(e) for e in c.execute("SELECT type,ts FROM events WHERE sid=? ORDER BY id",(sid,))]
            return {**dict(row),"timeline":events,"events":[e["type"] for e in events]}
    def start(self,pid,source="live"):
        product=next((p for p in data.PRODUCTS if p["id"]==pid),None)
        if not product: raise ValueError("Unknown product")
        sid="LIVE-"+uuid.uuid4().hex[:9].upper()
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            if self.limit_live is not None and c.execute("SELECT COUNT(*) FROM sessions WHERE source IN ('live','scenario')").fetchone()[0]>=self.limit_live: raise ValueError("Workspace session limit reached. Reset live demo to continue.")
            c.execute("INSERT INTO sessions VALUES(?,?,?,?,?,?)",(sid,product["name"],product["price"],"",time.time(),source))
            c.executemany("INSERT INTO events(sid,type,ts) VALUES(?,?,?)",[(sid,e,time.time()) for e in ["visit","view_product"]])
        return sid
    def event(self,sid,kind,feedback=""):
        if kind not in EVENTS: raise ValueError("Unknown event")
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            if not c.execute("SELECT 1 FROM sessions WHERE id=?",(sid,)).fetchone(): raise ValueError("Session not found")
            events=[r[0] for r in c.execute("SELECT type FROM events WHERE sid=? ORDER BY id",(sid,))]
            if len(events)>=200: raise ValueError("Session event limit reached")
            if "purchase" in events and kind not in ("order_status","support_chat","delivery_delayed","feedback"): raise ValueError("Purchase is already complete; use order support or feedback")
            if kind in ("add_to_cart","checkout") and kind in events: raise ValueError("Stage already recorded")
            if kind=="purchase" and ("checkout" not in events or "purchase" in events): raise ValueError("Complete checkout before purchasing, and purchase only once")
            if kind in ("payment_failed","shipping_fee","checkout_error","checkout_retry") and "checkout" not in events: raise ValueError("Start checkout first")
            if kind=="checkout" and ("add_to_cart" not in events or "purchase" in events): raise ValueError("Add the product to the cart first")
            if kind in ("purchase","abandon") and kind in events: raise ValueError("Event already recorded")
            if feedback:
                c.execute("UPDATE sessions SET feedback=? WHERE id=?",(feedback[:1000],sid))
            c.execute("INSERT INTO events(sid,type,ts) VALUES(?,?,?)",(sid,kind,time.time()))
            if kind=="purchase":
                for a in c.execute("SELECT id FROM actions WHERE sid=? AND status='sent'",(sid,)):
                    self._audit(c,a["id"],"status","Recovered via simulated storefront purchase")
                c.execute("UPDATE actions SET status='recovered',updated=? WHERE sid=? AND status='sent'",(time.time(),sid))
    def scenario(self,key):
        s=data.SCENARIOS.get(key)
        if not s: raise ValueError("Unknown scenario")
        sid=self.start(s["product"],"scenario")
        for e in s["events"]:
            if e not in ("visit","view_product"): self.event(sid,e)
        if s["feedback"]: self.event(sid,"feedback",s["feedback"])
        return sid
    def actions(self):
        with self.conn() as c:
            return [dict(r) for r in c.execute("SELECT a.*,s.product,s.value,EXISTS(SELECT 1 FROM events e WHERE e.sid=a.sid AND e.type='purchase') AS purchased FROM actions a JOIN sessions s ON s.id=a.sid ORDER BY a.id DESC")]
    def add_action(self,sid,kind,team,message):
        if not message.strip(): raise ValueError("Recovery message is required")
        with self.conn() as c:
            cur=c.execute("INSERT OR IGNORE INTO actions(sid,type,team,message,ts,updated) VALUES(?,?,?,?,?,?)",(sid,kind,team,message[:1200],time.time(),time.time()))
            aid=c.execute("SELECT id FROM actions WHERE sid=? AND type=?",(sid,kind)).fetchone()[0]
            if cur.rowcount: self._audit(c,aid,"status","Queued for approval")
            return aid
    def move(self,aid,status):
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            r=c.execute("SELECT * FROM actions WHERE id=?",(aid,)).fetchone()
            if not r or status not in FLOW.get(r["status"],()): raise ValueError("Invalid workflow transition")
            self._audit(c,aid,"status",r["status"]+" → "+status)
            if status=="resolved" and not c.execute("SELECT 1 FROM events WHERE sid=? AND type='purchase'",(r["sid"],)).fetchone(): raise ValueError("Use purchase simulation or unsuccessful for unpurchased sessions")
            if status=="recovered":
                events=[r[0] for r in c.execute("SELECT type FROM events WHERE sid=?",(r["sid"],))]
                if "purchase" in events: raise ValueError("This journey already has a purchase")
                if "add_to_cart" not in events: c.execute("INSERT INTO events(sid,type,ts) VALUES(?,?,?)",(r["sid"],"add_to_cart",time.time()))
                if "checkout" not in events: c.execute("INSERT INTO events(sid,type,ts) VALUES(?,?,?)",(r["sid"],"checkout",time.time()))
                c.execute("INSERT INTO events(sid,type,ts) VALUES(?,?,?)",(r["sid"],"purchase",time.time()))
                for a in c.execute("SELECT id FROM actions WHERE sid=? AND status='sent' AND id!=?",(r["sid"],aid)):
                    self._audit(c,a["id"],"status","Recovered via linked simulated purchase")
                c.execute("UPDATE actions SET status='recovered',updated=? WHERE sid=? AND status='sent'",(time.time(),r["sid"]))
            else: c.execute("UPDATE actions SET status=?,updated=? WHERE id=?",(status,time.time(),aid))
    def _audit(self,c,aid,kind,detail):
        c.execute("INSERT INTO action_audit(action_id,kind,detail,ts) VALUES(?,?,?,?)",(aid,kind,detail,time.time()))
    def audit(self,aid):
        with self.conn() as c:
            if not c.execute("SELECT 1 FROM actions WHERE id=?",(aid,)).fetchone(): raise ValueError("Case not found")
            return [dict(r) for r in c.execute("SELECT * FROM action_audit WHERE action_id=? ORDER BY id",(aid,))]
    def note(self,aid,note):
        if not note.strip() or len(note)>1000: raise ValueError("Note must contain 1–1000 characters")
        with self.conn() as c:
            if not c.execute("SELECT 1 FROM actions WHERE id=?",(aid,)).fetchone(): raise ValueError("Case not found")
            if c.execute("SELECT COUNT(*) FROM action_audit WHERE action_id=?",(aid,)).fetchone()[0]>=100: raise ValueError("Case history limit reached")
            self._audit(c,aid,"note",note)
    def import_rows(self,rows):
        added=0; skipped=0
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT COUNT(*) FROM imported_records").fetchone()[0]+len(rows)>1000: raise ValueError("Import record limit reached")
            for r in rows:
                if c.execute("SELECT 1 FROM imported_records WHERE fingerprint=?",(r["fingerprint"],)).fetchone(): skipped+=1; continue
                sid="IMP-"+uuid.uuid4().hex[:9].upper(); p=r["product"]; now=time.time()
                c.execute("INSERT INTO sessions VALUES(?,?,?,?,?,?)",(sid,p["name"],p["price"],r["feedback"],now,"imported"))
                c.executemany("INSERT INTO events(sid,type,ts) VALUES(?,?,?)",[(sid,e,now+i*.001) for i,e in enumerate(r["events"])])
                c.execute("INSERT INTO imported_records VALUES(?,?)",(r["fingerprint"],sid)); added+=1
        return {"added":added,"skipped":skipped}
    def reset_live(self):
        with self.conn() as c:
            c.execute("DELETE FROM actions WHERE sid IN (SELECT id FROM sessions WHERE source IN ('live','scenario'))")
            c.execute("DELETE FROM events WHERE sid IN (SELECT id FROM sessions WHERE source IN ('live','scenario'))")
            c.execute("DELETE FROM sessions WHERE source IN ('live','scenario')")
