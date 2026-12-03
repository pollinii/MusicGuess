import aiosqlite
from .config import DB_PATH

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          user_id INTEGER PRIMARY KEY, name TEXT, points INTEGER DEFAULT 0,
          played INTEGER DEFAULT 0, correct INTEGER DEFAULT 0, best_streak INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS tracks(
          id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, artist TEXT NOT NULL,
          preview_url TEXT, file_id TEXT, source TEXT DEFAULT 'itunes'
        );
        CREATE TABLE IF NOT EXISTS daily(day TEXT PRIMARY KEY, track_id INTEGER NOT NULL);
        """)
        await db.commit()

async def touch_user(user):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO users(user_id,name) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET name=excluded.name",
                         (user.id, user.full_name))
        await db.commit()

async def add_track(title, artist, preview_url=None, file_id=None, source="itunes"):
    async with aiosqlite.connect(DB_PATH) as db:
        # Avoid duplicates when the automatic catalogue refreshes.
        cur = await db.execute(
            "SELECT id FROM tracks WHERE lower(title)=lower(?) AND lower(artist)=lower(?) LIMIT 1",
            (title, artist))
        exists = await cur.fetchone()
        if exists:
            return False
        await db.execute("INSERT INTO tracks(title,artist,preview_url,file_id,source) VALUES(?,?,?,?,?)",
                         (title, artist, preview_url, file_id, source))
        await db.commit()
        return True

async def get_random_track(day=None):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if day:
            cur = await db.execute("SELECT track_id FROM daily WHERE day=?", (day,))
            r = await cur.fetchone()
            if r:
                cur = await db.execute("SELECT * FROM tracks WHERE id=?", (r["track_id"],))
                row = await cur.fetchone()
                if row: return dict(row)
        cur = await db.execute("SELECT * FROM tracks ORDER BY RANDOM() LIMIT 1")
        row = await cur.fetchone()
        if row and day:
            await db.execute("INSERT OR REPLACE INTO daily(day,track_id) VALUES(?,?)", (day,row["id"]))
            await db.commit()
        return dict(row) if row else None

async def record(user_id, points, correct):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET played=played+1, correct=correct+?, points=points+?, best_streak=MAX(best_streak,?) WHERE user_id=?",
                         (int(correct), points, int(correct), user_id))
        await db.commit()

async def get_stats(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        r = await cur.fetchone()
        return dict(r) if r else None

async def get_top():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT name,points FROM users ORDER BY points DESC LIMIT 10")
        return [dict(r) for r in await cur.fetchall()]

async def count_tracks():
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT COUNT(*) FROM tracks")
        return (await cur.fetchone())[0]
