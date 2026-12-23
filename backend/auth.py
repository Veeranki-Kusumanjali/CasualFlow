"""Optional loopback account mode. Guest demo remains separate and synthetic."""
import hashlib,hmac,secrets,sqlite3,time,re,threading
from pathlib import Path
from contextlib import contextmanager
from http.cookies import SimpleCookie,CookieError

class Auth:
    ITERATIONS=310000
    TTL=8*3600
    def __init__(self,path,secure_cookie=False):
        self.secure_cookie=secure_cookie; self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        self.lock=threading.Lock(); self.failures={}
        with self.conn() as c:
            c.executescript("""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL COLLATE NOCASE, salt TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','analyst')), created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS login_sessions(token_hash TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS auth_expiry ON login_sessions(expires);""")
    @contextmanager
    def conn(self):
        c=sqlite3.connect(self.path,timeout=10); c.row_factory=sqlite3.Row; c.execute("PRAGMA foreign_keys=ON")
        try:
            with c: yield c
        finally: c.close()
    def has_users(self):
        with self.conn() as c: return bool(c.execute("SELECT 1 FROM users LIMIT 1").fetchone())
    def _password(self,value,salt):
        return hashlib.pbkdf2_hmac("sha256",value.encode("utf-8"),bytes.fromhex(salt),self.ITERATIONS).hex()
    def create(self,username,password,role="analyst",first=False):
        if not isinstance(username,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}",username): raise ValueError("Username must contain 3–32 letters, digits, dots, dashes or underscores")
        if not isinstance(password,str) or not 12<=len(password)<=128: raise ValueError("Password must contain 12–128 characters")
        if role not in ("admin","analyst"): raise ValueError("Unknown role")
        salt=secrets.token_hex(16); digest=self._password(password,salt)
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            if first and c.execute("SELECT 1 FROM users LIMIT 1").fetchone(): raise ValueError("Initial setup is already complete")
            if c.execute("SELECT 1 FROM users WHERE username=?",(username,)).fetchone(): raise ValueError("Username already exists")
            cur=c.execute("INSERT INTO users(username,salt,password_hash,role,created) VALUES(?,?,?,?,?)",(username,salt,digest,"admin" if first else role,time.time()))
            return {"id":cur.lastrowid,"username":username,"role":"admin" if first else role}
    def _token(self,cookie):
        try:
            jar=SimpleCookie();jar.load(cookie or ""); t=jar["jiq_auth"].value if "jiq_auth" in jar else ""
            return hashlib.sha256(t.encode()).hexdigest() if re.fullmatch(r"[a-f0-9]{64}",t) else ""
        except CookieError: return ""
    def current(self,cookie):
        token=self._token(cookie)
        if not token:return None
        with self.conn() as c:
            r=c.execute("SELECT u.id,u.username,u.role FROM login_sessions l JOIN users u ON u.id=l.user_id WHERE l.token_hash=? AND l.expires>?",(token,time.time())).fetchone()
            return dict(r) if r else None
    def login(self,username,password):
        if not isinstance(username,str) or not isinstance(password,str) or len(username)>32 or len(password)>128: raise ValueError("Invalid credentials")
        key=username.casefold()
        with self.lock:
            now=time.time()
            if key not in self.failures and len(self.failures)>2000:self.failures.clear()
            old=[t for t in self.failures.get(key,[]) if now-t<60]
            if len(old)>=6: raise ValueError("Too many attempts; try again in a minute")
            self.failures[key]=old+[now]
        with self.conn() as c:
            row=c.execute("SELECT * FROM users WHERE username=?",(username,)).fetchone()
            salt=row["salt"] if row else "0"*32
            check=self._password(password,salt)
            if not row or not hmac.compare_digest(check,row["password_hash"]): raise ValueError("Invalid username or password")
            c.execute("DELETE FROM login_sessions WHERE expires<=?",(time.time(),))
            raw=secrets.token_hex(32)
            c.execute("INSERT INTO login_sessions VALUES(?,?,?)",(hashlib.sha256(raw.encode()).hexdigest(),row["id"],time.time()+self.TTL))
        with self.lock:self.failures.pop(key,None)
        return {"id":row["id"],"username":row["username"],"role":row["role"]},f"jiq_auth={raw}; Path=/; HttpOnly; SameSite=Strict; Max-Age={self.TTL}"+("; Secure" if self.secure_cookie else "")
    def logout(self,cookie):
        token=self._token(cookie)
        with self.conn() as c:c.execute("DELETE FROM login_sessions WHERE token_hash=?",(token,))
        return "jiq_auth=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"+("; Secure" if self.secure_cookie else "")
    def users(self):
        with self.conn() as c:return [dict(r) for r in c.execute("SELECT id,username,role,created FROM users ORDER BY id")]

class PublicAuth(Auth):
    """Self-service demo identities, never local administrator credentials."""
    ITERATIONS=600000
    def __init__(self,path,secure_cookie=False,max_accounts=100):
        super().__init__(path,secure_cookie)
        # Additive migration: existing username accounts and workspace keys remain valid.
        with self.conn() as c:
            columns={row["name"] for row in c.execute("PRAGMA table_info(users)")}
            for column in ("email", "full_name", "organization"):
                if column not in columns:
                    c.execute(f"ALTER TABLE users ADD COLUMN {column} TEXT")
            c.execute("CREATE UNIQUE INDEX IF NOT EXISTS public_email_unique ON users(email COLLATE NOCASE) WHERE email IS NOT NULL")
        self.max_accounts=max_accounts
        self.registration_lock=threading.Lock()
        self.kdf_slots=threading.BoundedSemaphore(2)
        self.rate_lock=threading.Lock()
        self.attempts={"login":[],"register":[]}

    @contextmanager
    def attempt(self,kind):
        # Shared per-process throttle and bounded expensive password operations.
        now=time.monotonic()
        with self.rate_lock:
            events=[t for t in self.attempts[kind] if now-t<60]
            if len(events)>=(8 if kind=="register" else 30):
                raise ValueError("Too many requests; please try again in a minute")
            self.attempts[kind]=events+[now]
        if not self.kdf_slots.acquire(blocking=False):
            raise ValueError("The sign-in service is busy; please try again shortly")
        try: yield
        finally: self.kdf_slots.release()

    @staticmethod
    def member(user):
        return {**user,"role":"member"} if user else None

    def current(self,cookie):
        token=self._token(cookie)
        if not token:return None
        with self.conn() as c:
            row=c.execute("""SELECT u.id,u.username,u.role,u.email,u.full_name,u.organization
                FROM login_sessions l JOIN users u ON u.id=l.user_id
                WHERE l.token_hash=? AND l.expires>?""",(token,time.time())).fetchone()
            return self.member(dict(row)) if row else None

    def workspace_key(self,user_id):
        # Random account-specific key prevents unintended reuse if auth.db is recreated.
        with self.conn() as c:
            row=c.execute("SELECT salt FROM users WHERE id=?",(user_id,)).fetchone()
        if not row:raise PermissionError("Account session expired")
        return hashlib.sha256(("frictioniq-workspace:"+row["salt"]).encode()).hexdigest()

    @staticmethod
    def clean_email(email):
        if not isinstance(email,str):raise ValueError("Enter a valid email address")
        email=email.strip().lower()
        # The demo supports conventional email addresses, not mailbox ownership verification.
        if len(email)>254 or not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+",email):
            raise ValueError("Enter a valid email address")
        local=email.split("@",1)[0]
        if len(local)>64 or local.startswith(".") or local.endswith(".") or ".." in local:
            raise ValueError("Enter a valid email address")
        return email

    @staticmethod
    def clean_profile(value,label,min_length,max_length):
        if not isinstance(value,str):raise ValueError(f"Enter {label.lower()}")
        value=value.strip()
        if not min_length<=len(value)<=max_length or any(ord(char)<32 or ord(char)==127 for char in value):
            raise ValueError(f"{label} must contain {min_length}–{max_length} characters")
        return value

    def _issue_session(self,c,row):
        c.execute("DELETE FROM login_sessions WHERE expires<=?",(time.time(),))
        raw=secrets.token_hex(32)
        c.execute("INSERT INTO login_sessions VALUES(?,?,?)",(hashlib.sha256(raw.encode()).hexdigest(),row["id"],time.time()+self.TTL))
        user=self.member({key:row[key] for key in ("id","username","role","email","full_name","organization")})
        return user,f"jiq_auth={raw}; Path=/; HttpOnly; SameSite=Strict; Max-Age={self.TTL}"+("; Secure" if self.secure_cookie else "")

    def login(self,identifier,password):
        if not isinstance(identifier,str) or not isinstance(password,str) or not 1<=len(identifier.strip())<=254 or not 1<=len(password)<=128:
            raise ValueError("Invalid email or password")
        key=identifier.strip().casefold()
        with self.attempt("login"):
            with self.lock:
                now=time.monotonic()
                if key not in self.failures and len(self.failures)>2000:self.failures.clear()
                old=[t for t in self.failures.get(key,[]) if now-t<60]
                if len(old)>=6:raise ValueError("Too many attempts; try again in a minute")
                self.failures[key]=old+[now]
            with self.conn() as c:
                row=c.execute("SELECT * FROM users WHERE username=? OR email=? COLLATE NOCASE",(key,key)).fetchone()
                check=self._password(password,row["salt"] if row else "0"*32)
                if not row or not hmac.compare_digest(check,row["password_hash"]):
                    raise ValueError("Invalid email or password")
                result=self._issue_session(c,row)
            with self.lock:self.failures.pop(key,None)
            return result

    def register(self,email,name,password,organization=""):
        email=self.clean_email(email)
        name=self.clean_profile(name,"Full name",2,80)
        organization=self.clean_profile(organization,"Organization",0,100)
        if not isinstance(password,str) or not 15<=len(password)<=128:
            raise ValueError("Use a password of 15–128 characters")
        with self.attempt("register"), self.registration_lock:
            salt=secrets.token_hex(16)
            digest=self._password(password,salt)
            with self.conn() as c:
                c.execute("BEGIN IMMEDIATE")
                if c.execute("SELECT COUNT(*) FROM users").fetchone()[0]>=self.max_accounts:
                    raise ValueError("Demo account capacity reached; try guest access")
                if c.execute("SELECT 1 FROM users WHERE email=? COLLATE NOCASE OR username=?",(email,email)).fetchone():
                    raise ValueError("An account with this email already exists. Please sign in.")
                cur=c.execute("INSERT INTO users(username,email,full_name,organization,salt,password_hash,role,created) VALUES(?,?,?,?,?,?,?,?)",(email,email,name,organization,salt,digest,"analyst",time.time()))
                row=c.execute("SELECT * FROM users WHERE id=?",(cur.lastrowid,)).fetchone()
                return self._issue_session(c,row)
