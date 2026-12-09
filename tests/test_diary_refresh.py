import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from catpet.storage import Store
from catpet.diary import cat_timeline, cat_note, THOUGHTS
from catpet.character import STORY_ARCS


class DiaryRefreshTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'cat.sqlite3'
        self.store = Store(self.path)
        self.start = datetime(2026, 10, 17, 9)
        self.day = '2026-10-17'

    def tearDown(self):
        self.store.close(); self.temp.cleanup()

    def test_first_open_adds_a_thought_then_clicks_and_restarts_share_cooldown(self):
        self.store.cat_story(self.day, at=self.start)
        self.assertTrue(self.store.maybe_cat_thought(at=self.start, on_open=True))
        original = cat_timeline(self.store, self.day)
        for n in range(20):
            self.assertFalse(self.store.maybe_cat_thought(at=self.start + timedelta(seconds=n), on_open=True))
        self.store.close(); self.store = Store(self.path)
        self.assertFalse(self.store.maybe_cat_thought(at=self.start + timedelta(minutes=4, seconds=59), on_open=True))
        self.assertEqual(cat_timeline(self.store, self.day), original)
        self.assertTrue(self.store.maybe_cat_thought(at=self.start + timedelta(minutes=5), on_open=True))

    def test_automatic_refresh_adds_at_five_minutes_without_replacing_daily_story(self):
        self.assertFalse(self.store.maybe_cat_thought(at=self.start))
        self.assertFalse(self.store.maybe_cat_thought(at=self.start + timedelta(minutes=4, seconds=59)))
        self.assertTrue(self.store.maybe_cat_thought(at=self.start + timedelta(minutes=5)))
        items = cat_timeline(self.store, self.day)
        self.assertEqual([i['at'][11:16] for i in items], ['09:00', '09:05'])
        self.assertEqual(items[0]['text'], STORY_ARCS[0][0])
        self.assertEqual(self.store.cat_story(self.day), STORY_ARCS[0][0])

    def test_daily_cap_and_no_missing_day_or_time_backfill(self):
        for n in range(4):
            self.assertTrue(self.store.maybe_cat_thought(at=self.start + timedelta(minutes=5*n), on_open=True))
        self.assertFalse(self.store.maybe_cat_thought(at=self.start + timedelta(hours=10), on_open=True))
        self.assertEqual(len(self.store.cat_thoughts(self.day)), 4)
        later = self.start + timedelta(days=6)
        self.assertTrue(self.store.maybe_cat_thought(at=later, on_open=True))
        self.assertEqual(self.store.cat_dates(), ['2026-10-17', '2026-10-23'])
        self.assertEqual(len(self.store.cat_thoughts('2026-10-23')), 1)
        self.assertEqual(self.store.cat_story('2026-10-23'), STORY_ARCS[0][1])

    def test_long_pause_adds_just_one_current_entry_and_clock_rollback_cannot_spam(self):
        self.store.maybe_cat_thought(at=self.start, on_open=True)
        later = self.start + timedelta(hours=4)
        self.assertTrue(self.store.maybe_cat_thought(at=later))
        self.assertEqual(len(self.store.cat_thoughts(self.day)), 2)
        self.assertFalse(self.store.maybe_cat_thought(at=later - timedelta(minutes=20), on_open=True))
        self.assertFalse(self.store.maybe_cat_thought(at=later, on_open=True))

    def test_timeline_merges_event_thoughts_and_musings_chronologically(self):
        self.store.cat_story(self.day, at=self.start)
        self.store.maybe_cat_thought(at=self.start + timedelta(minutes=10), on_open=True)
        self.store.remember_event('fed', self.day, at=self.start + timedelta(minutes=5))
        items = cat_timeline(self.store, self.day)
        self.assertEqual([i['kind'] for i in items], ['story', 'fed', 'musing'])
        self.assertEqual([i['at'][11:16] for i in items], ['09:00', '09:05', '09:10'])
        original = cat_note(self.store, self.day)
        self.assertEqual(cat_note(self.store, self.day), original)
        self.assertEqual(len(self.store.cat_thoughts(self.day)), 1)

    def test_upgrade_preserves_existing_data_unknown_times_and_private_writing(self):
        self.store.close()
        db = sqlite3.connect(self.path)
        db.execute('DROP TABLE cat_thoughts')
        db.execute("INSERT INTO cat_days(day,story) VALUES(?,?)", (self.day, '原来的故事'))
        db.commit(); db.close()
        self.store = Store(self.path)
        self.store.set('cat_name', '团子'); self.store.set('adoption_complete', True)
        self.store.save_entry('PRIVATE-TEXT', 'happy')
        self.assertFalse(self.store.maybe_cat_thought(at=self.start))
        self.assertTrue(self.store.maybe_cat_thought(at=self.start, on_open=True))
        items = cat_timeline(self.store, self.day)
        self.assertEqual(items[0]['text'], '原来的故事'); self.assertIsNone(items[0]['at'])
        self.assertIn('此前记录', cat_note(self.store, self.day))
        self.assertNotIn('PRIVATE-TEXT', cat_note(self.store, self.day))
        self.assertEqual(self.store.get('cat_name'), '团子')
        self.assertTrue(self.store.get('adoption_complete'))
        self.assertEqual(len(self.store.entries()), 1)

    def test_musings_cycle_only_after_full_library_across_days_and_restarts(self):
        seen = []
        for n in range(len(THOUGHTS)):
            day = self.start + timedelta(days=n // 4, minutes=5*(n % 4))
            self.assertTrue(self.store.maybe_cat_thought(at=day, on_open=True))
            seen.append(self.store.cat_thoughts(day.date().isoformat())[-1]['body'])
            if n == 7:
                self.store.close(); self.store = Store(self.path)
        self.assertEqual(len(set(seen)), len(THOUGHTS))


if __name__ == '__main__': unittest.main()
