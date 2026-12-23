"""Hosted account/guest authentication and isolation regression tests."""
import http.cookiejar,json,tempfile,threading,unittest
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer
from urllib.request import build_opener,HTTPCookieProcessor,Request
from urllib.error import HTTPError
import app
from backend.auth import Auth,PublicAuth
from backend.workspaces import WorkspacePool

PASSWORD="demo-only-long-password"
class PublicAuthTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.old=(app.AUTH,app.POOL,app.STORE)
        app.POOL=WorkspacePool(self.root/"workspaces")
        app.AUTH=PublicAuth(self.root/"workspaces"/"members"/"auth.db")
        app.STORE=None
        self.server=ThreadingHTTPServer(("127.0.0.1",0),partial(app.Handler,directory=str(app.ROOT/"static")))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.base=f"http://127.0.0.1:{self.server.server_port}"
        self.client=self.make_client()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join()
        app.AUTH,app.POOL,app.STORE=self.old;self.tmp.cleanup()
    def make_client(self):
        jar=http.cookiejar.CookieJar()
        client=build_opener(HTTPCookieProcessor(jar))
        return client
    def request(self,path,body=None,client=None,headers=None):
        r=Request(self.base+"/api/"+path,data=json.dumps(body).encode() if body is not None else None,headers={"Content-Type":"application/json",**(headers or {})})
        with (client or self.client).open(r,timeout=12) as resp:
            return json.loads(resp.read()),resp.headers
    def req(self,*args,**kwargs):return self.request(*args,**kwargs)[0]
    def error(self,code,*args,**kwargs):
        with self.assertRaises(HTTPError) as cm:self.req(*args,**kwargs)
        self.assertEqual(cm.exception.code,code)
    def register(self,username,client=None):
        return self.request("auth/register",{"email":username+"@example.test","name":username.title()+" Test","organization":"Example University","password":PASSWORD,"role":"admin"},client=client)
    def test_gate_and_guest(self):
        self.assertEqual(self.req("health")["mode"],"public accounts")
        self.assertEqual(self.req("auth/status"),{"enabled":True,"user":None,"setup":False,"public":True,"guest":False})
        self.error(401,"bootstrap")
        self.error(401,"scenarios",{"scenario":"payment"})
        self.error(403,"auth/setup",{"username":"owner","password":PASSWORD})
        self.req("auth/guest",{})
        self.assertTrue(self.req("auth/status")["guest"])
        self.assertEqual(self.req("workspace")["role"],"guest")
        self.assertEqual(self.req("overview")["sessions"],600)
        self.req("scenarios",{"scenario":"payment"})
        other=self.make_client()
        self.req("auth/guest",{},client=other)
        self.assertEqual(self.req("overview",client=other)["sessions"],600)
        self.req("auth/logout",{})
        self.error(401,"overview")
    def test_registration_login_logout_and_isolation(self):
        self.req("auth/guest",{})
        self.req("scenarios",{"scenario":"payment"})
        response,headers=self.register("alice")
        self.assertEqual(response["user"]["role"],"member")
        self.assertEqual(response["user"]["full_name"],"Alice Test")
        self.assertEqual(response["user"]["email"],"alice@example.test")
        self.assertEqual(self.req("auth/status")["user"]["organization"],"Example University")
        cookies=headers.get_all("Set-Cookie")
        self.assertTrue(any("HttpOnly" in c and "SameSite=Strict" in c and c.startswith("jiq_auth=") for c in cookies))
        self.assertTrue(any(c.startswith("jiq_workspace=;") for c in cookies))
        self.assertEqual(self.req("overview")["sessions"],600) # guest data not transferred
        self.error(403,"auth/users")
        self.error(403,"auth/users",{"username":"owner","password":PASSWORD,"role":"admin"})
        self.error(403,"import",{"csv":"demo"})
        self.error(403,"connectors/test",{"channel":"smtp","confirm":"SEND TEST"})
        self.error(403,"auth/guest",{})
        row=self.req("scenarios",{"scenario":"payment"})
        other=self.make_client();self.register("bob",other)
        self.assertEqual(self.req("overview",client=other)["sessions"],600)
        self.error(404,"sessions/"+row["id"],client=other)
        self.req("auth/logout",{})
        self.error(401,"overview")
        self.error(400,"auth/login",{"email":"alice@example.test","password":"incorrect"})
        self.assertEqual(self.req("auth/login",{"identifier":"ALICE@example.test","password":PASSWORD})["user"]["email"],"alice@example.test")
        self.assertEqual(self.req("overview")["sessions"],601)
        # Simulate restarting the process while keeping the filesystem.
        app.AUTH=PublicAuth(app.AUTH.path)
        app.POOL=WorkspacePool(app.POOL.root)
        self.assertEqual(self.req("overview")["sessions"],601)
        answer=self.req("assistant",{"question":"Which journeys are high risk?"})
        self.assertIn("journeys have scores",answer["answer"])
    def test_validation_csrf_and_throttling(self):
        self.error(400,"auth/register",{"email":"alice@example.test","name":"Alice Test","password":"short"})
        self.error(400,"auth/register",{"email":"not-an-email","name":"Alice Test","password":PASSWORD})
        self.error(403,"auth/register",{"email":"alice@example.test","name":"Alice Test","password":PASSWORD},headers={"Origin":"https://example.org"})
        self.register("alice")
        self.error(400,"auth/register",{"email":"ALICE@EXAMPLE.TEST","name":"Alice Test","password":PASSWORD})
        self.error(403,"scenarios",{"scenario":"payment"},headers={"Sec-Fetch-Site":"cross-site"})
        for _ in range(6):self.error(400,"auth/login",{"username":"nobody","password":"wrong"})
        with self.assertRaises(HTTPError) as cm:self.req("auth/login",{"username":"nobody","password":"wrong"})
        self.assertIn("Too many attempts",json.loads(cm.exception.read())["error"])
        with app.AUTH.conn() as c:
            data=c.execute("SELECT salt,password_hash FROM users WHERE email='alice@example.test'").fetchone()
            self.assertNotEqual(data["password_hash"],PASSWORD)
            self.assertEqual(len(data["salt"]),32)
    def test_profile_validation_and_legacy_login(self):
        self.error(400,"auth/register",{"email":"valid@example.test","name":" ","password":PASSWORD})
        self.error(400,"auth/register",{"email":"valid@example.test","name":"Valid Name","password":PASSWORD,"organization":"x"*101})
        self.error(400,"auth/register",{"email":"valid@example.test","name":"Valid Name","password":PASSWORD,"organization":None})
        # Recreate the previous public schema and PBKDF2 configuration before migration.
        legacy=Auth(self.root/"legacy-public.db")
        legacy.ITERATIONS=PublicAuth.ITERATIONS
        legacy.create("legacy_user",PASSWORD)
        with legacy.conn() as c:
            self.assertNotIn("email",{row["name"] for row in c.execute("PRAGMA table_info(users)")})
            salt=c.execute("SELECT salt FROM users WHERE id=1").fetchone()["salt"]
        import hashlib
        old_key=hashlib.sha256(("frictioniq-workspace:"+salt).encode()).hexdigest()
        app.AUTH=PublicAuth(legacy.path)
        user=self.req("auth/login",{"identifier":"legacy_user","password":PASSWORD})["user"]
        self.assertEqual(user["username"],"legacy_user")
        self.assertIsNone(user["email"])
        self.assertEqual(app.AUTH.workspace_key(user["id"]),old_key)

    def test_secure_cookie_configuration(self):
        auth=PublicAuth(self.root/"secure.db",secure_cookie=True)
        _,cookie=auth.register("secureuser@example.test","Secure User",PASSWORD)
        self.assertIn("; Secure",cookie)
        self.assertIn("; Secure",auth.logout(cookie))

if __name__=="__main__":unittest.main()
