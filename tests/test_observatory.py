import http.cookiejar,json,tempfile,threading,unittest
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer
from urllib.request import build_opener,HTTPCookieProcessor,Request
from urllib.error import HTTPError
import app
from backend.store import Store
from backend.auth import Auth

class ObservatoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        app.STORE=Store(self.root/"store.db");app.POOL=None;app.AUTH=None
        self.server=ThreadingHTTPServer(("127.0.0.1",0),partial(app.Handler,directory=str(app.ROOT/"static")))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.base=f"http://127.0.0.1:{self.server.server_port}"
        self.client=self.make_client()
    def make_client(self):return build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();app.AUTH=None;app.POOL=None;self.tmp.cleanup()
    def req(self,path,body=None,client=None):
        r=Request(self.base+"/api/"+path,data=json.dumps(body).encode() if body is not None else None,headers={"Content-Type":"application/json"})
        with (client or self.client).open(r,timeout=5) as resp:return json.loads(resp.read())
    def error(self,code,path,body=None,client=None):
        with self.assertRaises(HTTPError) as cm:self.req(path,body,client)
        self.assertEqual(cm.exception.code,code)
    def test_bootstrap_topology_invariants(self):
        b=self.req("bootstrap")
        self.assertEqual(len(b["sessions"]),b["overview"]["sessions"])
        t=b["topology"]
        self.assertEqual(len(t["stages"]),5)
        for row in t["heatmap"]:self.assertEqual(row["total"],sum(row["counts"]))
        self.assertEqual(sum(sum(s["terminal"].values()) for s in t["stages"]),len(b["sessions"]))
        self.assertEqual(b["topology"],self.req("topology"))
        self.assertEqual(self.req("bootstrap?days=7")["overview"],self.req("overview?days=7"))
        self.error(400,"bootstrap?days=999")
    def test_accounts_authorization_and_logout(self):
        app.AUTH=Auth(self.root/"auth.db");admin=self.client;analyst=self.make_client()
        self.assertTrue(self.req("auth/status")["setup"])
        self.error(401,"bootstrap")
        self.error(401,"scenarios",{"scenario":"payment"})
        user=self.req("auth/setup",{"username":"owner","password":"local-test-strong-password"},admin)["user"]
        self.assertEqual(user["role"],"admin")
        self.error(400,"auth/setup",{"username":"second","password":"local-test-strong-password"},analyst)
        self.assertEqual(len(self.req("bootstrap",client=admin)["sessions"]),600)
        self.req("auth/users",{"username":"reviewer","password":"reviewer-password-12","role":"analyst"},admin)
        self.error(400,"auth/login",{"username":"reviewer","password":"wrong"},analyst)
        self.assertEqual(self.req("auth/login",{"username":"reviewer","password":"reviewer-password-12"},analyst)["user"]["role"],"analyst")
        self.assertEqual(self.req("workspace",client=analyst)["imports"],False)
        self.assertEqual(len(self.req("bootstrap",client=analyst)["sessions"]),600)
        self.error(403,"scenarios",{"scenario":"payment"},analyst)
        self.error(403,"import",{"csv":"","commit":True},analyst)
        self.error(403,"auth/users",client=analyst)
        self.assertTrue(self.req("impact",{"coverage":50,"success":20,"cost":10},analyst)["eligible"]>0)
        s=self.req("scenarios",{"scenario":"payment"},admin)
        self.assertTrue(s["friction"])
        self.req("auth/logout",{},admin);self.error(401,"bootstrap",client=admin)
    def test_storefront_stage_validation(self):
        s=self.req("start",{"product":"P104"});sid=s["id"]
        self.req("events",{"session":sid,"type":"add_to_cart"})
        self.error(400,"events",{"session":sid,"type":"add_to_cart"})
        self.req("events",{"session":sid,"type":"checkout"})
        self.req("events",{"session":sid,"type":"purchase"})
        self.error(400,"events",{"session":sid,"type":"payment_failed"})
        self.req("events",{"session":sid,"type":"support_chat"})
        self.assertEqual(self.req("sessions/"+sid)["stage"],"Purchased")
