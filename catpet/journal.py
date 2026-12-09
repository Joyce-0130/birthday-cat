from datetime import date
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget, QComboBox, QPlainTextEdit, QFrame, QMessageBox, QLayout
from .panel import label, button, scroll_page, ChoiceBox
from .diary import MOODS, REPLIES, cat_note


class Journal(QWidget):
    saved = Signal(str)
    reading_changed = Signal()

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.edit_id = None
        self.loading = True
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(7)
        tabs = QHBoxLayout()
        self.mine_button = button("我的随记", self.show_mine)
        self.cat_button = button("猫猫手记", lambda: self.show_cat())
        self.mine_button.setCheckable(True); self.cat_button.setCheckable(True)
        tabs.addWidget(self.mine_button); tabs.addWidget(self.cat_button)
        root.addLayout(tabs)
        self.stack = QStackedWidget(); root.addWidget(self.stack, 1)
        self.stack.currentChanged.connect(lambda _: self.reading_changed.emit())

        mine = QWidget(); v = QVBoxLayout(mine); v.setContentsMargins(0, 0, 0, 0)
        self.new_button = button("+ 写一笔", self.new_entry, "primary")
        v.addWidget(self.new_button)
        self.history_content = QWidget()
        self.history = scroll_page(self.history_content); v.addWidget(self.history)
        self.stack.addWidget(mine)

        form = QWidget(); f = QVBoxLayout(form); f.setContentsMargins(0, 0, 5, 0)
        f.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.heading = label("", "muted"); f.addWidget(self.heading)
        self.mood = ChoiceBox()
        for key, text in MOODS.items(): self.mood.addItem(text, key)
        self.mood.setAccessibleName("这篇随记的心情")
        f.addWidget(self.mood)
        self.body = QPlainTextEdit(); self.body.setPlaceholderText("想记下的事")
        self.body.setMinimumHeight(116); self.body.setMaximumHeight(150)
        f.addWidget(self.body)
        self.error = label("", "status", True); self.error.hide(); f.addWidget(self.error)
        actions = QHBoxLayout()
        self.save_button = button("保存", self.save, "primary")
        actions.addWidget(self.save_button); actions.addWidget(button("返回", self.show_mine))
        f.addLayout(actions)
        self.delete_button = button("删除这篇", self.delete, "danger"); f.addWidget(self.delete_button)
        f.addStretch()
        self.form_scroll = scroll_page(form); self.stack.addWidget(self.form_scroll)
        self.mood.currentIndexChanged.connect(self.save_draft)
        self.body.textChanged.connect(self.save_draft)

        cat = QWidget(); cv = QVBoxLayout(cat); cv.setContentsMargins(0, 0, 0, 0)
        self.days = ChoiceBox(); self.days.setAccessibleName("猫猫手记日期"); cv.addWidget(self.days)
        cat_content = QWidget(); cl = QVBoxLayout(cat_content); cl.setContentsMargins(10, 8, 10, 8)
        cl.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.cat_text = label("", None, True); cl.addWidget(self.cat_text); cl.addStretch()
        self.cat_scroll = scroll_page(cat_content); cv.addWidget(self.cat_scroll)
        self.stack.addWidget(cat)
        self.days.currentIndexChanged.connect(self.refresh_cat_text)
        self.loading = False
        self.show_mine()

    def draft_key(self, entry_id=None):
        return f"journal_draft:{entry_id if entry_id is not None else 'new'}"

    def save_draft(self, *_):
        if self.loading: return
        self.store.set(self.draft_key(self.edit_id), {"mood": self.mood.currentData(), "body": self.body.toPlainText()})

    def show_mine(self):
        self.refresh_history()
        self.stack.setCurrentIndex(0)
        self.mine_button.setChecked(True); self.cat_button.setChecked(False)

    def refresh_history(self):
        content = QWidget(); v = QVBoxLayout(content); v.setContentsMargins(0, 2, 5, 0); v.setSpacing(7)
        v.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        entries = self.store.entries()
        if not entries: v.addWidget(label("空白也没关系。想写的时候再来。", "muted", True))
        for entry in entries:
            frame = QFrame(); frame.setObjectName("task"); box = QVBoxLayout(frame)
            top = QHBoxLayout()
            heading = entry["created"][:16].replace("T", "  ")
            top.addWidget(label(heading, "muted")); top.addStretch()
            top.addWidget(button("打开", lambda checked=False, item=entry: self.edit(item), "quiet"))
            box.addLayout(top)
            if entry["mood"]: box.addWidget(label(MOODS.get(entry["mood"], "")))
            if entry["body"]:
                text = entry["body"]
                box.addWidget(label(text[:90] + ("…" if len(text)>90 else ""), None, True))
            v.addWidget(frame)
        v.addStretch()
        old = self.history.takeWidget()
        if old: old.deleteLater()
        self.history.setWidget(content)
        draft = self.store.get(self.draft_key(), {})
        self.new_button.setText("继续写" if draft.get("body") or draft.get("mood") else "+ 写一笔")

    def new_entry(self):
        self.edit({"id": None, "mood": "", "body": "", "created": date.today().isoformat()})

    def edit(self, entry):
        self.loading = True
        self.edit_id = entry["id"]
        draft = self.store.get(self.draft_key(self.edit_id), {}) or entry
        self.mood.setCurrentIndex(max(0, self.mood.findData(draft.get("mood", ""))))
        self.body.setPlainText(draft.get("body", ""))
        self.heading.setText(entry["created"][:10])
        self.delete_button.setVisible(self.edit_id is not None)
        self.error.hide()
        self.stack.setCurrentIndex(1)
        self.mine_button.setChecked(True); self.cat_button.setChecked(False)
        self.form_scroll.verticalScrollBar().setValue(0)
        self.loading = False
        self.body.setFocus()

    def save(self):
        try:
            self.store.save_entry(self.body.toPlainText(), self.mood.currentData(), self.edit_id)
        except ValueError as exc:
            self.error.setText(str(exc)); self.error.show(); return
        self.store.set(self.draft_key(self.edit_id), {})
        self.saved.emit(REPLIES[self.mood.currentData()])
        self.show_mine()

    def delete(self):
        if self.edit_id is None: return
        answer = QMessageBox.question(self, "删除随记", "删除这篇随记？", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.store.delete_entry(self.edit_id)
            self.show_mine()

    def show_cat(self, reset_scroll=True, new_thought=True):
        today = date.today().isoformat()
        self.store.cat_story(today)
        if new_thought: self.store.maybe_cat_thought(on_open=True)
        old = self.days.currentData()
        self.days.blockSignals(True); self.days.clear()
        for day in self.store.cat_dates():
            self.days.addItem(day + (" · 今天" if day == today else ""), day)
        index = self.days.findData(old)
        if index < 0: index = self.days.findData(today)
        self.days.setCurrentIndex(max(0, index)); self.days.blockSignals(False)
        self.refresh_cat_text(reset_scroll=reset_scroll)
        self.stack.setCurrentIndex(2)
        self.mine_button.setChecked(False); self.cat_button.setChecked(True)

    def refresh_cat_text(self, *_, reset_scroll=True):
        if self.days.currentData():
            previous = self.cat_scroll.verticalScrollBar().value()
            self.cat_text.setText(cat_note(self.store, self.days.currentData()))
            self.cat_scroll.verticalScrollBar().setValue(0 if reset_scroll else previous)

    def refresh(self):
        # Do not touch a partially written entry during timer/date refreshes.
        if self.stack.currentIndex() == 2: self.show_cat(reset_scroll=False, new_thought=False)
        elif self.stack.currentIndex() == 0: self.refresh_history()
