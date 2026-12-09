import sqlite3
import tempfile
import time
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace, MethodType
from unittest.mock import MagicMock, patch
from catpet.storage import Store
from catpet.diary import cat_note, cat_timeline, REPLIES
from catpet.dialogue import busy_line
from catpet.app import Companion
from catpet.core import PetState, MealScheduler


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)/'cat.sqlite3'
        self.store = Store(self.path)
        self.day='2026-10-17'

    def tearDown(self):
        self.store.close(); self.temp.cleanup()

    def test_sorted_by_event_time_even_if_inserted_out_of_order(self):
        self.store.cat_story(self.day, at=datetime(2026,10,17,18))
        self.store.remember_event('task', at=datetime(2026,10,17,17), ref='2')
        self.store.remember_event('fed', at=datetime(2026,10,17,9), ref='first')
        self.store.remember_event('fed', at=datetime(2026,10,17,19), ref='second')
        with patch('catpet.storage.datetime') as clock:
            clock.now.return_value=datetime(2026,10,17,12,30)
            self.store.save_entry('PRIVATE', 'happy')
        items=cat_timeline(self.store,self.day)
        self.assertEqual([i['kind'] for i in items], ['fed','story'])
        note=cat_note(self.store,self.day)
        self.assertLess(note.index('09:00'),note.index('18:00'))
        self.assertNotIn('19:00',note)
        self.assertNotIn(REPLIES['happy'],note)
        self.assertNotIn('PRIVATE',note)
        self.store.close();self.store=Store(self.path)
        self.assertEqual(cat_timeline(self.store,self.day),items)

    def test_private_moods_keep_original_times_without_becoming_cat_diary_entries(self):
        with patch('catpet.storage.datetime') as clock:
            clock.now.return_value=datetime(2026,10,17,8)
            first=self.store.save_entry('', 'tired')
            clock.now.return_value=datetime(2026,10,17,18)
            self.store.save_entry('', 'happy')
            clock.now.return_value=datetime(2026,10,17,22)
            self.store.save_entry('', 'calm', first)
        items=self.store.entries(self.day)
        self.assertEqual([i['created'][11:16] for i in items], ['18:00','08:00'])
        self.assertEqual(items[1]['mood'], 'calm')
        self.assertFalse(any(i['kind']=='mood' for i in cat_timeline(self.store,self.day)))
        self.store.delete_entry(first)
        self.assertNotIn(REPLIES['calm'],cat_note(self.store,self.day))

    def test_completion_records_time_not_task_deadline(self):
        task=self.store.save_task('测试',due='2026-10-17T22:00:00')
        with patch('catpet.storage.datetime') as clock:
            clock.now.return_value=datetime(2026,10,17,10,15,4,3)
            self.store.complete(task,True)
        event=self.store.events(self.day)[0]
        self.assertEqual(event['occurred_at'],'2026-10-17T10:15:04.000003')

    def test_dates_are_oldest_first_and_old_story_time_is_not_fabricated(self):
        for day in ('2026-10-17','2026-10-15','2026-10-16'):self.store.cat_story(day)
        self.assertEqual(self.store.cat_dates(), ['2026-10-15','2026-10-16','2026-10-17'])
        self.assertIsNone(self.store.cat_story_time('2026-10-15'))

    def test_v4_migration_preserves_content_and_marks_unknown_times(self):
        self.store.close()
        self.path=Path(self.temp.name)/'v4.sqlite3'
        db=sqlite3.connect(self.path)
        db.executescript('''CREATE TABLE cat_days(day TEXT PRIMARY KEY,story TEXT NOT NULL);
          CREATE TABLE daily_events(day TEXT NOT NULL,kind TEXT NOT NULL,ref TEXT NOT NULL DEFAULT '',PRIMARY KEY(day,kind,ref));
          INSERT INTO cat_days VALUES('2026-10-17','原来的小故事');
          INSERT INTO daily_events VALUES('2026-10-17','fed','');''')
        db.close();self.store=Store(self.path)
        self.assertEqual(self.store.cat_story(self.day),'原来的小故事')
        self.assertIsNone(self.store.cat_story_time(self.day))
        self.assertIsNone(self.store.events(self.day)[0]['occurred_at'])
        note=cat_note(self.store,self.day)
        self.assertIn('此前记录 · 未记录时间',note)
        self.assertNotIn('00:00',note)
        self.store.remember_event('fed',ref='new',at=datetime(2026,10,17,19))
        self.assertNotIn('19:00',cat_note(self.store,self.day))
        self.assertEqual(len(self.store.events(self.day)),2)


class BusyDialogueTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'cat.sqlite3';self.store=Store(self.path)
        self.day='2026-10-17'
        self.c=SimpleNamespace(store=self.store,closing=False,onboarding_pending=False,celebration=None,
            pending_busy_day=None,state=PetState(last_interaction=time.monotonic()),meals=MealScheduler(),
            drag_in_progress=False,menu_open=False,bubble_deadline=0,bubble=MagicMock(),panel=MagicMock(),say=MagicMock(return_value=True))
        self.c.bubble.isVisible.return_value=False
        for method in ('check_busy_schedule','try_busy_dialogue'):
            setattr(self.c,method,MethodType(getattr(Companion,method),self.c))
        self.clock=patch('catpet.app.date').start();self.clock.today.return_value=date(2026,10,17)
        self.wallclock=patch('catpet.app.datetime').start();self.wallclock.now.return_value=datetime(2026,10,17,9)
        patch('catpet.storage.datetime').start().now.return_value=datetime(2026,10,17,9)
        patch('catpet.app.QApplication.activeModalWidget',return_value=None).start()
        patch('catpet.app.QApplication.activePopupWidget',return_value=None).start()

    def tearDown(self):
        patch.stopall();self.store.close();self.temp.cleanup()

    def tasks(self,count,day=None):
        return [self.store.save_task(f'任务 {i}',due=f'{day or self.day}T23:59:00') for i in range(count)]

    def test_threshold_counts_unfinished_tasks_on_the_same_deadline_date(self):
        ids=self.tasks(4)
        self.tasks(8,'2026-10-18')
        for _ in range(5):
            old=self.store.save_task('旧的无日期待办')
            with self.store.db:self.store.db.execute("UPDATE tasks SET created='2026-10-16T09:00:00' WHERE id=?",(old,))
        self.c.check_busy_schedule(self.day);self.c.say.assert_not_called()
        fifth=self.tasks(1)[0];self.store.complete(fifth,True)
        self.c.check_busy_schedule(self.day);self.c.say.assert_not_called()
        self.store.complete(fifth,False)
        self.c.check_busy_schedule(self.day)
        self.c.say.assert_called_once()
        text=self.c.say.call_args.args[0]
        self.assertIn('今天',text);self.assertIn('5',text)
        self.assertEqual(self.store.get('busy_dialogue_day'),self.day)
        self.assertNotIn(text,cat_note(self.store,self.day))

    def test_five_undated_tasks_created_today_trigger_without_inventing_a_deadline(self):
        for _ in range(4):self.store.save_task('没有日期')
        self.c.check_busy_schedule();self.c.say.assert_not_called()
        self.store.save_task('第五件')
        self.c.check_busy_schedule();self.c.say.assert_called_once()
        text=self.c.say.call_args.args[0]
        self.assertIn('5',text);self.assertNotIn('到期',text)
        self.assertIsNone(self.store.tasks()[0]['due'])
        self.assertEqual(self.store.events(self.day),[])

    def test_mixed_today_schedule_and_undated_tasks_count_once_but_future_days_do_not(self):
        self.tasks(3)
        for _ in range(2):self.store.save_task('没有日期')
        self.tasks(4,'2026-10-20')
        self.c.check_busy_schedule('2026-10-20');self.c.say.assert_not_called()
        self.c.check_busy_schedule(self.day)
        self.c.say.assert_called_once();self.assertIn('5',self.c.say.call_args.args[0])

    def test_unrelated_quiet_date_does_not_cancel_queued_busy_day(self):
        self.tasks(5,'2026-10-20');self.c.menu_open=True
        self.c.check_busy_schedule('2026-10-20')
        self.c.check_busy_schedule(self.day)
        self.assertEqual(self.c.pending_busy_day,'2026-10-20')
        self.c.menu_open=False;self.c.try_busy_dialogue()
        self.c.say.assert_called_once();self.assertIn('10 月 20 日',self.c.say.call_args.args[0])

    def test_playful_click_does_not_replace_busy_dialogue_but_deadline_can(self):
        self.tasks(5);self.c.check_busy_schedule()
        self.c.bubble_action=False;self.c.bubble.isVisible.return_value=True
        self.c.bubble_deadline=time.monotonic()+8
        self.c.place_bubble=MagicMock()
        self.assertFalse(Companion.say(self.c,'(=^.^=)'))
        self.c.bubble.set_text.assert_not_called()
        self.assertTrue(Companion.say(self.c,'截止提醒',15,True))
        self.c.bubble.set_text.assert_called_once_with('截止提醒')

    def test_once_per_local_day_across_restarts_and_multiple_busy_dates(self):
        self.tasks(5);self.tasks(5,'2026-10-18')
        self.c.check_busy_schedule(self.day);self.c.check_busy_schedule('2026-10-18')
        self.store.close();self.store=Store(self.path);self.c.store=self.store
        self.c.check_busy_schedule(self.day)
        self.c.say.assert_called_once()
        self.clock.today.return_value=date(2026,10,18)
        self.wallclock.now.return_value=datetime(2026,10,18,9)
        self.store.set('birthday_year',2026)
        self.store.mark_notified([t['id'] for t in self.store.tasks(self.day)])
        self.c.check_busy_schedule('2026-10-18')
        self.assertEqual(self.c.say.call_count,2)

    def test_other_bubbles_and_actual_deadline_reminders_take_priority(self):
        self.tasks(5)
        self.c.bubble.isVisible.return_value=True;self.c.bubble_deadline=time.monotonic()+10
        self.c.check_busy_schedule(self.day)
        self.c.say.assert_not_called();self.assertIsNone(self.store.get('busy_dialogue_day'))
        self.c.bubble.isVisible.return_value=False
        overdue=self.store.save_task('到点提醒',due='2026-10-17T08:00:00')
        self.c.try_busy_dialogue();self.c.say.assert_not_called()
        self.store.mark_notified([overdue]);self.c.try_busy_dialogue();self.c.say.assert_called_once()

    def test_sleep_adoption_celebration_menu_and_modal_do_not_get_interrupted(self):
        self.tasks(5)
        for field,blocked in (('onboarding_pending',True),('celebration',object()),('menu_open',True),('drag_in_progress',True)):
            original=getattr(self.c,field);setattr(self.c,field,blocked)
            self.c.check_busy_schedule(self.day);self.c.say.assert_not_called();setattr(self.c,field,original)
        self.c.state.asleep=True;self.c.check_busy_schedule(self.day);self.c.say.assert_not_called()
        self.c.state.asleep=False
        with patch('catpet.app.QApplication.activeModalWidget',return_value=object()):self.c.try_busy_dialogue()
        self.c.say.assert_not_called()
        with patch('catpet.app.QApplication.activePopupWidget',return_value=object()):self.c.try_busy_dialogue()
        self.c.say.assert_not_called()
        self.c.try_busy_dialogue();self.c.say.assert_called_once()

    def test_queued_dialogue_rechecks_task_count_before_display(self):
        ids=self.tasks(5)
        self.c.menu_open=True;self.c.check_busy_schedule(self.day)
        self.store.complete(ids[0],True);self.c.menu_open=False;self.c.try_busy_dialogue()
        self.c.say.assert_not_called();self.assertIsNone(self.c.pending_busy_day)

    def test_failed_display_does_not_consume_daily_dialogue(self):
        self.tasks(5);self.c.say.return_value=False
        self.c.check_busy_schedule(self.day)
        self.assertIsNone(self.store.get('busy_dialogue_day'))
        self.assertFalse(any(e['kind']=='busy' for e in self.store.events(self.day)))

    def test_birthday_and_meal_reminders_precede_playful_dialogue(self):
        self.tasks(5,'2026-10-18')
        self.clock.today.return_value=date(2026,10,18)
        self.wallclock.now.return_value=datetime(2026,10,18,9)
        self.c.check_busy_schedule('2026-10-18');self.c.say.assert_not_called()
        self.store.set('birthday_year',2026)
        self.wallclock.now.return_value=datetime(2026,10,18,12,0,15)
        self.c.try_busy_dialogue();self.c.say.assert_not_called()
        self.store.set('meal_reminder_history',['2026-10-18@lunch'])
        self.c.try_busy_dialogue();self.c.say.assert_called_once()

    def test_date_wording_does_not_mislabel_a_future_schedule_as_today(self):
        self.assertIn('明天',busy_line('2026-10-18',5,date(2026,10,17)))
        self.assertIn('10 月 20 日',busy_line('2026-10-20',5,date(2026,10,17)))
        self.assertIn('2027 年',busy_line('2027-01-01',5,date(2026,10,17)))
        self.tasks(5,'2026-10-16');self.c.check_busy_schedule('2026-10-16');self.c.say.assert_not_called()


if __name__=='__main__':unittest.main()
