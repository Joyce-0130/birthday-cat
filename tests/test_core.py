import tempfile
import unittest
from datetime import datetime, date
from pathlib import Path
from catpet.core import PetState, birthday_due, weather_concern
from catpet.storage import Store


class BehaviorTests(unittest.TestCase):
    def test_center_sleeps_at_60_seconds(self):
        pet = PetState(last_interaction=20)
        self.assertFalse(pet.tick(79.99))
        self.assertTrue(pet.tick(80))
        self.assertEqual(pet.visual(80), "sleep")

    def test_edge_sleeps_at_120_seconds(self):
        pet = PetState(mode="edge", last_interaction=20)
        self.assertFalse(pet.tick(139.99))
        self.assertTrue(pet.tick(140))

    def test_typing_resets_inactivity(self):
        pet = PetState(last_interaction=0)
        pet.interact(50)
        self.assertFalse(pet.tick(100))
        self.assertTrue(pet.tick(110))

    def test_tenth_consecutive_tap_is_annoyed(self):
        pet = PetState()
        for i in range(9): self.assertEqual(pet.tap(i * .3), "happy")
        self.assertEqual(pet.tap(2.7), "annoyed")
        self.assertEqual(pet.tap(3.0), "annoyed")

    def test_rapid_click_sequence_resets_after_pause(self):
        pet = PetState()
        for i in range(9): pet.tap(i*.1)
        self.assertEqual(pet.tap(5), "happy")
        self.assertEqual(pet.tap_count, 1)

    def test_click_wakes_cat(self):
        pet = PetState(asleep=True)
        pet.tap(40); self.assertFalse(pet.asleep)

    def test_reading_is_glasses_state(self):
        pet = PetState(reading=True)
        self.assertEqual(pet.visual(1), "reading")
        pet.tick(60); self.assertEqual(pet.visual(60), "sleep")

    def test_dragging_between_modes_restarts_timer(self):
        pet = PetState(asleep=True)
        pet.set_mode("edge", 80)
        self.assertEqual(pet.visual(81), "walk")
        self.assertFalse(pet.tick(199))
        self.assertTrue(pet.tick(200))

    def test_birthday_runs_once_per_year(self):
        self.assertTrue(birthday_due(date(2026,10,18), None))
        self.assertFalse(birthday_due(date(2026,10,18), 2026))
        self.assertTrue(birthday_due(date(2027,10,18), 2026))
        self.assertFalse(birthday_due(date(2026,10,17), None))
        self.assertFalse(birthday_due(date(2026,11,18), None))

    def test_weather_thresholds(self):
        for temp,code,rain in [(35,0,0),(5,0,0),(25,95,0),(25,65,0),(25,3,10)]:
            self.assertTrue(weather_concern(temp,code,rain))
        self.assertFalse(weather_concern(25,3,0))


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)/"cat.sqlite3"
        self.store = Store(self.path)

    def tearDown(self):
        self.store.close(); self.temp.cleanup()

    def test_tasks_survive_reopening(self):
        self.store.save_task("生日礼物", "手作", "2026-10-18T12:30:00", True)
        self.store.close(); self.store = Store(self.path)
        task = self.store.tasks()[0]
        self.assertEqual(task["title"], "生日礼物")
        self.assertEqual(task["notes"], "手作")
        self.assertEqual(task["due"], "2026-10-18T12:30:00")
        self.assertTrue(task["important"])

    def test_calendar_filters_dates(self):
        self.store.save_task("A", due="2026-10-18T00:00:00")
        self.store.save_task("B", due="2026-10-19T00:00:00")
        self.store.save_task("C")
        self.assertEqual([t["title"] for t in self.store.tasks("2026-10-18")], ["A"])

    def test_only_unfinished_due_tasks_remind(self):
        a = self.store.save_task("A", due="2026-10-18T09:00:00")
        b = self.store.save_task("B", due="2026-10-18T09:00:00")
        self.store.complete(b,True)
        self.store.save_task("C", due="2026-10-18T12:00:00")
        self.store.save_task("D")
        due = self.store.due_reminders(datetime(2026,10,18,10))
        self.assertEqual([t["id"] for t in due], [a])
        self.store.mark_notified([a])
        self.assertEqual(self.store.due_reminders(datetime(2026,10,18,10)), [])

    def test_reminder_stays_dismissed_after_reopen(self):
        task_id = self.store.save_task("A", due="2026-10-18T09:00:00")
        self.store.mark_notified([task_id]); self.store.close(); self.store = Store(self.path)
        self.assertEqual(self.store.due_reminders(datetime(2026,10,18,10)), [])

    def test_edit_deadline_resets_reminder(self):
        task_id = self.store.save_task("A", due="2026-10-18T09:00:00")
        self.store.mark_notified([task_id])
        self.store.save_task("A",due="2026-10-19T09:00:00",task_id=task_id)
        self.assertEqual(len(self.store.due_reminders(datetime(2026,10,19,10))),1)

    def test_settings_roundtrip(self):
        self.store.set("recipient", "小猫主人")
        self.assertEqual(self.store.get("recipient"),"小猫主人")

    def test_invalid_title_rejected(self):
        with self.assertRaises(ValueError): self.store.save_task("  ")

    def test_delete_and_complete(self):
        task_id = self.store.save_task("A"); self.store.complete(task_id,True)
        self.assertTrue(self.store.tasks()[0]["done"])
        self.store.delete(task_id); self.assertEqual(self.store.tasks(),[])


if __name__ == "__main__": unittest.main()
