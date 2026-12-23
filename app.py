"""Casual Flow — Signal Observatory | Python 3.9+ | python app.py --port 8001"""
import argparse,csv,io,json,os,time,datetime,threading,hashlib
from collections import Counter
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from backend import data,engine,intelligence,imports,analytics,automation,integrations,research
from backend.auth import Auth,PublicAuth
from backend.workspaces import WorkspacePool
from backend.store import Store

ROOT=Path(__file__).resolve().parent
engine.train(data.generate(1800,99))
MODEL=engine.evaluate(data.generate(500,2024))
STORE=None
POOL=None
AUTH=None

def sessions(days=0,store=None):
    rows=[engine.analyze(s) for s in (store or STORE).sessions()]
    return [s for s in rows if not days or s["created"]>=time.time()-days*86400]

def summary(rows,store=None):
    count=len(rows); bought=[s for s in rows if s["purchased"]]
    carts=[s for s in rows if "add_to_cart" in s["events"]]
    abandoned=[s for s in carts if s["stage"]=="Abandoned"]
    high=[s for s in rows if s["risk"] is not None and s["risk"]>=60]
    issues=Counter(f["type"] for s in rows for f in s["friction"])
    ids={s["id"] for s in rows}; actions=[a for a in (store or STORE).actions() if a["sid"] in ids]
    recovered={a["sid"] for a in actions if a["status"]=="recovered"}
    priorities=[]
    for k,n in issues.most_common():
        affected=[s for s in rows if any(f["type"]==k for f in s["friction"])]
        priorities.append({"type":k,"count":n,"team":engine.FRICTION[k][2],"value":sum(s["value"] for s in affected if not s["purchased"] and "add_to_cart" in s["events"])})
    trend=[]
    for i in range(6,-1,-1):
        d=datetime.datetime.now(datetime.timezone.utc).date()-datetime.timedelta(days=i)
        day=[s for s in rows if datetime.datetime.fromtimestamp(s["created"],datetime.timezone.utc).date()==d]
        trend.append({"date":d.strftime("%b %d"),"sessions":len(day),"purchases":sum(s["purchased"] for s in day),"friction":sum(bool(s["friction"]) for s in day)})
    return {"sessions":count,"conversion":round(100*len(bought)/max(1,count),1),"abandonment":round(100*len(abandoned)/max(1,len(carts)),1),"high_risk":len(high),
      "at_risk":sum(s["value"] for s in carts if not s["purchased"]),"recovered":sum(s["value"] for s in rows if s["id"] in recovered),
      "recovered_count":len(recovered),"pending":sum(a["status"]=="pending" for a in actions),"actions":len(actions),
      "funnel":[{"stage":label,"count":sum(event in s["events"] for s in rows)} for label,event in [("Visitors","visit"),("Product view","view_product"),("Added to cart","add_to_cart"),("Checkout","checkout"),("Purchase","purchase")]],
      "priorities":priorities,"trend":trend,"risk":[{"label":"Low","count":sum(s["risk"] is not None and s["risk"]<30 for s in rows)},{"label":"Medium","count":sum(s["risk"] is not None and 30<=s["risk"]<60 for s in rows)},{"label":"High","count":sum(s["risk"] is not None and 60<=s["risk"]<80 for s in rows)},{"label":"Critical","count":sum(s["risk"] is not None and s["risk"]>=80 for s in rows)}],
      "model":MODEL,"source_counts":dict(Counter(s["source"] for s in rows))}

class Handler(SimpleHTTPRequestHandler):
    def public_accounts(self): return isinstance(AUTH,PublicAuth)
    def identity(self): return AUTH.current(self.headers.get("Cookie")) if AUTH else None
    def require_user(self,write=False):
        if AUTH is None: return True
        user=self.identity()
        if self.public_accounts():
            if user or POOL.has_guest(self.headers.get("Cookie")):return True
            self.reply({"error":"Sign in or continue as guest"},401);return False
        if not user: self.reply({"error":"Sign in to access this workspace"},401); return False
        if write and user["role"]!="admin": self.reply({"error":"Analyst accounts can inspect and model data; administrators perform changes"},403); return False
        return True
    def auth_status(self):
        if not AUTH:return {"enabled":False,"user":None,"setup":False}
        if self.public_accounts():
            user=self.identity()
            return {"enabled":True,"user":user,"setup":False,"public":True,"guest":not user and POOL.has_guest(self.headers.get("Cookie"))}
        return {"enabled":True,"user":self.identity(),"setup":not AUTH.has_users()}

    def workspace(self):
        if POOL is None: return STORE
        if self.public_accounts():
            user=self.identity()
            if user:return POOL.acquire_account(AUTH.workspace_key(user["id"]))
        store,cookie=POOL.acquire(self.headers.get("Cookie"),allow_create=not self.public_accounts()); self.workspace_cookie=cookie; return store
    def reply(self,body,code=200):
        raw=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(raw))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(raw)
    def end_headers(self):
        if getattr(self,"workspace_cookie",None): self.send_header("Set-Cookie",self.workspace_cookie); self.workspace_cookie=None
        for cookie in getattr(self,"extra_cookies",[]):self.send_header("Set-Cookie",cookie)
        self.extra_cookies=[]
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'")
        self.send_header("Referrer-Policy","no-referrer")
        super().end_headers()
    def do_GET(self):
        url=urlsplit(self.path); p=url.path
        if not p.startswith("/api/"): return super().do_GET()
        try:
            if p=="/api/health": return self.reply({"status":"ok","app":"Casual Flow","product":"Casual Flow 5.0","database":"SQLite","mode":"public accounts" if self.public_accounts() else "accounts" if AUTH else "isolated demo" if POOL else "local demo"})
            if p=="/api/auth/status": return self.reply(self.auth_status())
            if not self.require_user(): return
            if p=="/api/auth/users":
                if not AUTH:return self.reply({"error":"Account mode disabled"},404)
                if self.public_accounts():return self.reply({"error":"Account administration is local-only"},403)
                if not self.require_user(write=True):return
                return self.reply(AUTH.users())
            store=self.workspace()
            if p=="/api/workspace":
                user=self.identity()
                return self.reply({"mode":("accounts" if user else "isolated demo") if self.public_accounts() else "accounts" if AUTH else "isolated demo" if POOL else "local demo","imports":POOL is None and (not AUTH or user["role"]=="admin"),"role":user["role"] if user else "guest","user":user})
            if p=="/api/automation": return self.reply(automation.status(store))
            if p=="/api/automation/events": return self.reply(automation.status(store)["events"])
            if p=="/api/research": return self.reply(automation.snapshot(store,sessions(0,store)))
            if p.startswith("/api/research/session/"): return self.reply(automation.session_analysis(store,p.rsplit("/",1)[-1]))
            if p=="/api/connectors": return self.reply({"connectors":integrations.readiness(bool(AUTH and POOL is None and self.identity()["role"]=="admin")),"external_mode":"Explicit local administrator test only; customer workflow remains simulated"})
            if p=="/api/products": return self.reply(data.PRODUCTS)
            if p=="/api/scenarios": return self.reply([{"id":k,"name":v["name"],"events":v["events"],"feedback":v["feedback"]} for k,v in data.SCENARIOS.items()])
            if p=="/api/model": return self.reply(MODEL)
            if p=="/api/actions": return self.reply(store.actions())
            if p.startswith("/api/cases/"): return self.reply(store.audit(int(p.split("/")[-1])))
            if p.startswith("/api/sessions/"):
                row=store.get(p.split("/")[-1])
                return self.reply(engine.analyze(row)) if row else self.reply({"error":"Session not found"},404)
            q=parse_qs(url.query); days=int(q.get("days",[0])[0])
            if days not in (0,7,30):raise ValueError("Date range must be 0, 7 or 30 days")
            rows=sessions(days,store)
            if p=="/api/bootstrap":
                acts=store.actions(); ordered=sorted(rows,key=lambda s:(s["risk"] or 0,s["created"]),reverse=True)
                return self.reply({"overview":summary(rows,store),"sessions":ordered,"actions":acts,"products":data.PRODUCTS,"scenarios":[{"id":k,"name":v["name"],"events":v["events"],"feedback":v["feedback"]} for k,v in data.SCENARIOS.items()],"opportunities":intelligence.opportunity(rows,acts),"productIntel":intelligence.product_intel(rows),"topology":analytics.topology(rows)})
            if p=="/api/topology":return self.reply(analytics.topology(rows))
            if p=="/api/opportunities": return self.reply(intelligence.opportunity(rows,store.actions()))
            if p=="/api/product-intelligence": return self.reply(intelligence.product_intel(rows))
            if p=="/api/overview": return self.reply(summary(rows,store))
            if p=="/api/sessions": return self.reply(sorted(rows,key=lambda s:(s["risk"] or 0,s["created"]),reverse=True))
            if p=="/api/export":
                f=io.StringIO(); w=csv.writer(f); w.writerow(["Session","Product","Value INR","Source","Stage","Risk score","Primary friction","Feedback"])
                safe=lambda v: ("'"+str(v)) if str(v).startswith(("=","+","-","@","\t","\r")) else v
                for s in rows: w.writerow([safe(x) for x in [s["id"],s["product"],s["value"],s["source"],s["stage"],s["risk"],s["friction"][0]["type"] if s["friction"] else "",s["feedback"]]])
                raw=f.getvalue().encode("utf-8-sig"); self.send_response(200); self.send_header("Content-Type","text/csv"); self.send_header("Content-Disposition","attachment; filename=casualflow-report.csv"); self.send_header("Cache-Control","no-store"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw); return
            return self.reply({"error":"Unknown API endpoint"},404)
        except PermissionError as e:return self.reply({"error":str(e)},401)
        except RuntimeError as e: return self.reply({"error":str(e)},503)
        except (ValueError,TypeError) as e: return self.reply({"error":str(e)},400)
        except Exception:
            import traceback; traceback.print_exc(); return self.reply({"error":"Server error. Check terminal logs."},500)
    def do_POST(self):
        p=urlsplit(self.path).path
        try:
            if self.headers.get("Sec-Fetch-Site")=="cross-site": return self.reply({"error":"Cross-site write blocked"},403)
            origin=self.headers.get("Origin")
            if origin and urlsplit(origin).netloc!=self.headers.get("Host"): return self.reply({"error":"Origin mismatch"},403)
            if self.public_accounts() and self.headers.get_content_type()!="application/json":return self.reply({"error":"Expected application/json"},415)
            length=int(self.headers.get("Content-Length",0))
            if not 0<length<=65536: return self.reply({"error":"Invalid request size"},400)
            b=json.loads(self.rfile.read(length))
            if not isinstance(b,dict): raise ValueError("Expected a JSON object")
            if p.startswith("/api/auth/"):
                if not AUTH:return self.reply({"error":"Account mode disabled"},404)
                if self.public_accounts():
                    if p in ("/api/auth/setup","/api/auth/users"):
                        return self.reply({"error":"Account administration is local-only"},403)
                    if p in ("/api/auth/register","/api/auth/login"):
                        if p.endswith("/register"):
                            user,cookie=AUTH.register(b.get("email"),b.get("name"),b.get("password"),b.get("organization",""))
                        else:user,cookie=AUTH.login(b.get("identifier",b.get("email",b.get("username"))),b.get("password"))
                        AUTH.logout(self.headers.get("Cookie"))
                        self.extra_cookies=[cookie,POOL.clear_cookie()]
                        return self.reply({"user":user},201 if p.endswith("/register") else 200)
                    if p=="/api/auth/guest":
                        if self.identity():return self.reply({"error":"Sign out before entering guest mode"},403)
                        _,cookie=POOL.acquire(self.headers.get("Cookie"))
                        self.extra_cookies=[AUTH.logout(self.headers.get("Cookie"))]+([cookie] if cookie else [])
                        return self.reply({"guest":True})
                    if p=="/api/auth/logout":
                        self.extra_cookies=[AUTH.logout(self.headers.get("Cookie")),POOL.clear_cookie()]
                        return self.reply({"ok":True})
                    return self.reply({"error":"Unknown authentication endpoint"},404)
                if p=="/api/auth/setup":
                    AUTH.create(b["username"],b["password"],first=True)
                    user,self.workspace_cookie=AUTH.login(b["username"],b["password"]);return self.reply({"user":user},201)
                if p=="/api/auth/login":
                    user,self.workspace_cookie=AUTH.login(b["username"],b["password"]);return self.reply({"user":user})
                if p=="/api/auth/logout":
                    self.workspace_cookie=AUTH.logout(self.headers.get("Cookie"));return self.reply({"ok":True})
                if p=="/api/auth/users":
                    if not self.require_user(write=True):return
                    return self.reply(AUTH.create(b["username"],b["password"],role=b.get("role","analyst")),201)
                return self.reply({"error":"Unknown authentication endpoint"},404)
            if not self.require_user(write=p not in ("/api/impact","/api/assistant","/api/analyze")): return
            store=self.workspace()
            if p=="/api/automation/policy": return self.reply(automation.save_policy(store,b))
            if p=="/api/automation/queue": return self.reply(automation.queue(store,str(b["session"]),b.get("key")))
            if p=="/api/automation/move":
                r=automation.move(store,int(b["id"]),str(b["action"]))
                if b["action"]=="advance":r["processed"]=automation.process_due(store)
                return self.reply(r)
            if p=="/api/automation/process": return self.reply(automation.process_due(store))
            if p=="/api/automation/ticket": return self.reply(automation.resolve_ticket(store,int(b["id"])))
            if p=="/api/research/train": return self.reply(automation.train_batch(store,b["seed"],b["count"]))
            if p=="/api/research/experiment": return self.reply(automation.save_experiment(store,b["seed"],b["n"]))
            if p in ("/api/connectors/test","/api/connectors/replay"):
                if POOL is not None or AUTH is None or self.identity()["role"]!="admin":return self.reply({"error":"Connector testing requires local administrator account mode"},403)
                if b.get("confirm")!="SEND TEST":raise ValueError("Explicit SEND TEST confirmation required")
                channel=str(b["channel"]);event=None
                with store.conn() as c:
                    c.execute("BEGIN IMMEDIATE")
                    if c.execute("SELECT 1 FROM fx_audit WHERE kind='connector_test' AND ts>?",(time.time()-30,)).fetchone():raise ValueError("Wait at least 30 seconds between connector tests")
                    if p.endswith("/replay"):
                        row=c.execute("SELECT * FROM fx_events WHERE id=?",(int(b["event_id"]),)).fetchone()
                        if not row:raise ValueError("Local demo event not found")
                        payload=json.loads(row["payload"])
                        key="fx-replay-"+hashlib.sha256((str(Path(store.path).resolve())+str(row["id"])+channel).encode()).hexdigest()[:24]
                        event={"key":key,"job":row["job"],"channel":payload["channel"],"message":payload.get("message","Casual Flow simulated recovery test"),"discount_percent":payload.get("discount_percent",0)}
                    automation.audit(c,None,"connector_test","Explicit test replay" if event else "Explicit operator connectivity test")
                return self.reply(integrations.send_test(channel,event))
            if p=="/api/impact":
                return self.reply(intelligence.impact(sessions(int(b.get("days",0)),store),store.actions(),b["coverage"],b["success"],b["cost"]))
            if p=="/api/cases/note":
                store.note(int(b["id"]),str(b["note"])); return self.reply({"ok":True})
            if p=="/api/import":
                if POOL is not None: return self.reply({"error":"CSV imports are local-only to protect visitor privacy."},403)
                rows,errors=imports.validate(b.get("csv",""))
                result={"valid":len(rows),"errors":errors,"preview":[{"line":r["line"],"product":r["product"]["name"],"event_count":len(r["events"])} for r in rows[:8]]}
                if b.get("commit"):
                    if errors: raise ValueError("Correct all validation errors before import")
                    result.update(store.import_rows(rows))
                return self.reply(result)
            if p=="/api/start":
                sid=store.start(str(b["product"])); return self.reply(engine.analyze(store.get(sid)),201)
            if p=="/api/events":
                sid=str(b["session"]); store.event(sid,str(b["type"]),str(b.get("feedback","")))
                if b["type"]=="abandon":automation.queue(store,sid,auto=True)
                if b["type"]=="purchase":automation.process_due(store)
                return self.reply(engine.analyze(store.get(sid)))
            if p=="/api/scenarios":
                sid=store.scenario(str(b["scenario"])); row=engine.analyze(store.get(sid))
                if "abandon" in row["events"]:automation.queue(store,sid,auto=True)
                return self.reply(row,201)
            if p=="/api/analyze":
                ev=b.get("events",[])
                if not isinstance(ev,list) or len(ev)>100: raise ValueError("Provide an event list of at most 100 entries")
                return self.reply(engine.analyze({"events":[str(e) for e in ev],"product":"test product","feedback":str(b.get("feedback",""))[:1000],"id":"TEST","timeline":[],"value":0}))
            if p=="/api/trigger":
                s=store.get(str(b["session"]))
                if not s: raise ValueError("Session not found")
                f=next((f for f in engine.analyze(s)["friction"] if f["type"]==b["type"]),None)
                if not f: raise ValueError("Friction not detected on session")
                return self.reply({"id":store.add_action(s["id"],f["type"],f["team"],str(b.get("message",f["message"]))),"ok":True})
            if p=="/api/actions":
                store.move(int(b["id"]),str(b["status"])); automation.process_due(store); return self.reply({"ok":True})
            if p=="/api/reset":
                if b.get("confirm")!="RESET LIVE": raise ValueError("Confirmation required")
                store.reset_live(); return self.reply({"ok":True})
            if p=="/api/assistant":
                q=str(b["question"]).lower().strip(); rows=sessions(int(b.get("days",0)),store); s=store.get(str(b.get("session",""))); o=summary(rows,store)
                if s:
                    a=engine.analyze(s); f=a["friction"][0] if a["friction"] else None
                    answer=(f"{a['id']} · {a['product']}. Stage: {a['stage']}. Risk score: {a['risk'] if a['risk'] is not None else 'not applicable'}. "
                    +(f"Likely cause: {f['cause']}. Evidence: {', '.join(f['evidence'])}. Recommended action: {f['action']}." if f else "No configured friction rule triggered."))
                elif "recover" in q or "revenue" in q:
                    answer=f"Recorded recovery actions: {o['actions']}; pending approvals: {o['pending']}; attributed recovered journeys: {o['recovered_count']}; recovered cart value: INR {o['recovered']:,}. Unpurchased cart value: INR {o['at_risk']:,} (not confirmed loss)."
                elif "risk" in q:
                    top=[s for s in sorted(rows,key=lambda s:s['risk'] or 0,reverse=True) if s['risk'] is not None][:5]
                    answer=f"{o['high_risk']} journeys have scores of 60 or more. Highest scores: "+", ".join(f"{s['id']} ({s['risk']})" for s in top)+"."
                else:
                    answer=f"Across {o['sessions']} sessions, conversion is {o['conversion']}%, cart abandonment is {o['abandonment']}%. Leading friction: "+", ".join(f"{f['type']} ({f['count']} affected)" for f in o['priorities'][:3])+"."
                return self.reply({"answer":answer,"mode":"Data-grounded local assistant (rules; no LLM)"})
            return self.reply({"error":"Unknown API endpoint"},404)
        except PermissionError as e:return self.reply({"error":str(e)},401)
        except RuntimeError as e: return self.reply({"error":str(e)},503)
        except (ValueError,KeyError,TypeError) as e: return self.reply({"error":str(e)},400)
        except Exception:
            import traceback; traceback.print_exc(); return self.reply({"error":"Server error. Check terminal logs."},500)
def main():
    global STORE,POOL,AUTH
    parser=argparse.ArgumentParser(); parser.add_argument("--port",type=int,default=int(os.environ.get("PORT","8001"))); parser.add_argument("--host",default="127.0.0.1"); parser.add_argument("--db",default=os.environ.get("CASUALFLOW_DB",os.environ.get("JOURNEYIQ_DB",str(ROOT/"data"/"journeyiq.db")))); parser.add_argument("--public-demo",action="store_true"); parser.add_argument("--secure-cookie",action="store_true"); parser.add_argument("--accounts",action="store_true"); parser.add_argument("--public-accounts",action="store_true",help="Enable self-service synthetic accounts with public demo mode"); parser.add_argument("--auth-db",default=None); parser.add_argument("--local-demo",action="store_true",help="Legacy unrestricted loopback research sandbox"); args=parser.parse_args()
    if not (args.local_demo or args.accounts or args.public_demo or args.public_accounts):
        args.public_demo=args.public_accounts=True
    if args.local_demo and (args.accounts or args.public_demo or args.public_accounts):parser.error("--local-demo cannot be combined with account or public modes")
    if args.public_accounts and not args.public_demo:parser.error("--public-accounts requires --public-demo")
    if args.host not in ("127.0.0.1","localhost") and not args.public_demo: parser.error("Use --public-demo for non-local binding")
    if args.accounts and (args.public_demo or args.host not in ("127.0.0.1","localhost")): parser.error("Account mode is local-only and cannot be combined with guest demo")
    if args.accounts: AUTH=Auth(args.auth_db or str(Path(args.db).with_suffix(".auth.db")))
    if args.public_demo:
        secure=args.secure_cookie or os.environ.get("CASUALFLOW_SECURE_COOKIE",os.environ.get("JOURNEYIQ_SECURE_COOKIE","1" if os.environ.get("RENDER","").lower()=="true" else "0"))=="1"
        POOL=WorkspacePool(os.environ.get("CASUALFLOW_WORKSPACES",os.environ.get("JOURNEYIQ_WORKSPACES",str(ROOT/"data"/"workspaces"))),secure_cookie=secure)
        if args.public_accounts:AUTH=PublicAuth(args.auth_db or POOL.root/"members"/"auth.db",secure_cookie=secure)
    else: STORE=Store(args.db)
    server=ThreadingHTTPServer((args.host,args.port),partial(Handler,directory=str(ROOT/"static")))
    actual=server.server_port
    print(f"Casual Flow 5.0 — http://localhost:{actual} (keep this terminal running)",flush=True)
    print(f"API health: http://localhost:{actual}/api/health",flush=True)
    stop=threading.Event()
    def scheduler():
        while not stop.wait(5):
            try:
                if POOL:
                    with POOL.lock: active=list(POOL.active.values())
                else: active=[STORE]
                for workspace_store in active:automation.process_due(workspace_store)
            except Exception as exc:print("Scheduler error:",type(exc).__name__,flush=True)
    worker=threading.Thread(target=scheduler,daemon=True);worker.start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: stop.set();worker.join(timeout=10);server.server_close()
if __name__=="__main__": main()
