"""Local, transactional storage. Personal data is never sent to weather services."""
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path


def data_directory() -> Path:
    override = os.environ.get("BIRTHDAYCAT_DATA_DIR")
    base = Path(override) if override else Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local/share"))) / "BirthdayCat"
    base.mkdir(parents=True, exist_ok=True)
    return base


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path))
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS tasks (
              id INTEGER PRIMARY KEY, title TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
              due TEXT, important INTEGER NOT NULL DEFAULT 0, done INTEGER NOT NULL DEFAULT 0,
              notified INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS journal (
              id INTEGER PRIMARY KEY, mood TEXT NOT NULL DEFAULT '', body TEXT NOT NULL,
              created TEXT NOT NULL, updated TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS cat_days (day TEXT PRIMARY KEY, story TEXT NOT NULL, created TEXT, chapter INTEGER);
            CREATE TABLE IF NOT EXISTS cat_thoughts (
              id INTEGER PRIMARY KEY, day TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS cat_thoughts_day ON cat_thoughts(day, created);
            CREATE TABLE IF NOT EXISTS daily_events (
              day TEXT NOT NULL, kind TEXT NOT NULL, ref TEXT NOT NULL DEFAULT '',
              occurred_at TEXT, detail TEXT NOT NULL DEFAULT '',
              PRIMARY KEY(day, kind, ref));
            CREATE TABLE IF NOT EXISTS task_reactions (
              task_id INTEGER NOT NULL, phase TEXT NOT NULL, topic TEXT NOT NULL,
              PRIMARY KEY(task_id, phase));
        ''')
        # Additive migration: pre-v4.1 events genuinely have no recorded time.
        # Leave NULL rather than inventing a timestamp or changing old stories.
        for table, column, declaration in (("cat_days", "created", "TEXT"),
                                            ("cat_days", "chapter", "INTEGER"),
                                            ("daily_events", "occurred_at", "TEXT"),
                                            ("daily_events", "detail", "TEXT NOT NULL DEFAULT ''")):
            columns = {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}
            if column not in columns:
                self.db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {declaration}")
        self.db.commit()

    def get(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, json.dumps(value, ensure_ascii=False)))

    def save_task(self, title, notes="", due=None, important=False, task_id=None):
        title = title.strip()
        if not title:
            raise ValueError("请先给待办起一个名字。")
        if len(title) > 120:
            raise ValueError("待办标题最多 120 个字。")
        if due:
            datetime.fromisoformat(due)
        with self.db:
            if task_id is None:
                cur = self.db.execute("INSERT INTO tasks(title,notes,due,important,created) VALUES(?,?,?,?,?)",
                                      (title, notes, due, int(important), datetime.now().isoformat(timespec="seconds")))
                return cur.lastrowid
            self.db.execute("UPDATE tasks SET title=?,notes=?,due=?,important=?,notified=0 WHERE id=?",
                            (title, notes, due, int(important), task_id))
            return task_id

    def tasks(self, day=None):
        where = " WHERE substr(due,1,10)=?" if day else ""
        query = "SELECT * FROM tasks" + where + " ORDER BY done, important DESC, due IS NULL, due, id DESC"
        return [dict(r) for r in self.db.execute(query, (day,) if day else ())]

    def task(self, task_id):
        row = self.db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        return dict(row) if row else None

    def task_reaction_seen(self, task_id, phase):
        row = self.db.execute("SELECT topic FROM task_reactions WHERE task_id=? AND phase=?", (task_id, phase)).fetchone()
        return row[0] if row else None

    def mark_task_reaction(self, task_id, phase, topic):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO task_reactions VALUES(?,?,?)", (task_id, phase, topic))

    def complete(self, task_id, done):
        with self.db:
            row = self.db.execute("SELECT done FROM tasks WHERE id=?", (task_id,)).fetchone()
            if row is None or bool(row[0]) == bool(done):
                return False
            self.db.execute("UPDATE tasks SET done=?,notified=0 WHERE id=?", (int(done), task_id))
            if done:
                now = datetime.now()
                self.db.execute("INSERT OR IGNORE INTO daily_events(day,kind,ref,occurred_at) VALUES(?,?,?,?)",
                                (now.date().isoformat(), "task", str(task_id), now.isoformat(timespec="microseconds")))
            else:
                self.db.execute("DELETE FROM daily_events WHERE kind='task' AND ref=?", (str(task_id),))
                self.db.execute("DELETE FROM task_reactions WHERE task_id=? AND phase='completed'", (task_id,))
            return bool(done)

    def delete(self, task_id):
        with self.db:
            self.db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
            self.db.execute("DELETE FROM daily_events WHERE kind='task' AND ref=?", (str(task_id),))
            self.db.execute("DELETE FROM task_reactions WHERE task_id=?", (task_id,))

    def save_entry(self, body, mood="", entry_id=None):
        from .diary import MOODS
        body = body.strip()
        if not body and not mood:
            raise ValueError("写一点想法，或选一个心情。")
        if len(body) > 4000:
            raise ValueError("一篇最多 4000 个字，可以分成几篇记。")
        if mood not in MOODS:
            raise ValueError("请选择列表中的心情。")
        stamp = datetime.now().isoformat(timespec="microseconds")
        with self.db:
            if entry_id is None:
                return self.db.execute("INSERT INTO journal(mood,body,created,updated) VALUES(?,?,?,?)",
                                       (mood, body, stamp, stamp)).lastrowid
            cur = self.db.execute("UPDATE journal SET mood=?,body=?,updated=? WHERE id=?",
                                 (mood, body, stamp, entry_id))
            if not cur.rowcount:
                raise ValueError("这篇随记已经不存在了。")
        return entry_id

    def entries(self, day=None):
        where = " WHERE substr(created,1,10)=?" if day else ""
        return [dict(r) for r in self.db.execute("SELECT * FROM journal" + where + " ORDER BY created DESC,id DESC",
                                                (day,) if day else ())]

    def delete_entry(self, entry_id):
        with self.db:
            self.db.execute("DELETE FROM journal WHERE id=?", (entry_id,))
            self.db.execute("DELETE FROM settings WHERE key=?", (f"journal_draft:{entry_id}",))

    def remember_event(self, kind, day=None, ref="", *, at=None, detail=""):
        now = at or datetime.now()
        day = day or now.date().isoformat()
        stamp = now.isoformat(timespec="microseconds") if day == now.date().isoformat() else None
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO daily_events(day,kind,ref,occurred_at,detail) VALUES(?,?,?,?,?)",
                            (day, kind, str(ref), stamp, detail))

    def events(self, day):
        return [dict(r) for r in self.db.execute(
            "SELECT kind,ref,occurred_at,detail,rowid AS sequence FROM daily_events WHERE day=? ORDER BY occurred_at IS NOT NULL,occurred_at,rowid", (day,))]

    def cat_story(self, day, *, at=None):
        from .diary import choose_story
        row = self.db.execute("SELECT story FROM cat_days WHERE day=?", (day,)).fetchone()
        if row:
            return row[0]
        now = at or datetime.now()
        stamp = now.isoformat(timespec="microseconds") if day == now.date().isoformat() else None
        with self.db:
            # Start the new story series at its first chapter, including upgrades.
            # Missing calendar days do not advance or reset the story.
            chapter = self.db.execute("SELECT coalesce(max(chapter),-1)+1 FROM cat_days").fetchone()[0] if stamp else None
            story = choose_story(day, visits=chapter)
            self.db.execute("INSERT INTO cat_days(day,story,created,chapter) VALUES(?,?,?,?)", (day, story, stamp, chapter))
        return story

    def cat_story_time(self, day):
        row = self.db.execute("SELECT created FROM cat_days WHERE day=?", (day,)).fetchone()
        return row[0] if row else None

    def cat_thoughts(self, day):
        return [dict(r) for r in self.db.execute(
            "SELECT id,body,created FROM cat_thoughts WHERE day=? ORDER BY created,id", (day,))]

    def maybe_cat_thought(self, *, at=None, on_open=False):
        """Append at most one fresh thought, preserving history and restart cadence."""
        from .diary import THOUGHTS, THOUGHT_INTERVAL_SECONDS, THOUGHTS_PER_DAY
        now = at or datetime.now()
        day = now.date().isoformat()
        self.cat_story(day, at=now)
        existing = self.cat_thoughts(day)
        if len(existing) >= THOUGHTS_PER_DAY:
            return False
        last = existing[-1]["created"] if existing else self.cat_story_time(day)
        # An explicit first visit can reveal one thought immediately. Subsequent
        # clicks, automatic refreshes and restarts all share the same cooldown.
        if existing or not on_open:
            if last is None or (now - datetime.fromisoformat(last)).total_seconds() < THOUGHT_INTERVAL_SECONDS:
                return False
        with self.db:
            sequence = self.db.execute("SELECT count(*) FROM cat_thoughts").fetchone()[0]
            self.db.execute("INSERT INTO cat_thoughts(day,body,created) VALUES(?,?,?)",
                            (day, THOUGHTS[sequence % len(THOUGHTS)], now.isoformat(timespec="microseconds")))
        return True

    def cat_dates(self):
        return [r[0] for r in self.db.execute("SELECT day FROM cat_days ORDER BY day")]

    def pending_count(self, day):
        return self.db.execute("SELECT count(*) FROM tasks WHERE done=0 AND substr(due,1,10)=?", (day,)).fetchone()[0]

    def busy_counts(self, day, today):
        """Undated tasks added today are on hand, not invented deadlines."""
        scheduled = self.pending_count(day)
        undated = self.db.execute(
            "SELECT count(*) FROM tasks WHERE done=0 AND due IS NULL AND substr(created,1,10)=?",
            (today,)).fetchone()[0] if day == today else 0
        return scheduled, undated

    def due_reminders(self, now: datetime):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM tasks WHERE done=0 AND notified=0 AND due IS NOT NULL AND due<=? ORDER BY due",
            (now.isoformat(timespec="seconds"),))]

    def mark_notified(self, ids):
        with self.db:
            self.db.executemany("UPDATE tasks SET notified=1 WHERE id=?", [(i,) for i in ids])

    def close(self):
        self.db.close()
