"""Birthday gating and meal/reminder interactions, without a desktop or network."""

import tempfile
import time
import unittest
from datetime import date, datetime
from pathlib import Path
from types import MethodType, SimpleNamespace
from unittest.mock import MagicMock, patch

from catpet.app import Companion
from catpet.core import MealScheduler, PetState, HAPPY_TEXT, ANNOYED_TEXT, FEED_TEXT, MEAL_TEXT
from catpet.storage import Store


class MealScheduleTests(unittest.TestCase):
    def test_only_local_noon_and_evening_minutes_are_observed(self):
        schedule = MealScheduler()
        for instant in (datetime(2026, 10, 16, 11, 59, 59), datetime(2026, 10, 16, 12, 1),
                        datetime(2026, 10, 16, 17, 59, 59), datetime(2026, 10, 16, 18, 1)):
            self.assertIsNone(schedule.next_due(instant))
        self.assertEqual(schedule.next_due(datetime(2026, 10, 16, 12, 0, 59)), "2026-10-16@lunch")
        schedule.mark_sent("2026-10-16@lunch")
        self.assertEqual(schedule.next_due(datetime(2026, 10, 16, 18, 0)), "2026-10-16@dinner")

    def test_busy_ui_can_deliver_a_detected_meal_later_today(self):
        schedule = MealScheduler()
        schedule.observe(datetime(2026, 10, 16, 12, 0))
        schedule.observe(datetime(2026, 10, 16, 12, 0, 15))
        self.assertEqual(schedule.pending, ["2026-10-16@lunch"])
        self.assertEqual(schedule.next_due(datetime(2026, 10, 16, 12, 2)), "2026-10-16@lunch")

    def test_old_pending_meals_are_never_delivered_tomorrow(self):
        schedule = MealScheduler()
        schedule.observe(datetime(2026, 10, 16, 18, 0))
        self.assertIsNone(schedule.next_due(datetime(2026, 10, 17, 0, 0)))
        self.assertEqual(schedule.pending, [])

    def test_persisted_keys_prevent_restart_duplicates(self):
        delivered = ["2026-10-16@lunch", "2026-10-16@dinner"]
        for hour in (12, 18):
            self.assertIsNone(MealScheduler().next_due(datetime(2026, 10, 16, hour, 0, 30), delivered))
        self.assertEqual(MealScheduler().next_due(datetime(2026, 10, 17, 12, 0), delivered), "2026-10-17@lunch")

    def test_faces_use_ascii_and_offer_distinct_positive_and_annoyed_choices(self):
        self.assertTrue(all(face.isascii() for face in HAPPY_TEXT + ANNOYED_TEXT))
        self.assertGreaterEqual(len(set(HAPPY_TEXT)), 7)
        self.assertGreaterEqual(len(set(ANNOYED_TEXT)), 4)
        self.assertTrue(set(HAPPY_TEXT).isdisjoint(ANNOYED_TEXT))
        for text in FEED_TEXT + MEAL_TEXT["lunch"] + MEAL_TEXT["dinner"]:
            self.assertTrue("\n".join(text.splitlines()[1:]).isascii())


class ControllerEventTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "cat.sqlite3"
        self.store = Store(self.path)
        self.controller = SimpleNamespace(
            store=self.store, state=PetState(asleep=True), meals=MealScheduler(),
            closing=False, onboarding_pending=False, celebration=None, adoption=None,
            reopen_after_celebration=False, drag_in_progress=False, menu_open=False,
            bubble_deadline=0, bubble_action=False,
        )
        for name in ("pet", "panel", "bubble", "tray", "sprites", "screen", "show_panel", "update_name", "check_date", "birthday_closed", "place_bubble", "say", "check_busy_schedule"):
            setattr(self.controller, name, MagicMock())
        self.controller.bubble.isVisible.return_value = False
        self.controller.tray.isVisible.return_value = False
        self.controller.panel.isVisible.return_value = True
        self.controller.interact = lambda: self.controller.state.interact(time.monotonic())
        for name in ("birthday", "finish_adoption", "check_reminders", "check_meal_reminder", "feed_cat", "edge_rect"):
            setattr(self.controller, name, MethodType(getattr(Companion, name), self.controller))
        self.timer_patch = patch("catpet.app.QTimer.singleShot").start()
        self.modal_patch = patch("catpet.app.QApplication.activeModalWidget", return_value=None).start()

    def tearDown(self):
        patch.stopall()
        self.store.close()
        self.temp.cleanup()

    def test_birthday_entrypoint_rejects_non_birthday_without_touching_year(self):
        self.store.set("birthday_year", 2025)
        with patch("catpet.app.date") as clock, patch("catpet.app.Celebration") as overlay:
            for day in (date(2026, 10, 16), date(2026, 10, 17), date(2026, 10, 19), date(2026, 11, 18)):
                clock.today.return_value = day
                self.assertFalse(self.controller.birthday(reopen=True))
            overlay.assert_not_called()
        self.assertEqual(self.store.get("birthday_year"), 2025)
        self.controller.panel.hide.assert_not_called()

    def test_birthday_runs_on_october_18_only_once_in_the_year(self):
        with patch("catpet.app.date") as clock, patch("catpet.app.Celebration") as overlay:
            clock.today.return_value = date(2026, 10, 18)
            self.assertTrue(self.controller.birthday())
            self.assertEqual(self.store.get("birthday_year"), 2026)
            self.assertFalse(self.controller.birthday())
            overlay.assert_called_once()
        self.controller.panel.hide.assert_called_once()
        self.controller.pet.hide.assert_called_once()

    def test_non_birthday_adoption_shows_cat_and_panel_without_surprise(self):
        self.store.set("birthday_year", 2025)
        with patch("catpet.app.date") as clock, patch("catpet.app.Celebration") as overlay:
            clock.today.return_value = date(2026, 10, 16)
            self.controller.finish_adoption("团子")
            overlay.assert_not_called()
        self.assertTrue(self.store.get("adoption_complete"))
        self.assertEqual(self.store.get("cat_name"), "团子")
        self.assertEqual(self.store.get("birthday_year"), 2025)
        self.controller.pet.show.assert_called_once()
        self.controller.show_panel.assert_called_once()

    def test_birthday_adoption_uses_the_same_annual_guard(self):
        with patch("catpet.app.date") as clock, patch("catpet.app.Celebration") as overlay:
            clock.today.return_value = date(2026, 10, 18)
            self.controller.finish_adoption("团子")
            overlay.assert_called_once()
        self.controller.pet.show.assert_not_called()
        self.assertEqual(self.store.get("birthday_year"), 2026)

    def test_task_reminder_has_priority_then_queued_meal_is_delivered_once(self):
        self.store.save_task("交作业", due="2026-10-16T12:00:00")
        with patch("catpet.app.datetime") as clock:
            clock.now.return_value = datetime(2026, 10, 16, 12, 0, 1)
            self.controller.check_reminders()
            self.assertIn("交作业", self.controller.say.call_args.args[0])
            self.assertEqual(self.controller.meals.pending, ["2026-10-16@lunch"])
            self.assertIsNone(self.store.get("meal_reminder_history"))
            self.controller.bubble.isVisible.return_value = True
            self.controller.bubble_deadline = time.monotonic() + 15
            clock.now.return_value = datetime(2026, 10, 16, 12, 0, 15)
            self.controller.check_reminders()
            self.assertEqual(self.controller.say.call_count, 1)
            self.controller.bubble.isVisible.return_value = False
            clock.now.return_value = datetime(2026, 10, 16, 12, 1)
            self.controller.check_reminders()
            self.assertEqual(self.controller.say.call_count, 2)
            self.assertIn("午饭", self.controller.say.call_args.args[0])
            self.controller.check_reminders()
            self.assertEqual(self.controller.say.call_count, 2)
        self.assertEqual(self.store.get("meal_reminder_history"), ["2026-10-16@lunch"])
        self.assertEqual(self.store.due_reminders(datetime(2026, 10, 16, 12, 1)), [])

    def test_meal_notification_key_survives_store_reopen(self):
        self.controller.check_meal_reminder(datetime(2026, 10, 16, 18, 0))
        self.store.close()
        self.store = Store(self.path)
        self.controller.store = self.store
        self.controller.meals = MealScheduler()
        self.controller.check_meal_reminder(datetime(2026, 10, 16, 18, 0, 40))
        self.controller.say.assert_called_once()

    def test_onboarding_and_celebration_defer_meals_without_interrupting(self):
        with patch("catpet.app.datetime") as clock:
            clock.now.return_value = datetime(2026, 10, 16, 12, 0)
            self.controller.onboarding_pending = True
            self.controller.check_reminders()
            self.controller.onboarding_pending = False
            self.controller.celebration = MagicMock()
            self.controller.check_reminders()
            self.controller.say.assert_not_called()
            self.assertEqual(self.controller.meals.pending, ["2026-10-16@lunch"])
            self.controller.celebration = None
            clock.now.return_value = datetime(2026, 10, 16, 12, 2)
            self.controller.check_reminders()
            self.controller.say.assert_called_once()

    def test_feeding_wakes_and_plays_snack_without_persisted_obligations(self):
        self.controller.feed_cat()
        self.assertFalse(self.controller.state.asleep)
        self.assertEqual(self.controller.state.visual(time.monotonic()), "happy")
        self.controller.pet.snack.assert_called_once()
        from catpet.character import FEED_LINES
        self.assertIn(self.controller.say.call_args.args[0], FEED_TEXT+list(FEED_LINES))
        self.assertEqual(self.store.db.execute("SELECT count(*) FROM settings").fetchone()[0], 0)
        self.assertEqual(self.store.tasks(), [])

    def test_feeding_cannot_interrupt_adoption_or_celebration(self):
        self.controller.onboarding_pending = True
        self.controller.feed_cat()
        self.controller.onboarding_pending = False
        self.controller.celebration = MagicMock()
        self.controller.feed_cat()
        self.controller.pet.snack.assert_not_called()

    def test_playful_speech_cannot_overwrite_actionable_task_bubble(self):
        self.controller.bubble_action = True
        self.controller.bubble.isVisible.return_value = True
        self.controller.bubble_deadline = time.monotonic() + 10
        Companion.say(self.controller, FEED_TEXT[0], 5)
        self.controller.bubble.set_text.assert_not_called()

    def test_edge_always_uses_available_geometry_even_with_old_setting(self):
        self.store.set("above_taskbar", False)
        self.assertIs(self.controller.edge_rect(), self.controller.screen().availableGeometry())
        self.assertFalse(self.store.get("above_taskbar"))


if __name__ == "__main__":
    unittest.main()
