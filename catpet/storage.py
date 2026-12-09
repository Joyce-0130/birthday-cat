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
        ''')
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

    def complete(self, task_id, done):
        with self.db:
            self.db.execute("UPDATE tasks SET done=?,notified=0 WHERE id=?", (int(done), task_id))

    def delete(self, task_id):
        with self.db:
            self.db.execute("DELETE FROM tasks WHERE id=?", (task_id,))

    def due_reminders(self, now: datetime):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM tasks WHERE done=0 AND notified=0 AND due IS NOT NULL AND due<=? ORDER BY due",
            (now.isoformat(timespec="seconds"),))]

    def mark_notified(self, ids):
        with self.db:
            self.db.executemany("UPDATE tasks SET notified=1 WHERE id=?", [(i,) for i in ids])

    def close(self):
        self.db.close()
