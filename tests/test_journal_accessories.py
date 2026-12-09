import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from catpet.storage import Store
from catpet.diary import cat_note, accessory_for_day, wear_birthday_hat, STORIES
from catpet.character import STORY_ARCS


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)/'cat.sqlite3'
        self.store = Store(self.path)

    def tearDown(self):
        self.store.close(); self.temp.cleanup()

    def test_entries_survive_restart_and_keep_creation_date_on_edit(self):
        entry = self.store.save_entry('今天看到一只猫', 'happy')
        created = self.store.entries()[0]['created']
        self.store.close(); self.store = Store(self.path)
        self.store.save_entry('后来它睡了', 'calm', entry)
        self.assertEqual(self.store.entries()[0]['body'], '后来它睡了')
        self.assertEqual(self.store.entries()[0]['created'], created)

    def test_mood_only_and_text_only_are_both_allowed_but_empty_is_not(self):
        self.store.save_entry('', 'mixed')
        self.store.save_entry('一件小事')
        with self.assertRaises(ValueError): self.store.save_entry('  ')
        with self.assertRaises(ValueError): self.store.save_entry('x', 'invented')
        with self.assertRaises(ValueError): self.store.save_entry('x'*4001)
        self.assertEqual(len(self.store.entries()), 2)

    def test_completion_requires_false_to_true_transition(self):
        task = self.store.save_task('做一件事')
        self.assertFalse(self.store.complete(9999, True))
        self.assertTrue(self.store.complete(task, True))
        self.assertFalse(self.store.complete(task, True))
        self.assertEqual(len(self.store.events(date.today().isoformat())), 1)
        self.assertFalse(self.store.complete(task, False))
        self.assertEqual(self.store.events(date.today().isoformat()), [])
        self.assertTrue(self.store.complete(task, True))
        self.store.delete(task)
        self.assertEqual(self.store.events(date.today().isoformat()), [])

    def test_cat_diary_is_stable_and_does_not_copy_or_interpret_free_text(self):
        today = date.today().isoformat()
        story = self.store.cat_story(today)
        self.store.save_entry('今天很难但结果非常好 PRIVATE-1234')
        note = cat_note(self.store, today)
        self.assertIn(story, note)
        self.assertNotIn('PRIVATE', note)
        self.assertNotIn('低落', note)
        self.store.close(); self.store = Store(self.path)
        self.assertEqual(self.store.cat_story(today), story)
        self.assertIn(story, STORIES+tuple(text for series in STORY_ARCS for text in series))

    def test_diary_has_own_thoughts_instead_of_every_mood_reply(self):
        today = date.today().isoformat()
        self.assertIn(self.store.cat_story(today), cat_note(self.store, today))
        entry = self.store.save_entry('', 'tired')
        self.store.remember_event('fed'); self.store.remember_event('fed')
        self.assertEqual(len(self.store.events(today)), 1)
        note = cat_note(self.store, today)
        self.assertIn('研究了碗底', note)
        self.assertNotIn('剩下的空白', note)
        self.store.delete_entry(entry)
        self.assertNotIn('剩下的空白', cat_note(self.store, today))

    def test_deleting_entry_also_removes_edit_draft_and_does_not_recreate_it(self):
        entry = self.store.save_entry('要删除')
        self.store.set(f'journal_draft:{entry}', {'body':'草稿'})
        self.store.delete_entry(entry)
        self.assertEqual(self.store.entries(), [])
        self.assertIsNone(self.store.get(f'journal_draft:{entry}'))
        with self.assertRaises(ValueError): self.store.save_entry('已不存在', entry_id=entry)

    def test_old_schema_migrates_without_changing_existing_data(self):
        self.store.close()
        old = Path(self.temp.name)/'old.sqlite3'
        db=sqlite3.connect(old)
        db.executescript('''CREATE TABLE tasks(id INTEGER PRIMARY KEY,title TEXT NOT NULL,notes TEXT NOT NULL DEFAULT '',due TEXT,important INTEGER NOT NULL DEFAULT 0,done INTEGER NOT NULL DEFAULT 0,notified INTEGER NOT NULL DEFAULT 0,created TEXT NOT NULL);
          CREATE TABLE settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
          INSERT INTO tasks VALUES(4,'旧待办','','2026-10-18T12:00:00',0,0,1,'2026-10-16');
          INSERT INTO settings VALUES('cat_name','"旧名字"');
          INSERT INTO settings VALUES('adoption_complete','true');''')
        db.close()
        self.store = Store(old)
        self.assertEqual(self.store.get('cat_name'), '旧名字')
        self.assertTrue(self.store.get('adoption_complete'))
        self.assertEqual(self.store.tasks()[0]['notified'], 1)
        self.store.save_entry('新版本仍然在')
        self.assertEqual(len(self.store.tasks()), 1)


class AccessoriesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name)/'cat.sqlite3')

    def tearDown(self):
        self.store.close(); self.temp.cleanup()

    def test_hat_unlock_is_date_gated_and_default_is_none(self):
        self.assertEqual(accessory_for_day(self.store, date(2026,10,17)), 'none')
        for day in (date(2026,10,17),date(2026,10,19),date(2026,11,18)):
            self.assertFalse(wear_birthday_hat(self.store,day))
            self.assertIsNone(self.store.get('birthday_hat_unlocked'))
        self.assertTrue(wear_birthday_hat(self.store,date(2026,10,18)))
        self.assertEqual(accessory_for_day(self.store,date(2026,10,18)), 'birthday')

    def test_automatic_hat_expires_next_day_but_choice_is_kept(self):
        wear_birthday_hat(self.store,date(2026,10,18))
        self.assertEqual(accessory_for_day(self.store,date(2026,10,19)), 'none')
        self.assertTrue(self.store.get('birthday_hat_unlocked'))
        self.store.set('accessory','birthday'); self.store.set('accessory_auto_day',None)
        self.assertEqual(accessory_for_day(self.store,date(2026,10,20)), 'birthday')

    def test_removing_hat_on_birthday_survives_restart(self):
        wear_birthday_hat(self.store,date(2026,10,18))
        self.store.set('accessory','none'); self.store.set('accessory_auto_day',None)
        self.assertEqual(accessory_for_day(self.store,date(2026,10,18)), 'none')
        self.store.set('accessory','bow')
        self.assertEqual(accessory_for_day(self.store,date(2026,10,19)), 'bow')


if __name__ == '__main__': unittest.main()
