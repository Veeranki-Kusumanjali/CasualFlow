import json,math,tempfile,threading,time,unittest,os
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer
from urllib.request import build_opener,Request,HTTPCookieProcessor
from urllib.error import HTTPError
from http.cookiejar import CookieJar
from unittest.mock import patch,MagicMock
import app
from backend import research as r,automation as a,integrations as i,engine
from backend.store import Store
from backend.auth import Auth
from backend.workspaces import WorkspacePool

class ResearchTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/"db.sqlite")
        self.sid=self.store.scenario("payment")
    def tearDown(self):self.tmp.cleanup()
    def test_trial_balance_and_survival(self):
        m=r.baseline();self.assertEqual(m.n,10240)
        for g in r.GROUPS:
            for arm in r.ARMS:
                e=m.estimate(g,arm);self.assertEqual(e["n"],80);self.assertEqual(e["control_n"],80)
                self.assertTrue(0<=e["p"]<=1);self.assertLessEqual(e["low"],e["uplift"]+1e-5);self.assertGreaterEqual(e["high"],e["uplift"]-1e-5)
                c=m.curve(g,arm);self.assertEqual(c[0]["unconverted"],1);self.assertTrue(all(x["unconverted"]>=y["unconverted"] for x,y in zip(c,c[1:])))
                self.assertAlmostEqual(c[-1]["unconverted"],1-e["p"],places=4)
    def test_profit_constraints_and_counterfactual(self):
        s=engine.analyze(self.store.get(self.sid));p=r.policy({"budget":100,"max_discount":4})
        d=r.decision(s,p,r.baseline())
        self.assertTrue(all(x["discount"]<=4 for x in d["alternatives"]))
        self.assertLessEqual(d["arm"]["max_cost"],100)
        rows=[engine.analyze(s) for s in self.store.sessions()]
        alloc=r.allocation(rows,p,r.baseline());self.assertLessEqual(alloc["reserved"],100)
        self.assertEqual(len(alloc["rows"]),len({x["sid"] for x in alloc["rows"]}))
        d=a.session_analysis(self.store,self.sid);self.assertEqual(len(d["survival"]),2)
        dna=r.dna(rows);self.assertEqual(dna["sessions"],len(rows))
        for x in dna["fusion"]:self.assertEqual(x["count"],x["both"]+x["events"]+x["text"])
    def test_independent_experiment_and_batch(self):
        m=r.baseline();p=r.policy({})
        x=r.experiment(123,120,p,m);self.assertEqual(x,r.experiment(123,120,p,m));self.assertEqual(sum(g["n"] for g in x["arms"]),120)
        self.assertTrue(all(0<=g["rate"]<=1 for g in x["arms"]))
        self.assertEqual(a.save_experiment(self.store,123,90)["sample"],90)
        self.assertEqual(a.train_batch(self.store,888,10)["n"],11520)
        self.assertEqual(a.model(self.store).n,11520)
        with self.assertRaises(ValueError):a.train_batch(self.store,888,10)
        with self.assertRaises(ValueError):r.experiment(4205,90,p,m)
    def test_scheduler_idempotency_followup_purchase(self):
        a.save_policy(self.store,{"max_contacts":2,"auto_approve":True,"followup_minutes":1})
        job=a.queue(self.store,self.sid,"support:0:0")
        self.assertTrue(job["queued"]);self.assertFalse(a.queue(self.store,self.sid,"support:0:0")["queued"])
        self.assertEqual(a.process_due(self.store)["executed"],0)
        a.move(self.store,job["id"],"approve")
        self.assertEqual(a.process_due(self.store)["executed"],1)
        ss=a.status(self.store);self.assertEqual(ss["counts"]["scheduled"],1)
        self.assertEqual(len(ss["tickets"]),1);self.assertEqual(len(ss["crm"]),1);self.assertEqual(len(ss["events"]),1)
        self.assertEqual(a.process_due(self.store)["executed"],0)
        a.resolve_ticket(self.store,ss["tickets"][0]["id"])
        self.store.event(self.sid,"purchase")
        self.assertEqual(a.process_due(self.store)["cancelled"],1)
        ss=a.status(self.store);self.assertEqual(ss["crm"][0]["stage"],"Purchase observed")
        self.assertEqual(ss["tickets"][0]["status"],"resolved")
        self.store.reset_live();self.assertEqual(a.status(self.store)["counts"],{})
    def test_discount_policy_and_budget(self):
        a.save_policy(self.store,{"budget":1})
        self.assertFalse(a.queue(self.store,self.sid,"email:0:0")["queued"])
        a.save_policy(self.store,{"consent_demo":False})
        with self.assertRaises(ValueError):a.queue(self.store,self.sid,"discount:0:5")
        a.save_policy(self.store,{"max_discount":5,"budget":5000})
        with self.assertRaises(ValueError):a.queue(self.store,self.sid,"discount:0:10")
        j=a.queue(self.store,self.sid,"discount:0:5");a.move(self.store,j["id"],"approve");a.process_due(self.store)
        x=a.status(self.store);self.assertEqual(len(x["coupons"]),1);self.assertEqual(x["coupons"][0]["discount"],5)
        self.assertLessEqual(x["reserved"],5000)
        with self.assertRaises(ValueError):a.move(self.store,j["id"],"approve")
    def test_scheduler_blocks_revoked_consent(self):
        j=a.queue(self.store,self.sid,"whatsapp:0:0");a.move(self.store,j["id"],"approve")
        a.save_policy(self.store,{"consent_demo":False});self.assertEqual(a.process_due(self.store)["blocked"],1)
        self.assertFalse(a.status(self.store)["events"])
    def test_integrations_mocked_transports(self):
        with patch.dict(os.environ,{"FRICTIONIQ_ENABLE_CONNECTORS":"1","FRICTIONIQ_SMTP_HOST":"mail.example.invalid","FRICTIONIQ_SMTP_FROM":"from@example.invalid","FRICTIONIQ_TEST_EMAIL":"to@example.invalid","FRICTIONIQ_N8N_WEBHOOK":"https://example.invalid/test"},clear=False):
            smtp=MagicMock();smtp.__enter__.return_value=smtp
            with patch("backend.integrations.smtplib.SMTP",return_value=smtp) as transport:
                self.assertTrue(i.send_test("email")["accepted"]);smtp.starttls.assert_called_once();smtp.send_message.assert_called_once()
            resp=MagicMock();resp.__enter__.return_value=resp;resp.status=200
            opener=MagicMock();opener.open.return_value=resp
            with patch("backend.integrations.build_opener",return_value=opener):
                self.assertTrue(i.send_test("n8n")["accepted"]);body=json.loads(opener.open.call_args.args[0].data)
                self.assertTrue(body["test"]);self.assertNotIn("customer_id",body)
                self.assertTrue(i.send_test("n8n",{"key":"safe-test","job":1,"channel":"email","message":"Simulated cart reminder","discount_percent":0})["accepted"])
                replay=json.loads(opener.open.call_args.args[0].data);self.assertTrue(replay["simulation_only"]);self.assertEqual(replay["idempotency_key"],"safe-test")

class FrictionHTTPTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);app.STORE=Store(self.root/"store.db");app.POOL=None;app.AUTH=None
        self.server=ThreadingHTTPServer(("127.0.0.1",0),partial(app.Handler,directory=str(app.ROOT/"static")));self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.base=f"http://127.0.0.1:{self.server.server_port}";self.client=build_opener(HTTPCookieProcessor(CookieJar()))
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();app.AUTH=None;app.POOL=None;self.tmp.cleanup()
    def req(self,path,body=None,client=None):
        r=Request(self.base+"/api/"+path,data=json.dumps(body).encode() if body is not None else None,headers={"Content-Type":"application/json"})
        with (client or self.client).open(r,timeout=10) as resp:return json.loads(resp.read())
    def err(self,n,path,body=None,client=None):
        with self.assertRaises(HTTPError) as e:self.req(path,body,client)
        self.assertEqual(e.exception.code,n)
    def test_live_end_to_end_and_event_trigger(self):
        self.req("automation/policy",{"enabled":True,"auto_approve":True})
        s=self.req("scenarios",{"scenario":"payment"});q=self.req("automation")
        self.assertEqual(len(q["jobs"]),1);j=q["jobs"][0];self.assertEqual(j["sid"],s["id"])
        self.req("automation/move",{"id":j["id"],"action":"advance"})
        q=self.req("automation");self.assertEqual(q["counts"]["executed"],1)
        self.assertEqual(len(self.req("automation/events")),1)
        self.assertEqual(self.req("research/session/"+s["id"])["sid"],s["id"]);self.assertTrue(self.req("research")["coverage"])
        self.err(403,"connectors/test",{"channel":"email","confirm":"SEND TEST"})
    def test_analyst_and_public_guest_isolation(self):
        app.AUTH=Auth(self.root/"users.db");self.req("auth/setup",{"username":"owner","password":"password-strong-12"})
        self.req("auth/users",{"username":"analyst","password":"password-strong-12","role":"analyst"})
        reader=build_opener(HTTPCookieProcessor(CookieJar()));self.req("auth/login",{"username":"analyst","password":"password-strong-12"},reader)
        self.assertIn("training_n",self.req("research",client=reader))
        self.err(403,"automation/policy",{"enabled":True},reader);self.err(403,"research/train",{"seed":99,"count":10},reader)
        app.AUTH=None;app.POOL=WorkspacePool(self.root/"guests")
        x=build_opener(HTTPCookieProcessor(CookieJar()));y=build_opener(HTTPCookieProcessor(CookieJar()))
        self.req("automation/policy",{"enabled":True,"auto_approve":True},x)
        self.req("scenarios",{"scenario":"payment"},x)
        self.assertTrue(self.req("automation",client=x)["jobs"]);self.assertFalse(self.req("automation",client=y)["jobs"])
        self.err(403,"connectors/test",{"channel":"n8n","confirm":"SEND TEST"},x)
        self.err(403,"connectors/replay",{"channel":"n8n","event_id":1,"confirm":"SEND TEST"},x)
