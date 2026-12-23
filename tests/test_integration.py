import json,tempfile,unittest,threading
from functools import partial
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
import app
from backend.store import Store
from backend import data,engine

class IntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.db=Path(cls.tmp.name)/"test.db"
        app.STORE=Store(cls.db)
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),partial(app.Handler,directory=str(app.ROOT/"static")))
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join(); cls.tmp.cleanup()
    def req(self,path,body=None):
        r=Request(self.base+path,data=json.dumps(body).encode() if body is not None else None,headers={"Content-Type":"application/json"})
        with urlopen(r,timeout=5) as resp: return json.loads(resp.read())
    def test_health_and_dashboard(self):
        self.assertEqual(self.req("/api/health")["status"],"ok")
        o=self.req("/api/overview")
        self.assertGreaterEqual(o["sessions"],600)
        self.assertEqual(len(o["funnel"]),5)
        self.assertTrue(o["priorities"])
        self.assertEqual(len(self.req("/api/products")),6)
        self.assertEqual(len(self.req("/api/scenarios")),7)
        with urlopen(self.base+"/") as resp: self.assertIn(b"Casual Flow",resp.read())
        with urlopen(self.base+"/api/export") as resp: self.assertIn(b"Risk score",resp.read())
    def test_payment_recovery_and_persistence(self):
        before=self.req("/api/overview")["recovered"]
        s=self.req("/api/scenarios",{"scenario":"payment"})
        self.assertEqual(s["friction"][0]["type"],"Payment failure")
        self.assertEqual(s["stage"],"Abandoned")
        f=s["friction"][0]
        a=self.req("/api/trigger",{"session":s["id"],"type":f["type"],"message":f["message"]})["id"]
        self.assertEqual(a,self.req("/api/trigger",{"session":s["id"],"type":f["type"]})["id"])
        with self.assertRaises(HTTPError): self.req("/api/actions",{"id":a,"status":"recovered"})
        for status in ("approved","sent","recovered"): self.assertTrue(self.req("/api/actions",{"id":a,"status":status})["ok"])
        after=self.req("/api/overview")
        self.assertEqual(after["recovered"],before+s["value"])
        self.assertTrue(Store(self.db).get(s["id"])["events"].count("purchase")==1)
        self.assertEqual(self.req("/api/sessions/"+s["id"])["stage"],"Purchased")
    def test_storefront_validation(self):
        s=self.req("/api/start",{"product":"P101"})
        with self.assertRaises(HTTPError): self.req("/api/events",{"session":s["id"],"type":"purchase"})
        for e in ("add_to_cart","checkout","payment_failed","abandon"):
            s=self.req("/api/events",{"session":s["id"],"type":e})
        self.assertIn("Payment failure",[f["type"] for f in s["friction"]]); self.assertEqual(s["stage"],"Abandoned")
        ans=self.req("/api/assistant",{"question":"why?","session":s["id"]})
        self.assertIn(s["id"],ans["answer"])
    def test_post_purchase_support(self):
        s=self.req("/api/scenarios",{"scenario":"post"})
        f=next(f for f in s["friction"] if f["type"]=="Post-purchase concern")
        a=self.req("/api/trigger",{"session":s["id"],"type":f["type"]})["id"]
        for status in ("approved","sent","resolved"): self.req("/api/actions",{"id":a,"status":status})
        self.assertEqual(self.req("/api/sessions/"+s["id"])["events"].count("purchase"),1)
    def test_all_scenarios(self):
        for k in data.SCENARIOS:
            s=self.req("/api/scenarios",{"scenario":k})
            self.assertTrue(s["friction"],k)
        self.assertGreaterEqual(self.req("/api/model")["test_size"],500)
    def test_no_future_purchase_signal(self):
        self.assertEqual(engine.features(["visit","payment_failed","purchase","support_chat","payment_failed"]),engine.features(["visit","payment_failed"]))

if __name__=="__main__": unittest.main()
