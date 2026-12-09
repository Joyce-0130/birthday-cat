import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace, MethodType
from unittest.mock import MagicMock, patch
from catpet.task_dialogue import task_topic, TASK_LINES
from catpet.storage import Store
from catpet.app import Companion
from catpet.core import PetState, MealScheduler
from catpet.diary import cat_note


class KeywordTests(unittest.TestCase):
    def test_full_names_abbreviations_and_course_codes(self):
        samples={
            'engineering':('engineering','ENGINEERING','Engg','engr.','eng','ENGG1110','工程设计'),
            'physics':('physics','PHY','phys.','PHYS1012A','物理'),
            'math':('math','maths','mathematics','MATH101','数学','數學'),
            'computing':('computing','computer science','comp sci','compsci','COMP1021','CS50','CSE101','C.S.','計算機','电脑'),
            'python':('Python','PY','py3','python3.12','hello.py','Ｐｙｔｈｏｎ','完成Python作业'),
            'assignment':('assignment','assignments','assn','assgn','asg','asgn','asmt','assgmt','asgmt','asgnmt','assignmt','HW2','功课','作業'),
        }
        for topic,words in samples.items():
            for word in words:
                with self.subTest(word=word):self.assertEqual(task_topic(word),topic)

    def test_keywords_are_not_matched_inside_unrelated_words(self):
        for text in ('happy','copy','English essay','engagement','aftermath','physicsy','computerized','pyjama','assignmentless','landscapes','csgo','myenggword','pythonic'):
            with self.subTest(text=text):self.assertIsNone(task_topic(text))

    def test_subject_wins_over_assignment_and_title_wins_over_notes(self):
        self.assertEqual(task_topic('Assignment 3','PHYS101'), 'physics')
        self.assertEqual(task_topic('MATH homework','Python notes'), 'math')
        self.assertEqual(task_topic('提交报告','COMP1021 lab'), 'computing')
        self.assertEqual(task_topic('PY assn'), 'python')
        self.assertEqual(task_topic('Physics / math'), 'physics')
        self.assertIsNone(task_topic('买东西',''))


class TaskReactionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'cat.sqlite3';self.store=Store(self.path)
        self.c=SimpleNamespace(store=self.store,closing=False,onboarding_pending=False,celebration=None,
            pending_task_reactions=[],last_task_replies={},pending_busy_day=None,night_pending=False,
            state=PetState(last_interaction=time.monotonic()),meals=MealScheduler(),drag_in_progress=False,
            menu_open=False,bubble_deadline=0,bubble=MagicMock(),panel=MagicMock(),pet=MagicMock(),say=MagicMock(return_value=True))
        self.c.bubble.isVisible.return_value=False
        self.c.interact=lambda:self.c.state.interact(time.monotonic())
        for name in ('queue_task_reaction','try_task_reaction','completed_task'):
            setattr(self.c,name,MethodType(getattr(Companion,name),self.c))
        patch('catpet.app.datetime').start().now.return_value=datetime(2026,10,17,9)
        patch('catpet.storage.datetime').start().now.return_value=datetime(2026,10,17,9)
        patch('catpet.app.QApplication.activeModalWidget',return_value=None).start()
        patch('catpet.app.QApplication.activePopupWidget',return_value=None).start()
        self.roll = patch('catpet.app.random.random', return_value=1.0).start()

    def tearDown(self):
        patch.stopall();self.store.close();self.temp.cleanup()

    def test_save_and_completion_use_distinct_subject_lines_and_visuals(self):
        for topic in TASK_LINES:
            ident=self.store.save_task(topic)
            self.c.queue_task_reaction(ident,'saved')
            self.assertIn(self.c.say.call_args.args[0],TASK_LINES[topic]['saved'])
            self.assertEqual(self.c.state.visual(time.monotonic()),'reading')
            self.store.complete(ident,True);self.c.completed_task(ident)
            self.assertIn(self.c.say.call_args.args[0],TASK_LINES[topic]['completed'])
            self.assertEqual(self.c.state.visual(time.monotonic()),'happy')
        self.assertEqual(self.c.pet.celebrate_task.call_count,6)

    def test_same_topic_edit_is_quiet_and_new_subject_reacts(self):
        ident=self.store.save_task('PY assn');self.c.queue_task_reaction(ident,'saved')
        self.store.save_task('Python assignment 2',notes='new details',task_id=ident)
        self.c.queue_task_reaction(ident,'saved');self.c.say.assert_called_once()
        self.store.save_task('PHYS101',task_id=ident);self.c.queue_task_reaction(ident,'saved')
        self.assertEqual(self.c.say.call_count,2)
        self.assertIn(self.c.say.call_args.args[0],TASK_LINES['physics']['saved'])

    def test_saved_marker_survives_restart_and_reused_task_id_starts_clean(self):
        ident=self.store.save_task('PY');self.c.queue_task_reaction(ident,'saved')
        self.store.close();self.store=Store(self.path);self.c.store=self.store
        self.c.queue_task_reaction(ident,'saved');self.c.say.assert_called_once()
        self.store.delete(ident);new=self.store.save_task('PY')
        self.c.queue_task_reaction(new,'saved');self.assertEqual(self.c.say.call_count,2)

    def test_unknown_task_still_gets_completion_stars_without_keyword_speech(self):
        ident=self.store.save_task('买牛奶');self.c.queue_task_reaction(ident,'saved')
        self.store.complete(ident,True);self.c.completed_task(ident)
        self.c.say.assert_not_called();self.c.pet.celebrate_task.assert_called_once()

    def test_waits_for_bubble_without_consuming_marker_then_shows(self):
        ident=self.store.save_task('Python')
        self.c.bubble.isVisible.return_value=True;self.c.bubble_deadline=time.monotonic()+10
        self.c.queue_task_reaction(ident,'saved');self.c.say.assert_not_called()
        self.assertIsNone(self.store.task_reaction_seen(ident,'saved'))
        self.c.bubble.isVisible.return_value=False;self.c.try_task_reaction();self.c.say.assert_called_once()
        self.assertEqual(self.store.task_reaction_seen(ident,'saved'),'python')

    def test_deleted_edited_undone_and_expired_actions_are_not_spoken_late(self):
        for change in ('delete','edit','done','expired'):
            self.c.menu_open=True
            ident=self.store.save_task('math');self.c.queue_task_reaction(ident,'saved')
            if change=='delete':self.store.delete(ident)
            elif change=='edit':self.store.save_task('买东西',task_id=ident)
            elif change=='done':self.store.complete(ident,True)
            else:self.c.pending_task_reactions[0]['born']-=46
            self.c.menu_open=False;self.c.try_task_reaction()
            self.c.say.assert_not_called();self.assertEqual(self.c.pending_task_reactions,[])
        ident=self.store.save_task('PY');self.store.complete(ident,True);self.c.menu_open=True
        self.c.queue_task_reaction(ident,'completed');self.store.complete(ident,False)
        self.c.menu_open=False;self.c.try_task_reaction();self.c.say.assert_not_called()

    def test_completion_supersedes_waiting_save_for_same_task(self):
        self.c.menu_open=True;ident=self.store.save_task('PHY')
        self.c.queue_task_reaction(ident,'saved')
        self.store.complete(ident,True);self.c.completed_task(ident)
        self.assertEqual(len(self.c.pending_task_reactions),1)
        self.c.menu_open=False;self.c.try_task_reaction()
        self.c.say.assert_called_once();self.assertIn(self.c.say.call_args.args[0],TASK_LINES['physics']['completed'])

    def test_dialogue_cannot_interrupt_modal_menu_drag_sleep_adoption_or_birthday(self):
        ident=self.store.save_task('COMP')
        for field,value in (('menu_open',True),('drag_in_progress',True),('onboarding_pending',True),('celebration',object())):
            original=getattr(self.c,field);setattr(self.c,field,value)
            self.c.queue_task_reaction(ident,'saved');self.c.say.assert_not_called();setattr(self.c,field,original)
        self.c.state.asleep=True;self.c.try_task_reaction();self.c.say.assert_not_called();self.c.state.asleep=False
        with patch('catpet.app.QApplication.activeModalWidget',return_value=object()):self.c.try_task_reaction()
        with patch('catpet.app.QApplication.activePopupWidget',return_value=object()):self.c.try_task_reaction()
        self.c.say.assert_not_called()
        with patch('catpet.app.datetime') as clock:
            clock.now.return_value=datetime(2026,10,18,9);self.c.try_task_reaction()
        self.c.say.assert_not_called();self.c.try_task_reaction();self.c.say.assert_called_once()

    def test_deadline_and_meal_reminders_take_priority(self):
        due=self.store.save_task('到点',due='2026-10-17T08:00:00')
        ident=self.store.save_task('engg');self.c.queue_task_reaction(ident,'saved');self.c.say.assert_not_called()
        self.store.mark_notified([due])
        with patch('catpet.app.datetime') as clock:
            clock.now.return_value=datetime(2026,10,17,12,0);self.c.try_task_reaction();self.c.say.assert_not_called()
        self.store.set('meal_reminder_history',['2026-10-17@lunch'])
        self.c.try_task_reaction();self.c.say.assert_called_once()

    def test_failed_speech_can_retry_and_never_records_a_diary_quote(self):
        ident=self.store.save_task('PY');self.c.say.return_value=False
        self.c.queue_task_reaction(ident,'saved');self.assertIsNone(self.store.task_reaction_seen(ident,'saved'))
        self.c.say.return_value=True;self.c.try_task_reaction()
        line=self.c.say.call_args.args[0]
        self.assertNotIn(line,cat_note(self.store,'2026-10-17'))
        self.assertEqual(self.store.events('2026-10-17'),[])

    def test_subject_reply_does_not_repeat_the_same_line_consecutively(self):
        seen=[]
        for _ in range(6):
            ident=self.store.save_task('math');self.c.queue_task_reaction(ident,'saved')
            seen.append(self.c.say.call_args.args[0])
        self.assertTrue(all(a!=b for a,b in zip(seen,seen[1:])))

    def test_quick_burst_queue_is_bounded_and_prioritizes_latest_completion(self):
        self.c.menu_open=True
        ids=[self.store.save_task('assn') for _ in range(6)]
        for ident in ids:self.c.queue_task_reaction(ident,'saved')
        self.assertEqual(len(self.c.pending_task_reactions),3)
        self.assertEqual({r['id'] for r in self.c.pending_task_reactions},set(ids[-3:]))
        self.store.complete(ids[0],True);self.c.queue_task_reaction(ids[0],'completed')
        self.assertEqual(self.c.pending_task_reactions[0]['id'],ids[0])

    def test_aura_can_replace_any_completion_reply_but_keeps_stars(self):
        self.roll.return_value = .249
        for title in ('买牛奶', 'PY assn'):
            ident = self.store.save_task(title)
            self.store.complete(ident, True)
            self.c.completed_task(ident)
            self.assertEqual(self.c.say.call_args.args[0], 'aura！！')
            self.assertEqual(self.store.task_reaction_seen(ident, 'completed'), 'aura')
        self.assertEqual(self.c.say.call_count, 2)
        self.assertEqual(self.c.pet.celebrate_task.call_count, 2)
        self.assertNotIn('aura', cat_note(self.store, '2026-10-17'))

    def test_aura_does_not_roll_on_save_or_failed_completion_and_quiet_roll_is_kept(self):
        ident = self.store.save_task('买牛奶')
        self.c.queue_task_reaction(ident, 'saved')
        self.c.queue_task_reaction(ident, 'completed')
        self.roll.assert_not_called()
        self.roll.return_value = .25
        self.store.complete(ident, True)
        self.c.completed_task(ident)
        self.assertEqual(self.store.task_reaction_seen(ident, 'completed'), 'quiet')
        self.store.close(); self.store = Store(self.path); self.c.store = self.store
        self.roll.return_value = 0
        self.c.queue_task_reaction(ident, 'completed')
        self.roll.assert_called_once()
        self.c.say.assert_not_called()

    def test_queued_aura_rolls_once_and_obeys_reminder_priority(self):
        self.roll.return_value = 0
        ident = self.store.save_task('整理房间')
        self.store.complete(ident, True)
        due = self.store.save_task('到点', due='2026-10-17T08:00:00')
        self.c.completed_task(ident)
        self.c.queue_task_reaction(ident, 'completed')
        for _ in range(4): self.c.try_task_reaction()
        self.roll.assert_called_once(); self.c.say.assert_not_called()
        self.store.mark_notified([due]); self.c.try_task_reaction()
        self.c.say.assert_called_once_with('aura！！', 6.5)
        self.c.try_task_reaction(); self.c.say.assert_called_once()

    def test_aura_marker_survives_restart_but_undo_allows_new_completion(self):
        self.roll.return_value = 0
        ident = self.store.save_task('数学')
        self.store.complete(ident, True); self.c.completed_task(ident)
        self.store.close(); self.store = Store(self.path); self.c.store = self.store
        self.c.queue_task_reaction(ident, 'completed')
        self.roll.assert_called_once(); self.c.say.assert_called_once()
        self.store.complete(ident, False)
        self.store.complete(ident, True); self.c.completed_task(ident)
        self.assertEqual(self.c.say.call_count, 2)
        self.assertEqual(self.roll.call_count, 2)

    def test_deleted_undone_and_expired_aura_never_appears_later(self):
        self.roll.return_value = 0
        for change in ('delete', 'undo', 'expire'):
            ident = self.store.save_task('整理书架')
            self.store.complete(ident, True); self.c.menu_open = True
            self.c.completed_task(ident)
            if change == 'delete': self.store.delete(ident)
            elif change == 'undo': self.store.complete(ident, False)
            else: self.c.pending_task_reactions[0]['born'] -= 46
            self.c.menu_open = False; self.c.try_task_reaction()
            self.assertEqual(self.c.pending_task_reactions, [])
        self.c.say.assert_not_called()


if __name__=='__main__':unittest.main()
