import tempfile
import time
import unittest
from datetime import datetime, date
from pathlib import Path
from types import SimpleNamespace, MethodType
from unittest.mock import MagicMock, patch
from catpet.storage import Store
from catpet.diary import cat_note, cat_timeline, REPLIES
from catpet.character import STORY_ARCS, PAW_REPLIES, is_night, paw_reaction
from catpet.app import Companion
from catpet.core import PetState, MealScheduler


class CharacterTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'cat.sqlite3'
        self.store=Store(self.path)
        self.day='2026-10-17'

    def tearDown(self):
        self.store.close();self.temp.cleanup()

    def controller(self):
        c=SimpleNamespace(store=self.store,closing=False,onboarding_pending=False,celebration=None,
            pending_busy_day=None,night_pending=True,state=PetState(last_interaction=time.monotonic()),
            meals=MealScheduler(),drag_in_progress=False,menu_open=False,bubble_deadline=0,
            bubble=MagicMock(),panel=MagicMock(),pet=MagicMock(),say=MagicMock(return_value=True))
        c.bubble.isVisible.return_value=False
        c.interact=lambda:c.state.interact(time.monotonic())
        return c

    def test_story_chapters_continue_after_absence_and_restart_without_streak_requirements(self):
        story=self.store.cat_story(self.day,at=datetime(2026,10,17,8))
        self.assertEqual(story,STORY_ARCS[0][0])
        self.assertEqual(self.store.cat_story(self.day,at=datetime(2026,10,17,23)),story)
        self.store.close();self.store=Store(self.path)
        self.assertEqual(self.store.cat_story('2026-10-25',at=datetime(2026,10,25,9)),STORY_ARCS[0][1])
        self.assertEqual(self.store.cat_story('2026-11-20',at=datetime(2026,11,20,9)),STORY_ARCS[0][2])
        self.assertEqual(len(self.store.cat_dates()),3)

    def test_existing_story_survives_upgrade_and_new_series_begins_at_chapter_one(self):
        with self.store.db:
            self.store.db.execute("INSERT INTO cat_days(day,story,created) VALUES('2026-10-16','原来的猫猫故事',NULL)")
        self.assertEqual(self.store.cat_story('2026-10-16'),'原来的猫猫故事')
        self.assertEqual(self.store.cat_story(self.day,at=datetime(2026,10,17,8)),STORY_ARCS[0][0])

    def test_chatter_moods_and_repeated_feeds_do_not_turn_diary_into_chat_log(self):
        self.store.cat_story(self.day,at=datetime(2026,10,17,8))
        self.store.remember_event('busy',self.day,detail='OLD-BUSY-CHAT',at=datetime(2026,10,17,10))
        for i in range(20):
            self.store.remember_event('fed',self.day,ref=str(i),at=datetime(2026,10,17,11,i))
            self.store.remember_event('task',self.day,ref=str(i),at=datetime(2026,10,17,12,i))
        with patch('catpet.storage.datetime') as clock:
            clock.now.return_value=datetime(2026,10,17,13)
            for mood in REPLIES:self.store.save_entry('PRIVATE-JOURNAL',mood)
        text=cat_note(self.store,self.day)
        self.assertEqual(len(cat_timeline(self.store,self.day)),2)
        self.assertNotIn('OLD-BUSY-CHAT',text);self.assertNotIn('PRIVATE-JOURNAL',text)
        self.assertTrue(all(reply not in text for reply in REPLIES.values()))
        self.assertEqual(len(self.store.events(self.day)),41) # old records were not deleted

    def test_three_completions_inspire_one_thought_not_three_status_lines(self):
        self.store.cat_story(self.day,at=datetime(2026,10,17,8))
        for n in range(2):self.store.remember_event('task',self.day,ref=str(n),at=datetime(2026,10,17,9,n))
        self.assertEqual(len(cat_timeline(self.store,self.day)),1)
        self.store.remember_event('task',self.day,ref='third',at=datetime(2026,10,17,10))
        items=cat_timeline(self.store,self.day)
        self.assertEqual(len(items),2);self.assertEqual(items[1]['at'][11:16],'10:00')
        self.assertIn('站成了趴着',items[1]['text'])

    def test_hand_reactions_have_three_outcomes_without_new_scores(self):
        c=self.controller()
        with patch('catpet.storage.datetime') as clock:
            clock.now.return_value=datetime(2026,10,17,8)
            for roll,outcome in ((.1,'touch'),(.6,'curious'),(.9,'withdraw')):
                with patch('catpet.app.random.random',return_value=roll):Companion.offer_hand(c)
                self.assertEqual(c.pet.reach.call_args.args[0],outcome)
                self.assertIn(c.say.call_args.args[0],PAW_REPLIES[outcome])
        self.assertEqual(len(self.store.events(self.day)),1)
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM settings').fetchone()[0],0)
        self.assertEqual(paw_reaction(.5),'curious');self.assertEqual(paw_reaction(.8),'withdraw')

    def test_hand_cannot_interrupt_onboarding_or_celebration(self):
        c=self.controller();c.onboarding_pending=True;Companion.offer_hand(c)
        c.onboarding_pending=False;c.celebration=object();Companion.offer_hand(c)
        c.pet.reach.assert_not_called();self.assertEqual(self.store.events(self.day),[])

    def test_night_greeting_waits_for_other_bubbles_and_only_speaks_once(self):
        c=self.controller()
        with patch('catpet.app.datetime') as clock,patch('catpet.app.QApplication.activeModalWidget',return_value=None),patch('catpet.app.QApplication.activePopupWidget',return_value=None):
            clock.now.return_value=datetime(2026,10,17,23,40)
            c.bubble.isVisible.return_value=True;c.bubble_deadline=time.monotonic()+8
            Companion.try_night_greeting(c);c.say.assert_not_called()
            c.bubble.isVisible.return_value=False;Companion.try_night_greeting(c)
            c.say.assert_called_once()
            self.store.close();self.store=Store(self.path);c.store=self.store;c.night_pending=True
            Companion.try_night_greeting(c);c.say.assert_called_once()
        self.assertEqual(self.store.events(self.day),[])
        self.assertFalse(c.night_pending)

    def test_night_greeting_is_discarded_by_daylight_and_never_wakes_sleeping_cat(self):
        c=self.controller();c.state.asleep=True
        with patch('catpet.app.datetime') as clock:
            clock.now.return_value=datetime(2026,10,17,2)
            Companion.try_night_greeting(c);c.say.assert_not_called();self.assertTrue(c.state.asleep)
            clock.now.return_value=datetime(2026,10,17,9)
            Companion.try_night_greeting(c);c.say.assert_not_called();self.assertFalse(c.night_pending)
        self.assertTrue(is_night(23));self.assertTrue(is_night(4));self.assertFalse(is_night(5))


if __name__=='__main__':unittest.main()
