import uuid
from fastapi.testclient import TestClient
import main

suffix = uuid.uuid4().hex[:8]
ua = "testa_" + suffix; ub = "testb_" + suffix
pa = "TestPassword_A_" + suffix; pb = "TestPassword_B_" + suffix
# The context manager runs app lifespan, which initializes the schema now that
# init_db() no longer runs at import time.
with TestClient(main.app) as c:
    try:
        ra = c.post("/api/auth/register", json={"username": ua, "password": pa})
        assert ra.status_code == 200, ("register A", ra.status_code, ra.text)
        rb = c.post("/api/auth/register", json={"username": ub, "password": pb})
        assert rb.status_code == 200, ("register B", rb.status_code, rb.text)
        # switch client sessions explicitly
        ca = TestClient(main.app); ca.cookies.update(ra.cookies)
        cb = TestClient(main.app); cb.cookies.update(rb.cookies)
        assert ca.get("/api/auth/me").json()["username"] == ua
        assert cb.get("/api/auth/me").json()["username"] == ub
        # Health probes are live for Render/Docker checks.
        assert c.get("/healthz").json() == {"status": "ok"}
        assert c.get("/readyz").status_code == 200
        chat = ca.post("/api/chats").json()["id"]
        with main.conn() as db:
            db.execute("INSERT INTO messages(role,content,created,profile_id,chat_id) VALUES(%s,%s,%s,%s,%s)", ("user", "TEST PRIVATE A", "test", "user-" + ra.json()["id"], chat))
            db.execute("INSERT INTO memories(text,created,profile_id) VALUES(%s,%s,%s)", ("TEST MEMORY A", "test", "user-" + ra.json()["id"]))
        assert len(ca.get("/api/chats").json()) >= 1
        assert "TEST PRIVATE A" in ca.get("/api/history", params={"chat_id": chat}).text
        assert "TEST PRIVATE A" not in cb.get("/api/history", params={"chat_id": chat}).text
        assert "TEST MEMORY A" in ca.get("/api/memories").text
        assert "TEST MEMORY A" not in cb.get("/api/memories").text
        # Explicit preference memory must survive a new chat and remain account-scoped.
        main.save_explicit_memories("My favorite sport is football", "user-" + ra.json()["id"])
        assert any("favorite sport: football" in item for item in main.recall("what is my favorite sport?", "user-" + ra.json()["id"]))
        assert not any("favorite sport: football" in item for item in main.recall("what is my favorite sport?", "user-" + rb.json()["id"]))
        assert cb.get("/api/history", params={"chat_id": chat}).json() == []
        # Chat management stays profile-scoped and deleting a chat never deletes saved memories.
        renamed = ca.patch(f"/api/chats/{chat}", json={"title": "  Private   project  ", "is_pinned": True})
        assert renamed.status_code == 200 and renamed.json()["title"] == "Private project" and renamed.json()["is_pinned"] is True
        assert cb.patch(f"/api/chats/{chat}", json={"title": "Not yours"}).status_code == 404
        assert cb.delete(f"/api/chats/{chat}").status_code == 404
        assert any(item["id"] == chat and item["is_pinned"] for item in ca.get("/api/chats").json())
        assert ca.delete(f"/api/chats/{chat}").status_code == 200
        assert ca.get("/api/history", params={"chat_id": chat}).json() == []
        assert "TEST MEMORY A" in ca.get("/api/memories").text
        # Clearing history removes messages AND chat rows (no invisible orphans).
        extra = ca.post("/api/chats").json()["id"]
        with main.conn() as db:
            db.execute("INSERT INTO messages(role,content,created,profile_id,chat_id) VALUES(%s,%s,%s,%s,%s)", ("user", "TO BE CLEARED", "test", "user-" + ra.json()["id"], extra))
        assert ca.delete("/api/history").status_code == 200
        assert ca.get("/api/chats").json() == []
        assert "TEST MEMORY A" in ca.get("/api/memories").text
        assert ca.post("/api/auth/logout").status_code == 200
        assert ca.get("/api/auth/me").status_code == 401
        print("PASS: register/login sessions, account chat/memory isolation, cross-account chat blocked, clear history leaves no orphan chats, health probes, logout invalidates session")
    finally:
        with main.conn() as db:
            ids = db.execute("SELECT id FROM users WHERE username IN (%s,%s)", (ua, ub)).fetchall()
            for x in ids:
                pid = "user-" + x["id"]
                db.execute("DELETE FROM messages WHERE profile_id=%s", (pid,))
                db.execute("DELETE FROM memories WHERE profile_id=%s", (pid,))
                db.execute("DELETE FROM chats WHERE profile_id=%s", (pid,))
                db.execute("DELETE FROM sessions WHERE user_id=%s", (x["id"],))
                db.execute("DELETE FROM users WHERE id=%s", (x["id"],))
