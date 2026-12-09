import random
import sys
import time
from datetime import datetime, date
from pathlib import Path
from PySide6.QtCore import Qt, QObject, QEvent, QTimer, QPoint, QRect
from PySide6.QtGui import QIcon, QDesktopServices, QActionGroup
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QInputDialog, QWidget
from PySide6.QtCore import QUrl
from .core import PetState, HAPPY_TEXT, ANNOYED_TEXT, FEED_TEXT, MEAL_TEXT, MealScheduler, birthday_due
from .storage import Store, data_directory
from .weather import WeatherClient
from .panel import Panel
from .pet import Sprites, PetWidget, Bubble
from .celebration import Celebration
from .onboarding import Adoption
from .diary import ACCESSORIES, accessory_for_day, wear_birthday_hat
from .dialogue import BUSY_THRESHOLD, BUSY_LINES, busy_line
from .character import NIGHT_LINES, FEED_LINES, is_night
from .task_dialogue import TASK_LINES, task_topic

AURA_TEXT = "aura！！"
AURA_CHANCE = 0.25


class Companion(QObject):
    def __init__(self, app, asset_dir=None, data_dir=None, preview=False):
        super().__init__()
        self.app = app
        self.data_dir = Path(data_dir) if data_dir else data_directory()
        self.store = Store(self.data_dir / "cat.sqlite3")
        self.state = PetState(last_interaction=time.monotonic())
        self.meals = MealScheduler()
        self.client = WeatherClient(self)
        if asset_dir is None:
            asset_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "assets"
        self.sprites = Sprites(Path(asset_dir), self.store.get("cat_size", 170))
        self.pet = PetWidget(self.sprites)
        self.pet.wear(accessory_for_day(self.store, date.today()))
        self.panel = Panel(self.store, self.client)
        self.bubble = Bubble(); self.bubble_deadline = 0; self.bubble_action = False
        self.bubble_protected = False
        self.bubble_task = None
        self.direction = -1; self.walk_x = 0.0; self.last_frame = time.monotonic()
        self.last_day = date.today(); self.celebration = None; self.closing = False
        self.adoption = None
        self.onboarding_pending = not preview and not self.store.get("adoption_complete", False)
        self.pending_busy_day = None
        self.pending_task_reactions = []
        self.last_task_replies = {}
        self.night_pending = is_night(datetime.now().hour)
        if not self.onboarding_pending: self.store.cat_story(date.today().isoformat())
        self.reopen_after_celebration = False
        self.drag_in_progress = False; self.menu_open = False
        self.icon = QIcon(self.sprites.get("idle")); self.pet.setWindowIcon(self.icon); self.panel.setWindowIcon(self.icon)
        self.pet.tapped.connect(self.tap)
        self.pet.drag_started.connect(self.drag_start)
        self.pet.dropped.connect(self.drop)
        self.pet.context_requested.connect(self.context_menu)
        self.pet.moved.connect(self.place_bubble)
        self.panel.hide_requested.connect(self.close_panel)
        self.panel.edge_requested.connect(self.to_edge)
        self.panel.rename_requested.connect(self.rename_cat)
        self.panel.reading_changed.connect(self.set_reading)
        self.panel.changed.connect(self.changed)
        self.panel.task_completed.connect(self.completed_task)
        self.panel.task_saved.connect(lambda task_id: self.queue_task_reaction(task_id, "saved"))
        self.panel.journal_saved.connect(self.saved_journal)
        self.panel.schedule_considered.connect(self.check_busy_schedule)
        self.panel.concern.connect(self.weather_reaction)
        self.panel.weather_selected.connect(lambda _: self.interact())
        self.bubble.activated.connect(self.bubble_click)
        self.make_tray()
        self.update_name()
        self.app.installEventFilter(self)
        self.app.screenRemoved.connect(lambda _: QTimer.singleShot(100, self.ensure_on_screen))
        self.app.screenAdded.connect(self.connect_screen)
        for screen in self.app.screens(): self.connect_screen(screen)
        self.restore_position()
        if not self.onboarding_pending:
            self.pet.show()
            if self.state.mode == "center": self.show_panel()
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(33)
        self.reminder_timer = QTimer(self); self.reminder_timer.timeout.connect(self.check_reminders); self.reminder_timer.start(15000)
        self.calendar_timer = QTimer(self); self.calendar_timer.timeout.connect(self.check_date); self.calendar_timer.start(10000)
        self.dialogue_timer = QTimer(self); self.dialogue_timer.timeout.connect(self.dialogue_tick); self.dialogue_timer.start(500)
        if not preview:
            if self.onboarding_pending:
                QTimer.singleShot(0, self.start_adoption)
            else:
                QTimer.singleShot(1200, self.check_date)
                QTimer.singleShot(2000, self.check_reminders)

    def start_adoption(self):
        if self.closing or self.adoption: return
        self.onboarding_pending = True
        self.panel.hide(); self.pet.hide(); self.bubble.hide()
        self.adoption = Adoption(self.screen().availableGeometry(), self.sprites.get("idle"))
        self.adoption.finished.connect(self.finish_adoption)
        self.adoption.cancelled.connect(self.quit)
        self.adoption.show(); self.adoption.raise_(); self.adoption.activateWindow()

    def finish_adoption(self, name):
        self.store.set("cat_name", name)
        self.store.set("adoption_complete", True)
        self.store.remember_event("adopted", date.today().isoformat())
        self.store.cat_story(date.today().isoformat())
        self.onboarding_pending = False; self.adoption = None
        self.update_name(); self.interact()
        if not self.birthday(reopen=True):
            self.pet.show()
            if self.state.mode == "center": self.show_panel()
            QTimer.singleShot(750, self.check_reminders)

    def update_name(self):
        name = self.store.get("cat_name", "猫猫")
        self.pet.setWindowTitle(name)
        self.panel.update_pet_name(name)
        self.tray.setToolTip(name)

    def connect_screen(self, screen):
        screen.geometryChanged.connect(lambda _: self.ensure_on_screen())
        screen.availableGeometryChanged.connect(lambda _: self.ensure_on_screen())

    def screen(self):
        return self.app.screenAt(self.pet.geometry().center()) or self.app.primaryScreen()

    def edge_rect(self):
        # Always use the usable desktop, so the cat never covers the taskbar.
        # Older above_taskbar settings remain in storage but no longer alter this.
        return self.screen().availableGeometry()

    def interact(self):
        self.state.interact(time.monotonic())

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.Wheel, QEvent.Type.InputMethod):
            # The application filter only sees our own widgets, including date popups.
            if isinstance(obj, QWidget):
                self.interact()
        return False

    def restore_position(self):
        saved = self.store.get("position")
        if saved and saved.get("mode") in ("center", "edge"):
            self.pet.move(int(saved["x"]), int(saved["y"]))
            self.state.set_mode(saved["mode"], time.monotonic()); self.ensure_on_screen()
        else:
            rect = self.app.primaryScreen().availableGeometry()
            x = rect.center().x() - (self.pet.width()+self.panel.width()+18)//2
            y = rect.center().y() + 70
            self.pet.move(x, min(y, rect.bottom()-self.pet.height()-100))
            self.clamp_pet(rect)
        self.walk_x = float(self.pet.x())

    def clamp_pet(self, rect):
        x = min(max(self.pet.x(), rect.left()), max(rect.left(), rect.right()-self.pet.width()+1))
        y = min(max(self.pet.y(), rect.top()), max(rect.top(), rect.bottom()-self.pet.height()+1))
        self.pet.move(x,y)

    def ensure_on_screen(self):
        if self.closing: return
        if not any(s.geometry().intersects(self.pet.geometry()) for s in self.app.screens()):
            r = self.app.primaryScreen().availableGeometry(); self.pet.move(r.center()-self.pet.rect().center())
        if self.state.mode == "edge": self.snap_edge()
        else: self.clamp_pet(self.screen().availableGeometry())
        if self.panel.isVisible(): self.place_panel()

    def save_position(self):
        self.store.set("position", {"x":self.pet.x(), "y":self.pet.y(), "mode":self.state.mode})

    def snap_edge(self):
        r = self.edge_rect(); self.clamp_pet(r)
        self.pet.move(self.pet.x(), r.bottom()-self.pet.height()+1)
        self.walk_x = float(self.pet.x())

    def drag_start(self):
        self.drag_in_progress = True; self.interact(); self.panel.hide(); self.bubble.hide()
        self.state.reading = False

    def drop(self):
        self.drag_in_progress = False
        rect = self.edge_rect()
        # The feet, not the transparent top margin, determine docking.
        if self.pet.geometry().bottom() >= rect.bottom() - 58:
            self.state.set_mode("edge", time.monotonic()); self.panel.hide(); self.snap_edge()
        else:
            self.state.set_mode("center", time.monotonic()); self.clamp_pet(self.screen().availableGeometry()); self.show_panel()
        self.save_position()

    def to_edge(self):
        if self.onboarding_pending or self.celebration: return
        self.state.set_mode("edge", time.monotonic()); self.panel.hide(); self.bubble.hide(); self.snap_edge(); self.save_position()

    def to_center(self):
        rect = self.screen().availableGeometry()
        self.state.set_mode("center", time.monotonic())
        self.pet.move(rect.center().x()-(self.pet.width()+self.panel.width()+18)//2, rect.center().y()+40)
        self.clamp_pet(rect); self.show_panel(); self.save_position()

    def show_panel(self):
        if self.onboarding_pending:
            if self.adoption: self.adoption.raise_(); self.adoption.activateWindow()
            return
        if self.celebration:
            self.celebration.raise_()
            return
        if self.state.mode == "edge":
            self.to_center(); return
        self.interact(); self.place_panel(); self.panel.show(); self.panel.raise_(); self.panel.emit_reading()
        QTimer.singleShot(250, self.check_busy_schedule)

    def place_panel(self):
        r = self.screen().availableGeometry()
        self.panel.fit_to_screen(r)
        x = self.pet.geometry().right()+14
        if x+self.panel.width()>r.right(): x = self.pet.x()-self.panel.width()-14
        x = max(r.left(), min(x, r.right()-self.panel.width()+1))
        y = self.pet.geometry().bottom()-self.panel.height()+1
        y = max(r.top(), min(y, r.bottom()-self.panel.height()+1))
        self.panel.move(x,y)

    def manual_sleep(self):
        self.panel.hide(); self.bubble.hide(); self.state.asleep = True; self.state.reading = False

    def close_panel(self):
        self.panel.hide(); self.bubble.hide()
        self.state.reading = False; self.state.reaction_until = 0
        self.interact()

    def set_reading(self, value):
        self.state.reading = value and self.panel.isVisible()

    def tap(self):
        if self.onboarding_pending or self.celebration: return
        result = self.state.tap(time.monotonic())
        if self.state.mode == "center" and not self.panel.isVisible(): self.show_panel()
        if result == "annoyed":
            self.pet.flowers.clear()
            self.say(random.choice(ANNOYED_TEXT), 4)
        else:
            if self.state.tap_count <= 4 or random.random() < .75:
                self.pet.bloom()
            else:
                self.state.react("surprised", time.monotonic(), 1.3)
            if random.random() < .35: self.say(random.choice(HAPPY_TEXT), 2.4)

    def say(self, text, duration=5, actionable=False):
        if self.onboarding_pending or self.celebration: return False
        # A playful click/feed must not erase a reminder before it can be read.
        if not actionable and (self.bubble_action or getattr(self, "bubble_protected", False)) and self.bubble.isVisible() and time.monotonic() < self.bubble_deadline:
            return False
        self.bubble.set_text(text); self.bubble_action = actionable
        self.bubble_protected = False
        self.bubble_task = None
        self.bubble_deadline = time.monotonic()+duration
        self.place_bubble(); self.bubble.show(); self.bubble.raise_(); self.bubble.update()
        return True

    def place_bubble(self):
        r = self.screen().availableGeometry()
        _,_,sprite_y,_ = self.pet.frame()
        x = self.pet.x() + (self.pet.width()-self.bubble.width())//2
        y = self.pet.y()+sprite_y-self.bubble.height()-8
        self.bubble.move(max(r.left(), min(x,r.right()-self.bubble.width()+1)), max(r.top(),y))

    def bubble_click(self):
        if self.bubble_action:
            self.show_panel(); self.panel.tabs.setCurrentIndex(0); self.panel.task_stack.setCurrentIndex(0)
        else: self.tap()
        self.bubble.hide()

    def tick(self):
        now = time.monotonic(); dt = min(.1,now-self.last_frame); self.last_frame = now
        if self.drag_in_progress or self.menu_open or QApplication.activeModalWidget() or self.celebration or self.onboarding_pending:
            self.state.last_interaction = now
        elif self.state.tick(now):
            self.panel.hide(); self.bubble.hide()
        visual = self.state.visual(now)
        if visual == "walk" and not self.drag_in_progress and self.pet.press_pos is None and not self.menu_open and not self.celebration and not self.onboarding_pending:
            rect = self.edge_rect()
            self.walk_x += self.direction * 26 * dt
            left, right = rect.left(), max(rect.left(), rect.right()-self.pet.width()+1)
            if self.walk_x <= left: self.walk_x = float(left); self.direction = 1
            if self.walk_x >= right: self.walk_x = float(right); self.direction = -1
            self.pet.move(round(self.walk_x), rect.bottom()-self.pet.height()+1)
        if self.drag_in_progress: visual = "idle"
        self.pet.set_frame(visual, now, self.direction > 0)
        if self.bubble.isVisible():
            if now > self.bubble_deadline: self.bubble.hide()
            else: self.place_bubble()

    def changed(self):
        self.interact(); self.panel.notice.hide(); self.state.react("happy", time.monotonic(), 1)
        self.panel.journal.refresh()

    def check_busy_schedule(self, day=None):
        if self.closing: return
        today = date.today()
        if self.store.get("busy_dialogue_day") == today.isoformat():
            self.pending_busy_day = None
            return
        target = day or self.pending_busy_day or today.isoformat()
        if target < today.isoformat() or sum(self.store.busy_counts(target, today.isoformat())) < BUSY_THRESHOLD:
            # An unrelated quiet date must not erase an already queued response.
            if self.pending_busy_day == target: self.pending_busy_day = None
            self.try_busy_dialogue()
            return
        self.pending_busy_day = target
        self.try_busy_dialogue()

    def try_busy_dialogue(self):
        target = self.pending_busy_day
        if not target or self.closing or self.onboarding_pending or self.celebration: return
        if getattr(self, "pending_task_reactions", []): return
        if self.state.asleep or self.drag_in_progress or self.menu_open: return
        if QApplication.activeModalWidget() or QApplication.activePopupWidget(): return
        if self.bubble.isVisible() and time.monotonic() < self.bubble_deadline: return
        now = datetime.now()
        today = date.today()
        if birthday_due(today, self.store.get("birthday_year")): return
        if self.store.due_reminders(now): return
        history = self.store.get("meal_reminder_history", [])
        if self.meals.next_due(now, history): return
        scheduled, undated = self.store.busy_counts(target, today.isoformat())
        count = scheduled + undated
        if target < today.isoformat() or count < BUSY_THRESHOLD or self.store.get("busy_dialogue_day") == today.isoformat():
            self.pending_busy_day = None
            return
        text = busy_line(target, count, today, random.randrange(len(BUSY_LINES)), undated=undated)
        if self.say(text, 8):
            self.store.set("busy_dialogue_day", today.isoformat())
            self.bubble_protected = True
            self.pending_busy_day = None
            self.state.react("reading", time.monotonic(), 8)

    def dialogue_tick(self):
        if self.closing: return
        if self.pending_task_reactions: self.try_task_reaction()
        if self.pending_busy_day: self.try_busy_dialogue()
        if self.night_pending: self.try_night_greeting()

    def try_night_greeting(self):
        now = datetime.now()
        if not is_night(now.hour) or self.store.get("night_greeting_day") == now.date().isoformat():
            self.night_pending = False
            return
        if self.closing or self.onboarding_pending or self.celebration or self.state.asleep: return
        if self.drag_in_progress or self.menu_open or self.pending_busy_day or getattr(self, "pending_task_reactions", []): return
        if QApplication.activeModalWidget() or QApplication.activePopupWidget(): return
        if self.bubble.isVisible() and time.monotonic() < self.bubble_deadline: return
        if birthday_due(now.date(), self.store.get("birthday_year")) or self.store.due_reminders(now): return
        if self.meals.next_due(now, self.store.get("meal_reminder_history", [])): return
        if self.say(random.choice(NIGHT_LINES), 7):
            self.store.set("night_greeting_day", now.date().isoformat())
            self.night_pending = False

    def completed_task(self, task_id):
        self.interact()
        self.state.react("happy", time.monotonic(), 2.6)
        self.pet.celebrate_task()
        self.queue_task_reaction(task_id, "completed")

    def queue_task_reaction(self, task_id, phase):
        if self.closing or phase not in ("saved", "completed"): return
        task = self.store.task(task_id)
        if not task or bool(task["done"]) != (phase == "completed"): return
        topic = task_topic(task["title"], task["notes"])
        seen = self.store.task_reaction_seen(task_id, phase)
        if phase == "completed":
            if seen is not None: return
            # Roll once for a real completion, not on every queued retry.
            if any(r["id"] == task_id and r["phase"] == phase for r in self.pending_task_reactions):
                self.try_task_reaction()
                return
            if random.random() < AURA_CHANCE: topic = "aura"
            if not topic: self.store.mark_task_reaction(task_id, phase, "quiet")
        elif seen == topic:
            return
        # New actions supersede queued older actions on the same task.
        self.pending_task_reactions = [r for r in self.pending_task_reactions if r["id"] != task_id]
        if not topic: return
        # Completing the very task the cat is reading can replace its own save
        # comment immediately, keeping the completion stars and reply together.
        if phase == "completed" and getattr(self, "bubble_task", None) == (task_id, "saved"):
            self.bubble.hide()
        item = {"id": task_id, "phase": phase, "topic": topic, "born": time.monotonic()}
        self.pending_task_reactions.insert(0, item)
        # Bound bursts of quick saves; do not speak a long backlog minutes later.
        self.pending_task_reactions.sort(key=lambda r: r["phase"] != "completed")
        self.pending_task_reactions = self.pending_task_reactions[:3]
        self.try_task_reaction()

    def try_task_reaction(self):
        if self.closing: return
        while self.pending_task_reactions:
            item = self.pending_task_reactions[0]
            task = self.store.task(item["id"])
            valid = (task and time.monotonic()-item["born"] < 45
                     and bool(task["done"]) == (item["phase"] == "completed")
                     and (item["topic"] == "aura" or task_topic(task["title"], task["notes"]) == item["topic"])
                     and self.store.task_reaction_seen(item["id"], item["phase"]) != item["topic"])
            if valid: break
            self.pending_task_reactions.pop(0)
        else: return
        if self.onboarding_pending or self.celebration or self.state.asleep: return
        if self.drag_in_progress or self.menu_open: return
        if QApplication.activeModalWidget() or QApplication.activePopupWidget(): return
        if self.bubble.isVisible() and time.monotonic() < self.bubble_deadline: return
        now = datetime.now()
        if birthday_due(now.date(), self.store.get("birthday_year")): return
        if self.store.due_reminders(now) or self.meals.next_due(now, self.store.get("meal_reminder_history", [])): return
        key = (item["topic"], item["phase"])
        if item["topic"] == "aura":
            text = AURA_TEXT
        else:
            choices = TASK_LINES[item["topic"]][item["phase"]]
            # Avoid the very same line twice in a row for the same subject/phase.
            previous = self.last_task_replies.get(key)
            text = random.choice([line for line in choices if line != previous])
        if self.say(text, 6.5):
            self.bubble_protected = True
            self.last_task_replies[key] = text
            self.bubble_task = (item["id"], item["phase"])
            self.store.mark_task_reaction(item["id"], item["phase"], item["topic"])
            self.pending_task_reactions.pop(0)
            self.state.react("reading" if item["phase"] == "saved" else "happy", time.monotonic(), 6.5)

    def saved_journal(self, reply):
        self.interact()
        self.state.react("happy", time.monotonic(), 2)
        self.say(reply, 6)

    def open_journal(self):
        self.show_panel()
        self.panel.tabs.setCurrentWidget(self.panel.journal)

    def choose_accessory(self, key):
        if self.onboarding_pending or self.celebration or key not in ACCESSORIES: return
        if key == "birthday" and not self.store.get("birthday_hat_unlocked", False): return
        self.store.set("accessory", key)
        self.store.set("accessory_auto_day", None)
        self.pet.wear(key)
        self.interact()

    def refresh_accessories(self, menu):
        menu.clear()
        group = QActionGroup(menu); group.setExclusive(True)
        for key, title in ACCESSORIES.items():
            if key == "birthday" and not self.store.get("birthday_hat_unlocked", False): continue
            action = menu.addAction(title)
            action.setCheckable(True); action.setChecked(key == self.pet.accessory)
            group.addAction(action)
            action.triggered.connect(lambda checked=False, value=key: self.choose_accessory(value))
        old = getattr(menu, "choice_group", None)
        if old: old.deleteLater()
        menu.choice_group = group

    def feed_cat(self):
        if self.onboarding_pending or self.celebration or self.closing: return
        self.interact()
        self.state.tap_count = 0; self.state.last_tap = -100
        self.state.react("happy", time.monotonic(), 4)
        self.pet.snack()
        self.store.remember_event("fed")
        self.panel.journal.refresh()
        self.say(random.choice(FEED_TEXT + list(FEED_LINES)), 5)

    def check_reminders(self):
        if self.closing: return
        now = datetime.now()
        self.meals.observe(now, self.store.get("meal_reminder_history", []))
        if self.onboarding_pending or self.celebration: return
        if birthday_due(now.date(), self.store.get("birthday_year")):
            self.check_date()
            if self.celebration: return
        due = self.store.due_reminders(now)
        if not due:
            self.check_meal_reminder(now)
            self.check_busy_schedule()
            return
        text = "到时间啦：" + due[0]["title"][:55]
        if len(due)>1: text += f"（另有 {len(due)-1} 件）"
        self.panel.notice.setText(text); self.panel.notice.show()
        self.interact(); self.state.react("worried",time.monotonic(),10)
        self.say(text+"\n点击查看待办", 15, True)
        if self.tray.isVisible(): self.tray.showMessage(self.store.get("cat_name", "猫猫"), text, QSystemTrayIcon.MessageIcon.Information, 10000)
        self.store.mark_notified([t["id"] for t in due]); self.panel.refresh()

    def check_meal_reminder(self, now=None):
        if self.onboarding_pending or self.celebration or self.closing: return
        if self.drag_in_progress or self.menu_open or QApplication.activeModalWidget(): return
        if self.bubble.isVisible() and time.monotonic() < self.bubble_deadline: return
        now = now or datetime.now()
        history = self.store.get("meal_reminder_history", [])
        key = self.meals.next_due(now, history)
        if not key: return
        # Commit before presenting, preventing repeats after a restart.
        self.store.set("meal_reminder_history", (history + [key])[-128:])
        self.meals.mark_sent(key)
        text = random.choice(MEAL_TEXT[key.rsplit("@", 1)[1]])
        self.interact(); self.state.react("happy", time.monotonic(), 5)
        self.say(text, 10)
        if self.tray.isVisible():
            self.tray.showMessage(self.store.get("cat_name", "猫猫"), text.splitlines()[0], QSystemTrayIcon.MessageIcon.Information, 8000)

    def weather_reaction(self, message):
        self.interact()
        self.state.react("worried" if message else "happy",time.monotonic(),9 if message else 2)
        if message: self.say(message,8)

    def check_date(self):
        if self.onboarding_pending or self.celebration or self.closing: return
        today = date.today()
        if today != self.last_day:
            self.last_day = today; self.panel.refresh()
            self.store.cat_story(today.isoformat())
            self.pet.wear(accessory_for_day(self.store, today))
            self.panel.journal.refresh()
        if birthday_due(today, self.store.get("birthday_year")):
            self.birthday()
        elif self.store.maybe_cat_thought():
            self.panel.journal.refresh()

    def birthday(self, reopen=False):
        # Guard the entry point itself: onboarding and future callers cannot
        # accidentally bypass the date or the annual persisted celebration flag.
        if self.onboarding_pending or self.closing: return False
        today = date.today()
        if not birthday_due(today, self.store.get("birthday_year")): return False
        if self.celebration: self.celebration.raise_(); return True
        self.reopen_after_celebration = self.panel.isVisible() or reopen
        self.celebration_day = today
        self.panel.hide(); self.bubble.hide(); self.pet.hide()
        self.state.reading = False
        self.interact(); self.state.react("birthday",time.monotonic(),14)
        self.celebration = Celebration(self.screen().availableGeometry(), self.sprites.get("birthday"),
                                       self.birthday_closed)
        self.celebration.show(); self.celebration.raise_(); self.celebration.activateWindow()
        self.store.set("birthday_year", today.year)
        return True

    def birthday_closed(self):
        self.celebration = None; self.interact(); self.state.reaction_until = 0
        if self.closing: return
        if getattr(self, "celebration_day", None) == date.today() and wear_birthday_hat(self.store, date.today()):
            self.pet.wear("birthday")
        self.celebration_day = None
        self.pet.show()
        if self.reopen_after_celebration: self.show_panel()
        self.reopen_after_celebration = False
        QTimer.singleShot(750, self.check_reminders)

    def make_tray(self):
        self.tray = QSystemTrayIcon(self.icon,self)
        self.tray.setToolTip(self.store.get("cat_name", "猫猫"))
        self.tray_menu = self.build_menu(); self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(lambda reason: self.show_panel() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.tray.messageClicked.connect(self.show_panel)
        self.tray.show()

    def build_menu(self):
        menu = QMenu(); menu.setStyleSheet("QMenu {background:#f5faff; color:#365974; padding:8px;} QMenu::item {padding:7px 18px;} QMenu::item:selected {background:#dcecf7;}")
        menu.addAction("打开日程表", self.show_panel)
        menu.addAction("喂食", self.feed_cat)
        accessories = menu.addMenu("小饰品")
        self.refresh_accessories(accessories)
        accessories.aboutToShow.connect(lambda: self.refresh_accessories(accessories))
        menu.addAction("现在睡一会儿", self.manual_sleep)
        menu.addSeparator()
        size_menu = menu.addMenu("猫猫大小")
        for name, size in (("小小只",135),("刚刚好",170),("大一点",205)):
            size_menu.addAction(name, lambda checked=False, s=size: self.resize_pet(s))
        menu.addSeparator()
        menu.addAction("打开本机数据文件夹",lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.data_dir))))
        menu.addAction("退出猫猫",self.quit)
        menu.aboutToShow.connect(self.menu_started)
        menu.aboutToHide.connect(self.menu_ended)
        return menu

    def menu_started(self): self.menu_open = True; self.interact()
    def menu_ended(self): self.menu_open = False; self.interact()

    def context_menu(self, pos):
        menu = self.build_menu(); menu.exec(pos); menu.deleteLater()

    def resize_pet(self,size):
        feet = self.pet.geometry().bottom()
        self.pet.set_size(size); self.pet.move(self.pet.x(), feet-self.pet.height()+1)
        self.store.set("cat_size",size); self.ensure_on_screen(); self.save_position()

    def rename_cat(self):
        if self.onboarding_pending or self.celebration: return
        dialog = QInputDialog(self.panel if self.panel.isVisible() else self.pet)
        dialog.setWindowTitle("给猫猫改名"); dialog.setLabelText("名字")
        dialog.setTextValue(self.store.get("cat_name", "猫猫"))
        dialog.setOkButtonText("保存"); dialog.setCancelButtonText("取消")
        dialog.setStyleSheet("QWidget {font-family:'Microsoft YaHei UI';color:#365974;} QDialog {background:#f5faff;} QLineEdit {padding:7px;min-height:24px;}")
        from PySide6.QtWidgets import QLineEdit, QPushButton
        editor = dialog.findChild(QLineEdit)
        if editor: editor.setMaxLength(20)
        def validate(text):
            for b in dialog.findChildren(QPushButton):
                if b.text()=="保存": b.setEnabled(bool(text.strip()))
        dialog.textValueChanged.connect(validate)
        validate(dialog.textValue())
        if dialog.exec() and dialog.textValue().strip():
            self.store.set("cat_name",dialog.textValue().strip()); self.update_name()
        self.interact(); dialog.deleteLater()

    def quit(self):
        if self.closing: return
        self.save_position(); self.closing = True
        self.timer.stop(); self.reminder_timer.stop(); self.calendar_timer.stop(); self.dialogue_timer.stop()
        self.tray.hide(); self.panel.hide(); self.pet.hide(); self.bubble.hide()
        if self.celebration: self.celebration.close()
        if self.adoption: self.adoption.close()
        self.store.close(); self.app.quit()
