import http.cookiejar,json,tempfile,threading,unittest
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer
from urllib.request import build_opener,HTTPCookieProcessor,Request
from urllib.error import HTTPError
import app
from backend.store import Store
from backend.workspaces import WorkspacePool

class StudioTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        app.POOL=None; app.STORE=Store(self.root/"local.db")
        self.server=ThreadingHTTPServer(("127.0.0.1",0),partial(app.Handler,directory=str(app.ROOT/"static")))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.base=f"http://127.0.0.1:{self.server.server_port}"
        self.client=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(); app.POOL=None;self.tmp.cleanup()
    def req(self,p,body=None,client=None,headers=None):
        req=Request(self.base+"/api/"+p,data=json.dumps(body).encode() if body is not None else None,headers={"Content-Type":"application/json",**(headers or {})})
        with (client or self.client).open(req,timeout=5) as r:return json.loads(r.read())
    def test_opportunity_score_and_impact(self):
        opp=self.req("opportunities")
        self.assertTrue(opp)
        self.assertEqual(len({x["id"] for x in opp}),len(opp))
        for x in opp:
            self.assertAlmostEqual(x["priority"],sum(x["breakdown"].values()),places=1)
            self.assertLessEqual(x["priority"],100)
        result=self.req("impact",{"coverage":100,"success":20,"cost":50})
        self.assertEqual(result["eligible"],result["selected"]); self.assertEqual(result["gross"],round(result["selected_value"]*.2));self.assertEqual(result["cost"],result["selected"]*50)
        self.assertEqual(result["gross_less_intervention_cost"],result["gross"]-result["cost"])
        with self.assertRaises(HTTPError): self.req("impact",{"coverage":101,"success":20,"cost":50})
    def test_case_audit_and_notes(self):
        s=self.req("scenarios",{"scenario":"payment"})
        aid=self.req("trigger",{"session":s["id"],"type":s["friction"][0]["type"]})["id"]
        self.req("cases/note",{"id":aid,"note":"Review evidence before sending."})
        self.req("actions",{"id":aid,"status":"approved"})
        self.req("actions",{"id":aid,"status":"sent"})
        self.req("actions",{"id":aid,"status":"recovered"})
        history=self.req(f"cases/{aid}"); self.assertEqual(len(history),5)
        self.assertEqual(history[1]["kind"],"note");self.assertTrue(history[-1]["detail"].endswith("recovered"))
        self.assertEqual(Store(self.root/"local.db").audit(aid)[1]["detail"],"Review evidence before sending.")
    def test_product_aggregate(self):
        prods=self.req("product-intelligence");self.assertEqual(len(prods),6)
        self.assertEqual(sum(x["sessions"] for x in prods),self.req("overview")["sessions"])
    def test_import_preview_dedupe_and_reset(self):
        content="product_id,events,feedback\nP104,visit|view_product|add_to_cart|checkout|payment_failed|abandon,Payment failed\n"
        before=self.req("overview")["sessions"]
        x=self.req("import",{"csv":content,"commit":False});self.assertEqual(x["valid"],1);self.assertFalse(x["errors"])
        self.assertEqual(self.req("overview")["sessions"],before)
        x=self.req("import",{"csv":content,"commit":True});self.assertEqual(x["added"],1)
        x=self.req("import",{"csv":content,"commit":True});self.assertEqual(x["skipped"],1)
        self.req("scenarios",{"scenario":"payment"});self.req("reset",{"confirm":"RESET LIVE"})
        self.assertEqual(self.req("overview")["source_counts"]["imported"],1)
        bad="product_id,events,feedback\nP104,visit|purchase,invalid\n"
        self.assertEqual(len(self.req("import",{"csv":bad,"commit":False})["errors"]),1)
        with self.assertRaises(HTTPError): self.req("import",{"csv":bad,"commit":True})
    def test_isolated_guest_workspaces(self):
        app.POOL=WorkspacePool(self.root/"guests",max_workspaces=4)
        a=self.client;b=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.req("workspace",client=a)["mode"],"isolated demo")
        self.assertEqual(self.req("workspace",client=b)["mode"],"isolated demo")
        s=self.req("scenarios",{"scenario":"payment"},client=a)
        self.assertEqual(self.req("overview",client=a)["sessions"],601)
        self.assertEqual(self.req("overview",client=b)["sessions"],600)
        with self.assertRaises(HTTPError): self.req("sessions/"+s["id"],client=b)
        with self.assertRaises(HTTPError): self.req("import",{"csv":"anything"},client=b)
        self.req("reset",{"confirm":"RESET LIVE"},client=b)
        self.assertEqual(self.req("overview",client=a)["sessions"],601)
        with self.assertRaises(HTTPError): self.req("scenarios",{"scenario":"payment"},client=a,headers={"Origin":"https://other.example"})
if __name__=="__main__":unittest.main()
