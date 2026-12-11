"""Configurable tenant routing, authentication, and quota accounting."""
import hashlib
import hmac
import re
import time

TITLE = "EdgeGate"
ROUTES = {"catalog": {"items": ["gpu-small", "gpu-large"]}, "health": {"status": "ok"}}


def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


def setup(db):
    db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS tenants (
            name TEXT PRIMARY KEY, key_hash TEXT NOT NULL, route TEXT NOT NULL,
            quota INTEGER NOT NULL CHECK(quota > 0));
        CREATE TABLE IF NOT EXISTS counters (
            tenant TEXT REFERENCES tenants(name), minute INTEGER, count INTEGER NOT NULL,
            PRIMARY KEY(tenant, minute));
        CREATE TABLE IF NOT EXISTS decisions (code INTEGER PRIMARY KEY, total INTEGER NOT NULL);
    """)
    db.executemany("INSERT OR IGNORE INTO tenants VALUES (?, ?, ?, ?)",
                   [(name, digest(key), route, quota) for name, key, route, quota in [
                       ("atlas", "atlas-demo", "catalog", 120),
                       ("meridian", "meridian-demo", "health", 60),
                       ("sandbox", "sandbox-demo", "catalog", 4)]])


def snapshot(db):
    minute = int(time.time() // 60)
    rows = db.execute("""
        SELECT t.name,t.route,t.quota,COALESCE(c.count,0) AS used FROM tenants t
        LEFT JOIN counters c ON c.tenant=t.name AND c.minute=? ORDER BY t.name
    """, (minute,)).fetchall()
    decisions = dict(db.execute("SELECT code,total FROM decisions"))
    return {"metrics": [["Tenants", len(rows)], ["Accepted", decisions.get(200, 0)],
                        ["Unauthorized", decisions.get(401, 0)], ["Rate limited", decisions.get(429, 0)]],
            "tables": [{"title": "Tenant policies",
                        "headers": ["Tenant", "Integration", "Requests/min", "Used this minute"],
                        "rows": [list(row) for row in rows]}]}


def route(db, name, key):
    row = db.execute("SELECT * FROM tenants WHERE name=?", (name,)).fetchone()
    if not row or not hmac.compare_digest(row["key_hash"], digest(key)):
        return 401, {"error": "Invalid tenant credentials"}
    minute = int(time.time() // 60)
    count = db.execute("SELECT count FROM counters WHERE tenant=? AND minute=?", (name, minute)).fetchone()
    if count and count[0] >= row["quota"]:
        return 429, {"error": "Tenant quota reached", "reset_at": (minute+1)*60}
    db.execute("DELETE FROM counters WHERE tenant=? AND minute<?", (name, minute))
    db.execute("""
        INSERT INTO counters VALUES (?, ?, 1)
        ON CONFLICT(tenant,minute) DO UPDATE SET count=count+1
    """, (name, minute))
    return 200, {"message": f'Dispatched to {row["route"]}', "upstream": ROUTES[row["route"]]}


def change(db, data):
    action, name, key = (data.get(field, "") for field in ("action", "tenant", "key"))
    if not isinstance(name, str) or not isinstance(key, str):
        return 400, {"error": "Tenant and key must be strings"}
    if action == "request":
        code, result = route(db, name, key)
        db.execute("INSERT INTO decisions VALUES (?,1) ON CONFLICT(code) DO UPDATE SET total=total+1", (code,))
        return code, result
    if action != "policy":
        return 400, {"error": "Unknown action"}
    integration = data.get("route")
    quota = int(data.get("quota", 0))
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,39}", name) or len(key) < 8 or integration not in ROUTES or not 1 <= quota <= 100000:
        return 400, {"error": "Enter a valid tenant slug, key (8+ characters), route, and quota"}
    db.execute("""
        INSERT INTO tenants VALUES (?,?,?,?) ON CONFLICT(name) DO UPDATE
        SET key_hash=excluded.key_hash,route=excluded.route,quota=excluded.quota
    """, (name, digest(key), integration, quota))
    return 200, {"message": f"Saved policy for {name}"}
