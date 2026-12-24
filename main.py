from fastapi import FastAPI, Header, HTTPException, Request, Response, Depends
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from psycopg.rows import dict_row
import psycopg, sqlite3, json, os, re, urllib.request, urllib.error, urllib.parse, time, hashlib, hmac, secrets, base64, uuid, logging, threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal
from pathlib import Path

logger = logging.getLogger("aether")

BASE_DIR = Path(__file__).resolve().parent
DB = BASE_DIR / "aether.db"
STATIC_DIR = BASE_DIR / "static"
load_dotenv(BASE_DIR / ".env", override=True)
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("AETHER_MODEL", "gemini-3.5-flash-lite").strip()
FALLBACK_MODELS = list(dict.fromkeys([GEMINI_MODEL, "gemini-3.5-flash-lite", "gemini-3.8-flash"]))
@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Schema setup and the one-time migration run at startup instead of import
    # time, so the module stays importable (and testable) without a live DB.
    init_db()
    migrate_old_database()
    _prune_expired_sessions()
    logger.info("Web search backend: %s", "tavily (TAVILY_API_KEY loaded)" if TAVILY_API_KEY else "google grounding (no TAVILY_API_KEY set)")
    if TAVILY_API_KEY:
        # Non-blocking probe: Render logs then prove the key actually works
        # (not just that the variable exists) — "Tavily key validated: OK"
        # or the exact rejection reason.
        threading.Thread(target=_tavily_key_check, daemon=True).start()
    yield

app = FastAPI(title="AETHER 0.8.2", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
# Memory extraction must never delay the user's chat response.
_MEMORY_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="aether-memory")

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

@app.middleware("http")
async def csrf_origin_check(request: Request, call_next):
    # CSRF defense: reject unsafe browser requests whose Origin header does not
    # match this host. Requests without an Origin header (non-browser clients)
    # are unaffected, and the SameSite=strict auth cookie already blocks the
    # classic cross-site form attack.
    if request.method in _UNSAFE_METHODS:
        origin = request.headers.get("origin", "")
        if origin:
            origin_host = urllib.parse.urlparse(origin).netloc
            host = request.headers.get("host", "")
            if not origin_host or origin_host not in {host, request.url.hostname}:
                return JSONResponse({"detail": "Cross-origin request rejected"}, status_code=403)
    return await call_next(request)

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=()"
    return response

def conn():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is missing from .env")
    return psycopg.connect(DATABASE_URL, connect_timeout=15, row_factory=dict_row)

def init_db():
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS messages (
            id BIGSERIAL PRIMARY KEY, role TEXT, content TEXT, created TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS memories (
            id BIGSERIAL PRIMARY KEY, text TEXT UNIQUE, created TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
            migration_key TEXT PRIMARY KEY, created TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS chats (
            id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, title TEXT NOT NULL DEFAULT 'New chat',
            created TEXT NOT NULL, updated TEXT NOT NULL)""")
        c.execute("ALTER TABLE chats ADD COLUMN IF NOT EXISTS is_pinned BOOLEAN NOT NULL DEFAULT FALSE")
        c.execute("""CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, expires REAL NOT NULL, created TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS personality_settings (
            profile_id TEXT PRIMARY KEY, tone TEXT NOT NULL, warmth TEXT NOT NULL,
            humor TEXT NOT NULL, response_length TEXT NOT NULL, updated TEXT NOT NULL)""")
        c.execute("ALTER TABLE messages ADD COLUMN IF NOT EXISTS profile_id TEXT NOT NULL DEFAULT 'default'")
        c.execute("ALTER TABLE messages ADD COLUMN IF NOT EXISTS chat_id TEXT")
        c.execute("ALTER TABLE messages ADD COLUMN IF NOT EXISTS search_meta TEXT")
        # Preserve existing profile conversations as a single legacy chat.
        profiles=c.execute("SELECT DISTINCT profile_id FROM messages WHERE chat_id IS NULL").fetchall()
        for row in profiles:
            pid=row["profile_id"]
            legacy_id="legacy-"+pid
            first=c.execute("SELECT content FROM messages WHERE profile_id=%s AND chat_id IS NULL AND role='user' ORDER BY id LIMIT 1",(pid,)).fetchone()
            title=(first["content"][:48] if first else "Previous conversation")
            stamp=datetime.now().isoformat(timespec="seconds")
            c.execute("INSERT INTO chats (id,profile_id,title,created,updated) VALUES (%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING",(legacy_id,pid,title,stamp,stamp))
            c.execute("UPDATE messages SET chat_id=%s WHERE profile_id=%s AND chat_id IS NULL",(legacy_id,pid))
        c.execute("CREATE INDEX IF NOT EXISTS messages_chat_id_idx ON messages(chat_id,id)")
        c.execute("CREATE INDEX IF NOT EXISTS chats_profile_updated_idx ON chats(profile_id,updated DESC)")
        c.execute("ALTER TABLE memories ADD COLUMN IF NOT EXISTS profile_id TEXT NOT NULL DEFAULT 'default'")
        # Legacy global uniqueness is replaced with uniqueness within a profile.
        c.execute("ALTER TABLE memories DROP CONSTRAINT IF EXISTS memories_text_key")
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS memories_profile_text_idx ON memories(profile_id, text)")
        c.execute("CREATE INDEX IF NOT EXISTS messages_profile_id_idx ON messages(profile_id, id)")
        c.execute("CREATE INDEX IF NOT EXISTS memories_profile_id_idx ON memories(profile_id, id DESC)")

def migrate_old_database():
    if not DB.exists():
        logger.info("No old SQLite database found. Skipping migration.")
        return
    migration_key = "sqlite_to_postgres_v1"
    with sqlite3.connect(str(DB)) as old:
        old.row_factory = sqlite3.Row
        old_messages = [dict(row) for row in old.execute("SELECT role, content, created FROM messages ORDER BY id").fetchall()]
        old_memories = [dict(row) for row in old.execute("SELECT text, created FROM memories ORDER BY id").fetchall()]
    with conn() as c:
        if c.execute("SELECT migration_key FROM schema_migrations WHERE migration_key=%s", (migration_key,)).fetchone():
            logger.info("Old database migration already completed.")
            return
        for item in old_messages:
            c.execute("INSERT INTO messages (role, content, created) VALUES (%s,%s,%s)", (item["role"], item["content"], item["created"]))
        for item in old_memories:
            c.execute("INSERT INTO memories (text, created) VALUES (%s,%s) ON CONFLICT (text) DO NOTHING", (item["text"], item["created"]))
        c.execute("INSERT INTO schema_migrations (migration_key, created) VALUES (%s,%s)", (migration_key, datetime.now().isoformat(timespec="seconds")))
    logger.info("Migration complete: %s messages, %s memories processed.", len(old_messages), len(old_memories))

def _prune_expired_sessions():
    if not DATABASE_URL:
        return
    try:
        with conn() as c:
            c.execute("DELETE FROM sessions WHERE expires < %s", (time.time(),))
    except Exception as exc:
        logger.warning("Could not prune expired sessions: %s", str(exc)[:160])

class Msg(BaseModel):
    content: str = Field(max_length=8000)
    chat_id: str | None = Field(default=None, max_length=80)
    # None = auto-detect search intent, True/False = force the toggle state.
    web_search: bool | None = None

class RegenerateMsg(BaseModel):
    chat_id: str = Field(max_length=80)
    # Mirrors the composer toggle so regenerate honors auto/on/off like send does.
    web_search: bool | None = None

class PersonalitySettings(BaseModel):
    tone: Literal["balanced", "casual", "focused"] = "balanced"
    warmth: Literal["warm", "neutral", "friendly"] = "warm"
    humor: Literal["light", "off"] = "light"
    response_length: Literal["balanced", "short", "detailed"] = "balanced"

class ChatUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    is_pinned: bool | None = None


def _normalize_chat_title(value: str) -> str:
    title = " ".join(value.split())
    if not title:
        raise ValueError("Chat title cannot be empty")
    return title[:80].rstrip()

AUTH_COOKIE = "aether_session"
SESSION_SECONDS = 60 * 60 * 24 * 30

def _password_hash(password: str, salt: bytes | None = None):
    salt = salt or secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310000)
    return base64.b64encode(salt + derived).decode()

def _verify_password(password: str, stored: str):
    try:
        raw = base64.b64decode(stored)
        salt, expected = raw[:16], raw[16:]
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False

def _session_hash(token: str):
    return hashlib.sha256(token.encode()).hexdigest()

def current_user(request: Request):
    token = request.cookies.get(AUTH_COOKIE, "")
    if not token: raise HTTPException(status_code=401, detail="Please log in")
    with conn() as c:
        row = c.execute("SELECT users.id,users.username FROM sessions JOIN users ON users.id=sessions.user_id WHERE sessions.token_hash=%s AND sessions.expires>%s", (_session_hash(token), time.time())).fetchone()
    if not row: raise HTTPException(status_code=401, detail="Session expired")
    return dict(row)


def _set_session(response: Response, user_id: str):
    token = secrets.token_urlsafe(40)
    expires = time.time() + SESSION_SECONDS
    with conn() as c:
        c.execute("INSERT INTO sessions (token_hash,user_id,expires,created) VALUES (%s,%s,%s,%s)", (_session_hash(token), user_id, expires, datetime.now().isoformat(timespec="seconds")))
    response.set_cookie(AUTH_COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="strict", secure=os.getenv("AETHER_COOKIE_SECURE", "0") == "1", path="/")

def _clear_session(request: Request, response: Response):
    token=request.cookies.get(AUTH_COOKIE, "")
    if token:
        with conn() as c: c.execute("DELETE FROM sessions WHERE token_hash=%s", (_session_hash(token),))
    response.delete_cookie(AUTH_COOKIE, path="/", httponly=True, samesite="strict", secure=os.getenv("AETHER_COOKIE_SECURE", "0") == "1")

class AuthInput(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=128)


_RATE_HITS = {}
_RATE_LIMIT_MESSAGE = "Too many requests. Please wait a moment and try again."

def _rate_limit(key, limit, window, message=None):
    """Sliding-window limiter shared by auth and AI endpoints.

    Stored keys are pruned lazily so the table cannot grow without bound even
    when callers hit the limiter with many distinct keys.
    """
    now = time.time()
    if len(_RATE_HITS) > 5000:
        for stale in [k for k, hits in _RATE_HITS.items() if not hits or now - max(hits) >= 600]:
            _RATE_HITS.pop(stale, None)
        while len(_RATE_HITS) > 5000:
            _RATE_HITS.pop(next(iter(_RATE_HITS)))
    hits = [t for t in _RATE_HITS.get(key, []) if now - t < window]
    if len(hits) >= limit:
        raise HTTPException(status_code=429, detail=message or _RATE_LIMIT_MESSAGE)
    hits.append(now)
    _RATE_HITS[key] = hits

def _client_key(request):
    return request.client.host if request is not None and request.client else "unknown"

def _check_auth_attempt(request, action, username):
    ip = _client_key(request)
    # Per-IP cap stops distributed brute force; the per-account cap is scoped to
    # the IP so one attacker cannot lock a victim out of their own username.
    _rate_limit(f"auth-ip:{action}:{ip}", 30, 600, "Too many attempts from this device. Please wait 10 minutes.")
    _rate_limit(f"auth-user:{action}:{username}:{ip}", 8, 600, "Too many attempts. Please wait 10 minutes.")


@app.post("/api/auth/register")
def register(data: AuthInput, response: Response, request: Request):
    username=data.username.strip().lower()
    _check_auth_attempt(request, "register", username)
    if not re.fullmatch(r"[a-z0-9_]{3,24}", username): raise HTTPException(status_code=400, detail="Username must be 3–24 characters: letters, numbers or underscore")
    if len(data.password)<10 or len(data.password)>128: raise HTTPException(status_code=400, detail="Password must be at least 10 characters")
    uid=str(uuid.uuid4())
    try:
        with conn() as c: c.execute("INSERT INTO users (id,username,password_hash,created) VALUES (%s,%s,%s,%s)", (uid,username,_password_hash(data.password),datetime.now().isoformat(timespec="seconds")))
    except Exception as exc:
        if "unique" in str(exc).lower(): raise HTTPException(status_code=409, detail="Username already exists")
        raise
    _set_session(response,uid)
    return {"id":uid,"username":username}


@app.post("/api/auth/login")
def login(data: AuthInput, response: Response, request: Request):
    username=data.username.strip().lower()
    _check_auth_attempt(request, "login", username)
    with conn() as c: row=c.execute("SELECT id,username,password_hash FROM users WHERE username=%s", (username,)).fetchone()
    if not row or not _verify_password(data.password,row["password_hash"]): raise HTTPException(status_code=401, detail="Incorrect username or password")
    _RATE_HITS.pop(f"auth-user:login:{username}:{_client_key(request)}", None)
    _prune_expired_sessions()
    _set_session(response,row["id"])
    return {"id":row["id"],"username":row["username"]}


@app.get("/api/auth/me")
def me(user=Depends(current_user)): return {"id":user["id"],"username":user["username"]}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, user=Depends(current_user)):
    _clear_session(request,response)
    return {"ok":True}

def get_profile(user):
    return "user-"+user["id"]


def current_profile(request: Request, response: Response):
    token=request.cookies.get(AUTH_COOKIE, "")
    if token:
        with conn() as c:
            row=c.execute("SELECT users.id FROM sessions JOIN users ON users.id=sessions.user_id WHERE sessions.token_hash=%s AND sessions.expires>%s", (_session_hash(token), time.time())).fetchone()
        if row: return "user-"+row["id"]
    guest=request.cookies.get("aether_guest", "")
    if not re.fullmatch(r"[a-f0-9-]{36}", guest):
        guest=str(uuid.uuid4())
        response.set_cookie("aether_guest",guest,max_age=31536000,httponly=True,samesite="lax",secure=os.getenv("AETHER_COOKIE_SECURE","0")=="1",path="/")
    return "guest-"+guest

@app.get("/")
def home():
    return FileResponse(str(STATIC_DIR / "index.html"))

@app.get("/healthz")
def healthz():
    """Liveness probe: the process is up and serving."""
    return {"status": "ok"}

@app.get("/readyz")
def readyz():
    """Readiness probe: the database is reachable. Also reports which search
    backend is active so a browser GET on /readyz can verify Tavily is loaded."""
    try:
        with conn() as c:
            c.execute("SELECT 1")
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable")
    return {"status": "ok", "web_search_engine": "tavily" if TAVILY_API_KEY else "google-grounding"}


@app.post("/api/voice/transcribe")
async def transcribe_voice(request: Request, pid=Depends(current_profile)):
    _rate_limit(f"voice:{pid}:{_client_key(request)}", 20, 60)
    # Audio is processed in memory only; never write recordings to disk or chat history.
    mime_type=request.headers.get("content-type","").split(";",1)[0].strip().lower()
    allowed_types={"audio/webm","audio/ogg","audio/mp4","audio/wav","audio/mpeg","audio/aac","audio/flac"}
    if mime_type not in allowed_types:
        raise HTTPException(status_code=415,detail="Unsupported audio format. Please try recording again.")
    try:
        declared_size=int(request.headers.get("content-length","0") or "0")
    except ValueError:
        declared_size=0
    max_audio_bytes=8*1024*1024
    if declared_size>max_audio_bytes:
        raise HTTPException(status_code=413,detail="Recording is too large. Please keep it shorter.")
    # Read in chunks with a hard cap so a chunked upload (no Content-Length)
    # cannot buffer an unbounded body in memory.
    buf=bytearray()
    async for chunk in request.stream():
        buf.extend(chunk)
        if len(buf)>max_audio_bytes:
            raise HTTPException(status_code=413,detail="Recording is too large. Please keep it shorter.")
    audio=bytes(buf)
    if not audio:
        raise HTTPException(status_code=400,detail="No audio was received.")
    prompt=("Transcribe the spoken audio accurately. Return only the words that were spoken, "
            "in the original language and script. Do not answer the speaker, translate, summarize, "
            "or add commentary. If no intelligible speech is present, return an empty string.")
    encoded=base64.b64encode(audio).decode("ascii")
    contents=[{"role":"user","parts":[{"text":prompt},{"inlineData":{"mimeType":mime_type,"data":encoded}}]}]
    try:
        transcript=gemini(contents,temperature=0.1,max_output_tokens=512).strip()
    except Exception as exc:
        logger.error("Voice transcription failed: %s", str(exc)[:200])
        raise HTTPException(status_code=502,detail="AETHER couldn't transcribe that recording. Please try again.")
    return {"text":transcript[:4000]}


@app.get("/api/chats")
def list_chats(pid=Depends(current_profile)):
    with conn() as c:
        rows=c.execute("SELECT chats.id,chats.title,chats.created,chats.updated,chats.is_pinned,(SELECT COUNT(*) FROM messages WHERE messages.chat_id=chats.id AND messages.profile_id=chats.profile_id) AS message_count FROM chats WHERE chats.profile_id=%s ORDER BY chats.is_pinned DESC,chats.updated DESC",(pid,)).fetchall()
    return [dict(row) for row in rows]

@app.post("/api/chats")
def create_chat(pid=Depends(current_profile)):
    chat_id="chat-"+str(uuid.uuid4())
    now=datetime.now().isoformat(timespec="seconds")
    with conn() as c:
        c.execute("INSERT INTO chats (id,profile_id,title,created,updated) VALUES (%s,%s,%s,%s,%s)",(chat_id,pid,"New chat",now,now))
    return {"id":chat_id,"title":"New chat","created":now,"updated":now,"is_pinned":False}

@app.patch("/api/chats/{chat_id}")
def update_chat(chat_id: str, data: ChatUpdate, pid=Depends(current_profile)):
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="No chat changes supplied")
    assignments = []
    values = []
    if "title" in changes and changes["title"] is not None:
        try:
            title = _normalize_chat_title(changes["title"])
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        assignments.append("title=%s")
        values.append(title)
    if "is_pinned" in changes and changes["is_pinned"] is not None:
        assignments.append("is_pinned=%s")
        values.append(changes["is_pinned"])
    if not assignments:
        raise HTTPException(status_code=400, detail="No valid chat changes supplied")
    assignments.append("updated=%s")
    values.extend([datetime.now().isoformat(timespec="seconds"), chat_id, pid])
    with conn() as c:
        owned = c.execute("SELECT id FROM chats WHERE id=%s AND profile_id=%s", (chat_id, pid)).fetchone()
        if not owned:
            raise HTTPException(status_code=404, detail="Chat not found")
        row = c.execute(
            f"UPDATE chats SET {', '.join(assignments)} WHERE id=%s AND profile_id=%s RETURNING id,title,is_pinned",
            tuple(values)
        ).fetchone()
    return dict(row)


@app.delete("/api/chats/{chat_id}")
def delete_chat(chat_id: str, pid=Depends(current_profile)):
    with conn() as c:
        owned = c.execute("SELECT id FROM chats WHERE id=%s AND profile_id=%s", (chat_id, pid)).fetchone()
        if not owned:
            raise HTTPException(status_code=404, detail="Chat not found")
        c.execute("DELETE FROM messages WHERE chat_id=%s AND profile_id=%s", (chat_id, pid))
        c.execute("DELETE FROM chats WHERE id=%s AND profile_id=%s", (chat_id, pid))
    return {"ok": True}


@app.get("/api/history")
def history(chat_id: str = "", pid=Depends(current_profile)):
    if not chat_id: return []
    with conn() as c:
        owned=c.execute("SELECT id FROM chats WHERE id=%s AND profile_id=%s",(chat_id,pid)).fetchone()
        if not owned: return []
        rows=c.execute("SELECT role,content,created,search_meta FROM messages WHERE profile_id=%s AND chat_id=%s ORDER BY id DESC LIMIT 1000",(pid,chat_id)).fetchall()
    rows.reverse()
    history=[]
    for row in rows:
        item={"role":row["role"],"content":row["content"],"created":row["created"]}
        if row.get("search_meta"):
            try: item["search"]=json.loads(row["search_meta"])
            except Exception: pass
        history.append(item)
    return history

@app.get("/api/memories")
def memories(pid=Depends(current_profile)):
    with conn() as c:
        rows = c.execute("SELECT text, created FROM memories WHERE profile_id=%s ORDER BY id DESC LIMIT 500", (pid,)).fetchall()
    return [dict(row) for row in rows]

PERSONALITY_OPTIONS = {
    "tone": {"balanced", "casual", "focused"},
    "warmth": {"warm", "neutral", "friendly"},
    "humor": {"light", "off"},
    "response_length": {"balanced", "short", "detailed"},
}

def _default_personality_settings():
    defaults = {
        "tone": os.getenv("AETHER_TONE", "balanced").strip().lower(),
        "warmth": os.getenv("AETHER_WARMTH", "warm").strip().lower(),
        "humor": os.getenv("AETHER_HUMOR", "light").strip().lower(),
        "response_length": os.getenv("AETHER_RESPONSE_LENGTH", "balanced").strip().lower(),
    }
    fallbacks = {"tone": "balanced", "warmth": "warm", "humor": "light", "response_length": "balanced"}
    return {key: value if value in PERSONALITY_OPTIONS[key] else fallbacks[key] for key, value in defaults.items()}

def get_personality_settings(profile_id):
    with conn() as c:
        row = c.execute("SELECT tone,warmth,humor,response_length FROM personality_settings WHERE profile_id=%s",(profile_id,)).fetchone()
    return _default_personality_settings() if not row else dict(row)

@app.get("/api/personality")
def read_personality_settings(pid=Depends(current_profile)):
    return get_personality_settings(pid)

@app.put("/api/personality")
def update_personality_settings(settings: PersonalitySettings, pid=Depends(current_profile)):
    values = settings.model_dump()
    with conn() as c:
        c.execute(
            """INSERT INTO personality_settings (profile_id,tone,warmth,humor,response_length,updated)
               VALUES (%s,%s,%s,%s,%s,%s)
               ON CONFLICT (profile_id) DO UPDATE SET tone=EXCLUDED.tone,
               warmth=EXCLUDED.warmth, humor=EXCLUDED.humor,
               response_length=EXCLUDED.response_length, updated=EXCLUDED.updated""",
            (pid, values["tone"], values["warmth"], values["humor"], values["response_length"],
             datetime.now().isoformat(timespec="seconds"))
        )
    return values

@app.delete("/api/history")
def clear_history(pid=Depends(current_profile)):
    with conn() as c:
        c.execute("DELETE FROM messages WHERE profile_id=%s", (pid,))
        # Chats must go too: empty chat rows would linger as invisible orphans.
        c.execute("DELETE FROM chats WHERE profile_id=%s", (pid,))
    return {"ok": True}

def _category_for_text(text):
    low=text.lower()
    if re.search(r"favorite\s+sport|favourite\s+sport|fav\s+sport|\bsport\b",low): return "favorite_sport"
    if re.search(r"favorite\s+game|favourite\s+game|fav\s+game|\bgame\b",low): return "favorite_game"
    if re.search(r"favorite\s+team|favourite\s+team|fav\s+team|\bteam\b",low): return "favorite_team"
    if re.search(r"favorite\s+(?:footballer|player|person|celebrity)|favourite\s+(?:footballer|player|person|celebrity)|fav\s+(?:footballer|player)",low): return "favorite_person"
    return None

def _extract_explicit_facts(text):
    facts=[]
    # Explicit favorite/favourite sport phrasing is saved deterministically (no model call).
    patterns=[r"(?:my|the)\s+(?:favorite|favourite|fav)\s+sport\s+(?:is|:|=)\s*([\w -]{2,40})",
             r"(?:i|we)\s+(?:really\s+)?(?:love|like)\s+([\w -]{2,30})\s+(?:the\s+)?(?:most|best)"]
    for pat in patterns:
        m=re.search(pat,text.strip(),re.I)
        if m:
            value=m.group(1).strip(" .,!?:;\"'").lower()
            value=re.sub(r"\s+"," ",value)
            if value and len(value)<=40:
                facts.append(("favorite_sport", "favorite sport: "+value)); break
    # Simple explicit statements like “I love football” or “I like football”.
    if not facts:
        m=re.search(r"\b(?:i\s+(?:really\s+)?(?:love|like|enjoy|prefer)|my\s+fav(?:orite|ourite)?\s+sport\s+is)\s+([\w-]{2,25})\b",text.strip(),re.I)
        if m:
            value=m.group(1).lower()
            if value in {"football","soccer","cricket","basketball","tennis","badminton","hockey","volleyball","rugby","baseball","boxing","golf"}:
                facts.append(("favorite_sport", "favorite sport: "+value))
    # Save explicitly stated games/interests independent of model extraction.
    m=re.search(r"\b(?:i\s+(?:really\s+)?(?:love|like|enjoy|play)|my\s+(?:favorite|favourite|fav)\s+game\s+is)\s+([A-Za-z][A-Za-z0-9 .\-]{1,40})",text.strip(),re.I)
    if m:
        value=m.group(1).strip(" .,!?:;").lower()
        value=re.sub(r"\s+"," ",value)
        if value and value not in {"bro","gaming","games","football","soccer","cricket"}:
            facts.append(("favorite_game", "favorite game: "+value))
    # Save explicitly stated favorite player/person, independent of model extraction.
    m=re.search(r"(?:my|the)\s+(?:favorite|favourite|fav)\s+(?:footballer|player|person|celebrity)\s+(?:is|:|=)\s+([A-Za-z][A-Za-z0-9 .\-]{1,50})",text.strip(),re.I)
    if m:
        value=m.group(1).strip(" .,!?:;")
        facts.append(("favorite_person", "favorite footballer/player: "+value))
    if not any(cat=="favorite_person" for cat,_ in facts):
        m=re.search(r"\b(?:i\s+(?:really\s+)?(?:love|like|admire)|my\s+(?:favorite|favourite|fav)\s+(?:footballer|player)\s+is)\s+([A-Za-z][A-Za-z0-9 .\-]{1,40})",text.strip(),re.I)
        if m:
            value=m.group(1).strip(" .,!?:;")
            if value.lower() not in {"football","soccer","cricket","basketball","tennis","gaming"}:
                facts.append(("favorite_person", "favorite footballer/player: "+value))
    return facts

def save_explicit_memories(text, profile_id):
    facts=_extract_explicit_facts(text)
    if not facts: return 0
    with conn() as c:
        for category, memory in facts:
            # Replace an outdated fact in this category for this profile only.
            prefix=memory.split(":",1)[0]+":"
            c.execute("DELETE FROM memories WHERE profile_id=%s AND text ILIKE %s",(profile_id,prefix+"%"))
            c.execute("INSERT INTO memories (text,created,profile_id) VALUES (%s,%s,%s) ON CONFLICT (profile_id,text) DO NOTHING",(memory,datetime.now().isoformat(timespec="seconds"),profile_id))
    return len(facts)

def recall(query, profile_id, limit=8):
    q=query.lower()
    categories=[]
    if re.search(r"sport|football|soccer|cricket|basketball|tennis|what sport|which sport",q): categories.append("favorite_sport")
    if re.search(r"game|gaming",q): categories.append("favorite_game")
    if re.search(r"team",q): categories.append("favorite_team")
    if re.search(r"footballer|player|person|celebrity|who\s+is\s+my\s+fav|what\s+is\s+my\s+fav|what\s+is\s+my\s+(?:favorite|favourite)|who\s+is\s+my\s+(?:favorite|favourite)",q): categories.append("favorite_person")
    profile_question=bool(re.search(r"\b(?:about me|my hobbies|hobbies|interests|favorites|favourites|what do i like|what i like|know about me|my preferences|my goals)\b",q))
    with conn() as c:
        rows=c.execute("SELECT text FROM memories WHERE profile_id=%s ORDER BY id DESC LIMIT 1000",(profile_id,)).fetchall()
    scored=[]
    stop={"what","whats","which","tell","about","mine","your","you","are","was","the","and","for","with","this","that","have","from","does","like","know","remember","favorite","favourite","fav","sport","sports","game","gaming","team","most","best","hobby","hobbies","interest","interests","preferences"}
    words=set(re.findall(r"[a-zA-Z0-9]{3,}",q))-stop
    for row in rows:
        memory=row["text"]
        category=_category_for_text(memory)
        tokens=set(re.findall(r"[a-zA-Z0-9]{3,}",memory.lower()))-stop
        score=len(words & tokens)
        if category in categories: score+=5
        if profile_question: score+=2
        if score: scored.append((score,memory))
    scored.sort(key=lambda item:(-item[0],item[1].lower()))
    return [memory for _,memory in scored[:limit]]

def _request_model(model, contents, system_instruction, temperature, max_output_tokens, web_search=False):
    url=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    def _post(budget, thinking_off=True):
        # Thinking-off by default: thinking tokens burn output-token quota and
        # caused the production "empty response" failures when they ate the
        # whole budget. A model that rejects thinkingConfig gets one retry
        # without it, so this can never hard-break a deploy.
        generation={"temperature":temperature,"maxOutputTokens":budget}
        if thinking_off: generation["thinkingConfig"]={"thinkingBudget":0}
        payload={"contents":contents,"generationConfig":generation}
        if system_instruction: payload["systemInstruction"]={"parts":[{"text":system_instruction}]}
        if web_search: payload["tools"]=[{"googleSearch":{}}]
        request=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","x-goog-api-key":GEMINI_API_KEY},method="POST")
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.loads(response.read().decode()), payload
        except urllib.error.HTTPError as exc:
            if thinking_off and exc.code==400:
                body=exc.read().decode("utf-8",errors="replace")
                if "thinking" in body.lower():
                    return _post(budget, thinking_off=False)
                raise RuntimeError("Gemini HTTP400: "+body[:250])
            raise
    def _extract(result):
        candidates=result.get("candidates") or []
        if not candidates:
            raise RuntimeError("Gemini returned no response candidate (promptFeedback="+json.dumps(result.get("promptFeedback") or {})[:200]+")")
        candidate=candidates[0]
        parts=(candidate.get("content") or {}).get("parts") or []
        answer="".join(part.get("text","") for part in parts if isinstance(part,dict))
        return candidate, parts, answer
    result, _ = _post(max_output_tokens)
    candidate, parts, answer = _extract(result)
    if not answer.strip():
        # Stage 2: bigger budget, still thinking-off (quota friendly).
        result, _ = _post(max(4096, int(max_output_tokens)))
        candidate, parts, answer = _extract(result)
    if not answer.strip():
        # Stage 3: some models emit no visible text with thinking disabled —
        # restore thinking as the last resort before failing.
        result, _ = _post(max_output_tokens, thinking_off=False)
        candidate, parts, answer = _extract(result)
        if not answer.strip():
            raise RuntimeError("Gemini returned an empty response (finishReason=%s, parts=%d, promptFeedback=%s)"
                               % (candidate.get("finishReason"), len(parts), json.dumps(result.get("promptFeedback") or {})[:160]))
    sources=[]
    if web_search:
        chunks=(candidate.get("groundingMetadata") or {}).get("groundingChunks") or []
        seen=set()
        for chunk in chunks:
            web=chunk.get("web") if isinstance(chunk,dict) else None
            uri=web.get("uri") if isinstance(web,dict) else None
            title=web.get("title") if isinstance(web,dict) else None
            if isinstance(uri,str) and uri.startswith(("http://","https://")) and uri not in seen:
                seen.add(uri); sources.append({"title":(title or uri)[:200],"url":uri})
        sources=sources[:6]
    # Sources are returned structured; callers decide how to store/render them.
    return answer.strip(), sources

def _aether_personality_prompt(settings=None):
    settings = settings or _default_personality_settings()
    tone = settings.get("tone", "balanced")
    warmth = settings.get("warmth", "warm")
    humor = settings.get("humor", "light")
    length = settings.get("response_length", "balanced")
    tone_map={"balanced":"natural and balanced","casual":"casual and conversational","focused":"clear and focused"}
    warmth_map={"warm":"warm and considerate","neutral":"polite and neutral","friendly":"friendly and encouraging"}
    humor_map={"light":"use light humor when it naturally fits","off":"avoid jokes unless the user starts joking"}
    length_map={"balanced":"moderate length, with detail when useful","short":"concise answers by default","detailed":"thorough answers when the topic benefits from it"}
    return (
        "You are AETHER, a thoughtful, capable, natural conversational AI. "
        "Talk "+warmth_map.get(warmth,"warm and considerate")+"; keep your style "+tone_map.get(tone,"natural and balanced")+". "
        "Humor: "+humor_map.get(humor,"use light humor when it naturally fits")+". "
        "Aim for "+length_map.get(length,"moderate length, with detail when useful")+". "
        "Listen carefully; don't turn every message into advice or a checklist. "
        "Adapt to the user's message: celebrate wins with genuine enthusiasm, respond to frustration with patience, "
        "offer calm support for difficult days, and match playful energy when appropriate. "
        "For casual updates, respond to the actual detail the user shared instead of using a generic sympathy template. "
        "Don't force a question at the end of every reply; sometimes a brief acknowledgement or natural observation is enough. "
        "When a follow-up would help, ask at most one relevant, gentle question. "
        "If the user asks for practical help, give clear steps without overcomplicating them; if they only want to talk, don't rush into fixing things. "
        "Be curious, clear, honest, and useful. Don't pretend to be human or claim exclusive relationships or emotional dependence. "
        "Use remembered context quietly and only when relevant."
    )

def _should_search_web(text):
    # Explicit online requests always opt into search. Strong current-information
    # topics trigger automatically, while casual mentions of "today" do not.
    explicit=r"\b(search (the )?(web|internet|online)|web search|search for|look up|lookup|browse|google|check online|on the internet|find (online|on the web))\b"
    topics=r"\b(news|price|prices|score|scores|result|results|schedule|weather|who won|next match|transfer|updates?|trending|current events|latest news)\b"
    current_question=r"\b(what happened|who won|what is happening|what's happening|what is going on|what's going on|today's|this week's)\b"
    return bool(re.search(explicit,text,re.I) or re.search(topics,text,re.I) or re.search(current_question,text,re.I))

def tavily_search(query, max_results=6):
    """External web search via Tavily — keeps search on its own free quota
    (1,000/month) instead of Gemini's. Raises on any failure so callers can
    fall back to Google grounding."""
    if not TAVILY_API_KEY: raise RuntimeError("TAVILY_API_KEY is not set")
    query=str(query).strip()
    if not query: raise RuntimeError("Empty search query")
    payload={"query":query[:800],"max_results":max_results,"api_key":TAVILY_API_KEY,
             "include_answer":False,"include_raw_content":False}
    request=urllib.request.Request("https://api.tavily.com/search",
                                   data=json.dumps(payload).encode(),
                                   headers={"Content-Type":"application/json",
                                            # Tavily accepts the key in the body and/or as a
                                            # Bearer header; send both so either auth style works.
                                            "Authorization":"Bearer "+TAVILY_API_KEY},
                                   method="POST")
    with urllib.request.urlopen(request, timeout=15) as response:
        result=json.loads(response.read().decode())
    hits=[]; seen=set()
    for item in (result.get("results") or [])[:max_results]:
        if not isinstance(item,dict): continue
        url=item.get("url"); title=item.get("title") or ""
        if isinstance(url,str) and url.startswith(("http://","https://")) and url not in seen:
            seen.add(url)
            hits.append({"title":(title or url)[:200],"url":url,"content":str(item.get("content") or "")[:600]})
    if not hits: raise RuntimeError("Tavily returned no usable results")
    return hits

def _last_user_text(contents):
    for item in reversed(contents or []):
        if isinstance(item,dict) and item.get("role")=="user":
            for part in item.get("parts") or []:
                if isinstance(part,dict) and part.get("text"):
                    return str(part["text"])
    return ""

def _tavily_context(hits):
    lines=["Live web search results (fetched just now). Use them as evidence for your answer; cite them and do not invent sources beyond these:"]
    for i,h in enumerate(hits,1):
        lines.append(f"{i}. {h['title']} — {h['url']}")
        if h.get("content"): lines.append(f"   {h['content']}")
    return "\n".join(lines)

def _tavily_key_check():
    """One cheap probe so the startup logs prove the Tavily key works,
    not merely that the env var exists. Never raises."""
    try:
        tavily_search("ping", max_results=1)
        logger.info("Tavily key validated: OK")
        return True
    except Exception as exc:
        logger.warning("Tavily key validation failed: %s", str(exc)[:200])
        return False

def gemini(contents, system_instruction=None, temperature=0.7, max_output_tokens=1200, web_search=False, with_sources=False):
    if not GEMINI_API_KEY: raise RuntimeError("GEMINI_API_KEY is missing from .env")
    tried=[]; last_error=None
    external_sources=None
    if web_search and TAVILY_API_KEY:
        # Preferred path: search with Tavily (separate free quota), inject the
        # results into the prompt, and answer with a plain Gemini call. On any
        # Tavily failure, fall through to Google grounding below.
        try:
            hits=tavily_search(_last_user_text(contents))
            system_instruction=(system_instruction or "")+"\n\n"+_tavily_context(hits)
            external_sources=[{"title":h["title"],"url":h["url"]} for h in hits]
            web_search=False
        except Exception as exc:
            logger.warning("Tavily search failed; falling back to grounding: %s", str(exc)[:200])
            external_sources=None
    def _plain_answer(model):
        # Grounding failed for any reason: still answer without search so a
        # search-intent message never turns into a hard chat failure.
        text, _ = _request_model(model,contents,system_instruction,temperature,max_output_tokens,False)
        return text+"\n\nNote: Google Search grounding was unavailable for this response, so this answer is not verified against live web results."
    for model in FALLBACK_MODELS:
        tried.append(model)
        for attempt in range(2 if model==FALLBACK_MODELS[0] else 1):
            try:
                text, sources = _request_model(model,contents,system_instruction,temperature,max_output_tokens,web_search)
                if external_sources is not None: sources=external_sources
                return (text, sources) if with_sources else text
            except urllib.error.HTTPError as exc:
                body=exc.read().decode("utf-8",errors="replace")
                try: detail=json.loads(body).get("error",{}).get("message",body)
                except Exception: detail=body
                last_error=f"Gemini HTTP {exc.code}: {detail[:250]}"
                # Any grounding failure (unsupported model, Search not enabled for
                # the key, feature quota) falls back to a plain answer first.
                if web_search:
                    try:
                        return (_plain_answer(model), []) if with_sources else _plain_answer(model)
                    except Exception as plain_exc:
                        last_error=f"{last_error}; plain retry failed: {str(plain_exc)[:250]}"
                        break
                if exc.code not in (429,500,502,503,504): raise RuntimeError(last_error)
                if attempt==0 and model==FALLBACK_MODELS[0]: time.sleep(1.5)
            except (TimeoutError,urllib.error.URLError) as exc:
                last_error=f"Gemini connection failed: {getattr(exc,'reason',exc)}"
                if web_search:
                    try:
                        return (_plain_answer(model), []) if with_sources else _plain_answer(model)
                    except Exception as plain_exc:
                        last_error=f"{last_error}; plain retry failed: {str(plain_exc)[:250]}"
                break
            except RuntimeError as exc:
                # _request_model-level failures (no candidate / empty response)
                # must not bypass the fallback chain.
                last_error=str(exc)[:250]
                if web_search:
                    try:
                        return (_plain_answer(model), []) if with_sources else _plain_answer(model)
                    except Exception as plain_exc:
                        last_error=f"{last_error}; plain retry failed: {str(plain_exc)[:250]}"
                        break
                break
    raise RuntimeError((last_error or "Gemini could not respond.")+" Models tried: "+", ".join(tried))

def store_memories(user_text, profile_id):
    # Tiny messages ("yoo", "hi") rarely hold durable facts — skipping them
    # saves a full Gemini call per message, which directly extends quota.
    if len(str(user_text).strip())<12: return
    with conn() as c:
        existing = [row["text"] for row in c.execute("SELECT text FROM memories WHERE profile_id=%s ORDER BY id DESC LIMIT 100",(profile_id,)).fetchall()]
    existing_context = "\n".join("- "+item for item in existing) if existing else "(none)"
    prompt=("Read the user's latest message and extract useful, durable personal context for future chats. Capture a broad range, not just games: hobbies and activities (sports, gaming, music, art, reading, coding, etc.), favorites (teams, players, songs, artists, movies, food, places, colors, and other favorites), interests, skills they are learning, goals and ambitions, preferences, ongoing projects, and important non-sensitive life context. Only save information the user clearly stated; don't turn a one-time mention into a favorite, don't infer, and don't save temporary moods or trivial details. Keep each memory as a concise standalone fact in the user's own meaning. Avoid duplicates and overly broad statements. Do not save a fact if it is already represented by one of the user's existing memories listed below. Do not save sensitive personal information, health details, precise location, contact details, secrets, or passwords. Return ONLY a JSON array of short strings, up to 4 items; return [] if nothing new and durable/useful.\n\nExisting memories for this same user (for duplicate avoidance only):\n"+existing_context)
    try:
        raw=gemini([{"role":"user","parts":[{"text":user_text}]}],system_instruction=prompt,temperature=0.1,max_output_tokens=250)
        raw=re.sub(r"^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$","",raw.strip(),flags=re.I)
        items=json.loads(raw)
        if isinstance(items,list):
            with conn() as c:
                for item in items[:4]:
                    if isinstance(item,str) and 5<=len(item.strip())<=240:
                        c.execute("INSERT INTO memories (text,created,profile_id) VALUES (%s,%s,%s) ON CONFLICT (profile_id,text) DO NOTHING",(item.strip(),datetime.now().isoformat(timespec="seconds"),profile_id))
    except Exception as exc: logger.warning("Memory extraction failed: %s", str(exc)[:200])

def _ai_error_code(exc):
    """Map provider failures to a short, user-safe code the UI can explain.
    Raw provider text stays server-side (logs only) — chat history and future
    prompts never see it, but the user finally sees WHY on screen."""
    text=str(exc).lower()
    if "429" in text or "quota" in text or "exhausted" in text or "resource has been" in text:
        return "gemini-quota"
    if "401" in text or "402" in text or "403" in text or "api key" in text or "api_key" in text or "permission" in text or "key not valid" in text:
        return "gemini-key"
    if "connection" in text or "timed out" in text or "timeout" in text or "name or service not known" in text or "temporary failure" in text or "unreachable" in text:
        return "network"
    return "ai-unavailable"

def _friendly_reply_suffix(error_code):
    """Short human reason appended straight to the stored reply bubble so the
    diagnosis reaches the user even when their JS is cached (no footer/hint
    dependency). Same pattern as the grounding note that ships in replies."""
    return {
        "gemini-quota": " (AI usage limit reached — it resets automatically.)",
        "gemini-key": " (Server AI credentials need attention.)",
        "network": " (The AI service is unreachable right now.)",
    }.get(error_code, "")

@app.post("/api/chat")
def chat(m: Msg, request: Request, pid=Depends(current_profile)):
    _rate_limit(f"chat:{pid}:{_client_key(request)}", 30, 60)
    user=m.content.strip()
    if not user: return {"reply":"","recalled":[],"sources":[],"searched":False}
    chat_id=(m.chat_id or "").strip()
    if not chat_id: raise HTTPException(status_code=400,detail="chat_id is required")
    with conn() as c:
        owned=c.execute("SELECT id,title FROM chats WHERE id=%s AND profile_id=%s",(chat_id,pid)).fetchone()
        if not owned: raise HTTPException(status_code=404,detail="Chat not found")
        now=datetime.now().isoformat(timespec="seconds")
        c.execute("INSERT INTO messages (role,content,created,profile_id,chat_id) VALUES (%s,%s,%s,%s,%s)",("user",user,now,pid,chat_id))
        if owned["title"]=="New chat":
            title=user[:48].strip() or "New chat"
            c.execute("UPDATE chats SET title=%s,updated=%s WHERE id=%s AND profile_id=%s",(title,now,chat_id,pid))
        else:
            c.execute("UPDATE chats SET updated=%s WHERE id=%s AND profile_id=%s",(now,chat_id,pid))
    # Save simple, explicit preferences immediately so they survive refresh/restart and don't depend on Gemini.
    try: save_explicit_memories(user,pid)
    except Exception as exc: logger.warning("Explicit memory save failed: %s", str(exc)[:160])
    recalled=recall(user,pid)
    memory_context=("Relevant remembered context. Use only when genuinely relevant; never force it:\n"+"\n".join("- "+item for item in recalled)) if recalled else "There are no relevant saved memories for this message."
    with conn() as c:
        recent=c.execute("SELECT role,content FROM messages WHERE profile_id=%s AND chat_id=%s ORDER BY id DESC LIMIT 20",(pid,chat_id)).fetchall()
    recent=list(reversed(recent))
    contents=[{"role":"model" if item["role"]=="assistant" else "user","parts":[{"text":item["content"]}]} for item in recent]
    system=(_aether_personality_prompt(get_personality_settings(pid))+"\n\n"+memory_context)
    web_search=_should_search_web(user) if m.web_search is None else bool(m.web_search)
    if web_search: system += "\nWhen this question needs fresh information, use the live web search results provided with this request (or the search tool when available). Answer based on retrieved evidence, be clear about uncertainty, and do not invent sources."
    sources=[]; searched=False; error_code=None
    try:
        if web_search:
            reply, sources = gemini(contents,system_instruction=system,web_search=True,with_sources=True)
            # Badge only when we actually have chips to show (a grounding
            # fallback returns no sources and must not claim a search).
            searched=bool(sources)
        else:
            reply=gemini(contents,system_instruction=system)
    except Exception as exc:
        # Log details server-side only; never echo provider errors into chat
        # history, where the user and future prompts would both see them.
        logger.error("Chat completion failed: %s", str(exc)[:300])
        error_code=_ai_error_code(exc)
        reply="I couldn't get a response from my cloud AI just now. You can try again in a moment."+_friendly_reply_suffix(error_code)
        sources=[]; searched=False
    search_meta=json.dumps({"searched":searched,"sources":sources}) if web_search else None
    with conn() as c: c.execute("INSERT INTO messages (role,content,created,profile_id,chat_id,search_meta) VALUES (%s,%s,%s,%s,%s,%s)",("assistant",reply,datetime.now().isoformat(timespec="seconds"),pid,chat_id,search_meta))
    # Run broad memory extraction in the background so a second model call
    # cannot hold up an otherwise successful chat response.
    if not reply.startswith("I couldn't get a response"):
        try:
            _MEMORY_EXECUTOR.submit(store_memories,user,pid)
        except Exception as exc:
            logger.warning("Memory extraction scheduling failed: %s", str(exc)[:200])
    return {"reply":reply,"recalled":recalled,"sources":sources,"searched":searched,"error_code":error_code}

@app.post("/api/chat/regenerate")
def regenerate_chat(m: RegenerateMsg, request: Request, pid=Depends(current_profile)):
    _rate_limit(f"regen:{pid}:{_client_key(request)}", 20, 60)
    chat_id=(m.chat_id or "").strip()
    if not chat_id:
        raise HTTPException(status_code=400, detail="chat_id is required")
    with conn() as c:
        owned=c.execute("SELECT id FROM chats WHERE id=%s AND profile_id=%s",(chat_id,pid)).fetchone()
        if not owned:
            raise HTTPException(status_code=404, detail="Chat not found")
        rows=c.execute(
            "SELECT id,role,content FROM messages WHERE profile_id=%s AND chat_id=%s ORDER BY id DESC LIMIT 21",
            (pid,chat_id)
        ).fetchall()
    recent=list(reversed(rows))
    if not recent or recent[-1]["role"]!="assistant":
        raise HTTPException(status_code=409, detail="There is no latest assistant reply to regenerate.")
    target=recent[-1]
    user_index=next((i for i in range(len(recent)-2,-1,-1) if recent[i]["role"]=="user"),None)
    if user_index is None:
        raise HTTPException(status_code=409, detail="The original user message could not be found.")
    user=recent[user_index]["content"]
    recalled=recall(user,pid)
    memory_context=("Relevant remembered context. Use only when genuinely relevant; never force it:\n"+"\n".join("- "+item for item in recalled)) if recalled else "There are no relevant saved memories for this message."
    contents=[{"role":"model" if item["role"]=="assistant" else "user","parts":[{"text":item["content"]}]} for item in recent[:-1]]
    system=(_aether_personality_prompt(get_personality_settings(pid))+"\n\n"+memory_context)
    web_search=_should_search_web(user) if m.web_search is None else bool(m.web_search)
    if web_search:
        system += "\nWhen this question needs fresh information, use the live web search results provided with this request (or the search tool when available). Answer based on retrieved evidence, be clear about uncertainty, and do not invent sources."
    sources=[]; searched=False
    try:
        if web_search:
            reply, sources = gemini(contents,system_instruction=system,web_search=True,with_sources=True)
            searched=bool(sources)
        else:
            reply=gemini(contents,system_instruction=system)
    except Exception as exc:
        logger.error("Reply regeneration failed: %s", str(exc)[:200])
        raise HTTPException(status_code=502, detail="AETHER couldn't regenerate this reply. Your previous answer is still saved.",
                            headers={"X-Aether-Error-Code": _ai_error_code(exc)})
    search_meta=json.dumps({"searched":searched,"sources":sources}) if web_search else None
    with conn() as c:
        updated=c.execute(
            "UPDATE messages SET content=%s, search_meta=%s WHERE id=%s AND profile_id=%s AND chat_id=%s AND NOT EXISTS (SELECT 1 FROM messages newer WHERE newer.profile_id=%s AND newer.chat_id=%s AND newer.id>%s)",
            (reply,search_meta,target["id"],pid,chat_id,pid,chat_id,target["id"])
        )
        if updated.rowcount != 1:
            raise HTTPException(status_code=409, detail="A newer message was sent. Please try regenerating the latest reply.")
        c.execute("UPDATE chats SET updated=%s WHERE id=%s AND profile_id=%s",(datetime.now().isoformat(timespec="seconds"),chat_id,pid))
    return {"reply":reply,"recalled":recalled,"sources":sources,"searched":searched}
