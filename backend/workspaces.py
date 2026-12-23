"""Bounded, per-browser synthetic workspaces for a shareable demonstration."""
import os,re,secrets,time,threading
from pathlib import Path
from http.cookies import SimpleCookie, CookieError
from .store import Store

class WorkspacePool:
    def __init__(self,root,max_workspaces=100,ttl_hours=24,secure_cookie=False):
        self.root=Path(root); self.root.mkdir(parents=True,exist_ok=True)
        self.limit=max_workspaces; self.ttl=ttl_hours*3600
        self.secure_cookie=secure_cookie; self.lock=threading.Lock(); self.active={}
    def _token(self,cookie_header):
        token=""
        try:
            jar=SimpleCookie(); jar.load(cookie_header or "")
            token=jar["jiq_workspace"].value if "jiq_workspace" in jar else ""
        except CookieError: pass
        return token if re.fullmatch(r"[a-f0-9]{48}",token) else ""
    def has_guest(self,cookie_header):
        token=self._token(cookie_header)
        if not token:return False
        try:return time.time()-(self.root/(token+".db")).stat().st_mtime<=self.ttl
        except OSError:return False
    def clear_cookie(self):
        return "jiq_workspace=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"+("; Secure" if self.secure_cookie else "")
    def acquire_account(self,account_key):
        # Identity comes from the server-side authenticated session, never user input.
        if not re.fullmatch(r"[a-f0-9]{64}",account_key):raise PermissionError("Invalid account workspace")
        key="member-"+account_key
        with self.lock:
            if key not in self.active:
                self.active[key]=Store(self.root/"members"/(key+".db"),limit_live=250)
            return self.active[key]
    def acquire(self,cookie_header,allow_create=True):
        token=self._token(cookie_header)
        with self.lock:
            now=time.time()
            for file in self.root.glob("*.db"):
                if now-file.stat().st_mtime>self.ttl:
                    self.active.pop(file.stem,None)
                    try: file.unlink()
                    except OSError: pass
            existing=bool(re.fullmatch(r"[a-f0-9]{48}",token)) and (self.root/(token+".db")).is_file()
            new_cookie=None
            if not existing:
                if not allow_create:raise PermissionError("Guest session expired; sign in or start a new demo")
                if len(list(self.root.glob("*.db")))>=self.limit:
                    raise RuntimeError("Demo workspace capacity reached. Please return later.")
                token=secrets.token_hex(24)
                new_cookie=f"jiq_workspace={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={self.ttl}"+("; Secure" if self.secure_cookie else "")
            path=self.root/(token+".db")
            if token not in self.active: self.active[token]=Store(path,limit_live=250)
            os.utime(path,None)
            return self.active[token],new_cookie
