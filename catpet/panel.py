from datetime import datetime
from PySide6.QtCore import Qt, Signal, QDate, QDateTime
from PySide6.QtGui import QColor, QTextCharFormat, QFont
from PySide6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTabWidget,
    QStackedWidget, QLineEdit, QPlainTextEdit, QDateTimeEdit, QCheckBox,
    QScrollArea, QCalendarWidget, QComboBox, QMessageBox,
)
from .core import weather_label, weather_concern

STYLE = """
QWidget { font-family: 'Microsoft YaHei UI', 'Segoe UI'; font-size: 13px; color: #514751; }
QFrame#shell { background: #fffaf4; border: 1px solid #d9cbdc; border-radius: 20px; }
QLabel { background: transparent; }
QLabel#eyebrow { color: #9c8299; font-size: 10px; font-weight: bold; letter-spacing: 2px; }
QLabel#title { font-size: 23px; font-weight: bold; color: #54435d; }
QLabel#muted { color: #91858e; font-size: 12px; }
QLabel#status { background: #f1eaf5; color: #745d83; border-radius: 10px; padding: 10px; }
QPushButton { background: #f1e9ed; border: none; border-radius: 10px; padding: 9px 13px; }
QPushButton:hover { background: #e8dbe7; }
QPushButton:pressed { background: #d6c5dc; }
QPushButton:disabled { color: #b6aeb4; background: #f2eeeb; }
QPushButton#primary { background: #877096; color: white; font-weight: bold; }
QPushButton#primary:hover { background: #715983; }
QPushButton#danger { color: #ad5262; background: #fae9e9; }
QPushButton#quiet { background: transparent; color: #9b869c; padding: 5px; }
QTabWidget::pane { border: none; }
QTabBar::tab { background: #f2ecef; color: #9b899b; padding: 10px 24px; margin: 6px 4px 12px 0; border-radius: 10px; }
QTabBar::tab:selected { background: #e9dfee; color: #685174; font-weight: bold; }
QLineEdit, QPlainTextEdit, QDateTimeEdit, QComboBox { background: white; border: 1px solid #e0d5df; border-radius: 9px; padding: 8px; selection-background-color: #b4a1c2; }
QLineEdit:focus, QPlainTextEdit:focus, QDateTimeEdit:focus { border: 1px solid #a58bb2; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 7px; }
QScrollBar::handle:vertical { background: #d5c6d7; border-radius: 3px; min-height: 25px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QFrame#task { background: #ffffff; border: 1px solid #eee4e9; border-radius: 12px; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; }
QCalendarWidget { background: white; border-radius: 12px; }
QCalendarWidget QWidget#qt_calendar_navigationbar { background: #eee5f1; }
QCalendarWidget QToolButton { color: #64516e; background: #eee5f1; border-radius: 5px; padding: 5px; }
QCalendarWidget QAbstractItemView { selection-background-color: #b09abc; selection-color: white; font-size: 12px; }
"""


def label(text, object_name=None, wrap=False):
    w = QLabel(text)
    if object_name: w.setObjectName(object_name)
    w.setWordWrap(wrap)
    w.setTextFormat(Qt.TextFormat.PlainText)
    return w


def button(text, slot, kind=None):
    w = QPushButton(text)
    if kind: w.setObjectName(kind)
    w.setCursor(Qt.CursorShape.PointingHandCursor)
    w.clicked.connect(slot)
    return w


class Panel(QWidget):
    hide_requested = Signal()
    edge_requested = Signal()
    birthday_requested = Signal()
    changed = Signal()
    reading_changed = Signal(bool)
    concern = Signal(str)
    weather_selected = Signal(dict)

    def __init__(self, store, client):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("猫猫的小日子")
        self.setFixedSize(422, 590)
        self.setStyleSheet(STYLE)
        self.store, self.client = store, client
        self.edit_id = None
        self.marked_dates = set()
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        shell = QFrame(); shell.setObjectName("shell"); root.addWidget(shell)
        layout = QVBoxLayout(shell); layout.setContentsMargins(21, 19, 21, 16); layout.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(label("BIRTHDAY CAT  /  10.18", "eyebrow")); top.addStretch()
        top.addWidget(button("—", self.hide_requested.emit, "quiet"))
        layout.addLayout(top)
        layout.addWidget(label("猫猫的小日子", "title"))
        self.subtitle = label("把重要的事，交给我一起记住。", "muted")
        layout.addWidget(self.subtitle)
        self.notice = label("", "status", True); self.notice.hide(); layout.addWidget(self.notice)
        self.tabs = QTabWidget(); layout.addWidget(self.tabs, 1)
        self.make_tasks(); self.make_calendar(); self.make_weather()
        self.tabs.currentChanged.connect(self.on_tab)
        footer = QHBoxLayout()
        footer.addWidget(button("去底边散步", self.edge_requested.emit, "quiet")); footer.addStretch()
        footer.addWidget(button("生日预览", self.birthday_requested.emit, "quiet"))
        layout.addLayout(footer)
        hint = label("拖动猫猫换位置 · 右键还有更多选项", "muted")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter); layout.addWidget(hint)
        client.locations.connect(self.on_locations)
        client.forecast.connect(self.on_forecast)
        client.failed.connect(self.weather_error)
        self.refresh()

    def make_tasks(self):
        self.task_stack = QStackedWidget()
        self.tabs.addTab(self.task_stack, "待办")
        page = QWidget(); v = QVBoxLayout(page); v.setContentsMargins(0, 0, 0, 0)
        h = QHBoxLayout(); self.count_label = label("", "muted"); h.addWidget(self.count_label); h.addStretch()
        h.addWidget(button("＋ 新待办", self.new_task, "primary")); v.addLayout(h)
        self.task_scroll = QScrollArea(); self.task_scroll.setWidgetResizable(True); v.addWidget(self.task_scroll)
        self.task_stack.addWidget(page)
        form = QWidget(); f = QVBoxLayout(form); f.setContentsMargins(0, 0, 0, 0); f.setSpacing(9)
        self.form_heading = label("写一件想完成的事", "muted"); f.addWidget(self.form_heading)
        self.title_input = QLineEdit(); self.title_input.setPlaceholderText("例如：准备生日礼物"); self.title_input.setMaxLength(120)
        f.addWidget(self.title_input)
        self.notes_input = QPlainTextEdit(); self.notes_input.setPlaceholderText("小备注（可选）"); self.notes_input.setMaximumHeight(95); f.addWidget(self.notes_input)
        self.has_due = QCheckBox("设置截止时间 / 提醒"); f.addWidget(self.has_due)
        self.due_input = QDateTimeEdit(); self.due_input.setCalendarPopup(True); self.due_input.setDisplayFormat("yyyy-MM-dd  HH:mm")
        f.addWidget(self.due_input); self.has_due.toggled.connect(self.due_input.setEnabled)
        self.important = QCheckBox("这件事很重要"); f.addWidget(self.important)
        self.form_error = label("", "muted", True); f.addWidget(self.form_error); f.addStretch()
        buttons = QHBoxLayout()
        self.delete_button = button("删除", self.delete_task, "danger"); buttons.addWidget(self.delete_button)
        buttons.addStretch(); buttons.addWidget(button("返回", self.cancel_edit)); buttons.addWidget(button("保存", self.save_task, "primary"))
        f.addLayout(buttons); self.task_stack.addWidget(form)
        self.task_stack.currentChanged.connect(lambda _: self.emit_reading())
        for signal in (self.title_input.textChanged, self.notes_input.textChanged, self.has_due.toggled,
                       self.due_input.dateTimeChanged, self.important.toggled):
            signal.connect(self.save_draft)
        self.loading_form = False

    def make_calendar(self):
        page = QWidget(); v = QVBoxLayout(page); v.setContentsMargins(0, 0, 0, 0)
        self.calendar = QCalendarWidget(); self.calendar.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        self.calendar.setGridVisible(False); self.calendar.setMaximumHeight(252)
        self.calendar.setFirstDayOfWeek(Qt.DayOfWeek.Monday); v.addWidget(self.calendar)
        weekend = QTextCharFormat(); weekend.setForeground(QColor("#b77d92"))
        self.calendar.setWeekdayTextFormat(Qt.DayOfWeek.Saturday, weekend)
        self.calendar.setWeekdayTextFormat(Qt.DayOfWeek.Sunday, weekend)
        self.day_label = label("", "muted"); v.addWidget(self.day_label)
        self.day_scroll = QScrollArea(); self.day_scroll.setWidgetResizable(True); v.addWidget(self.day_scroll, 1)
        self.calendar.selectionChanged.connect(self.refresh_day)
        self.tabs.addTab(page, "日历")

    def make_weather(self):
        page = QWidget(); v = QVBoxLayout(page); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(12)
        v.addWidget(label("今天，也要照顾好自己。", "muted"))
        h = QHBoxLayout(); self.city_input = QLineEdit(); self.city_input.setPlaceholderText("城市名 / 拼音 / English")
        h.addWidget(self.city_input); self.search_button = button("查找", self.search_city); h.addWidget(self.search_button); v.addLayout(h)
        self.city_input.returnPressed.connect(self.search_city)
        self.locations_box = QComboBox(); self.locations_box.hide(); v.addWidget(self.locations_box)
        self.location_button = button("使用这个城市", self.choose_city, "primary"); self.location_button.hide(); v.addWidget(self.location_button)
        self.place_label = label("先选择一个城市", "muted", True); v.addWidget(self.place_label)
        self.temp_label = label("— °C"); self.temp_label.setStyleSheet("font-size: 42px; color: #796184; font-weight: bold;"); v.addWidget(self.temp_label)
        self.weather_description = label("点击查天气，猫猫会帮你看看窗外。", None, True); v.addWidget(self.weather_description)
        self.weather_time = label("", "muted", True); v.addWidget(self.weather_time)
        self.refresh_weather_button = button("查今日天气", self.refresh_weather, "primary"); v.addWidget(self.refresh_weather_button)
        v.addStretch()
        source = QLabel('天气数据：<a href="https://open-meteo.com/">Open-Meteo</a> · 地名：GeoNames')
        source.setOpenExternalLinks(True); source.setStyleSheet("color: #91858e; font-size: 11px;"); v.addWidget(source)
        v.addWidget(label("只发送所选城市的坐标，不自动获取定位。", "muted", True))
        self.tabs.addTab(page, "天气")
        place = self.store.get("weather_place")
        if place: self.place_label.setText(self.place_name(place))

    def on_tab(self, _):
        self.emit_reading()
        if self.tabs.currentIndex() == 1: self.refresh_day()

    def emit_reading(self):
        self.reading_changed.emit(self.tabs.currentIndex() == 1 or (self.tabs.currentIndex() == 0 and self.task_stack.currentIndex() == 1))

    def rows(self, tasks, empty_text):
        content = QWidget(); v = QVBoxLayout(content); v.setContentsMargins(0, 3, 6, 0); v.setSpacing(8)
        if not tasks:
            blank = label(empty_text, "muted", True); blank.setAlignment(Qt.AlignmentFlag.AlignCenter); blank.setMinimumHeight(100); v.addWidget(blank)
        for task in tasks:
            frame = QFrame(); frame.setObjectName("task"); h = QHBoxLayout(frame); h.setContentsMargins(12, 10, 9, 10)
            check = QCheckBox(); check.setChecked(bool(task["done"])); check.setToolTip("完成 / 重新打开")
            check.toggled.connect(lambda done, i=task["id"]: self.toggle_task(i, done)); h.addWidget(check)
            lines = QVBoxLayout(); name = label(("★ " if task["important"] else "") + task["title"], None, True)
            font = name.font(); font.setStrikeOut(bool(task["done"])); name.setFont(font); lines.addWidget(name)
            due = task["due"]
            text = (due[:16].replace("T", "  ") if due else "没有截止时间")
            if due and not task["done"] and datetime.fromisoformat(due) <= datetime.now(): text = "已到期 · " + text
            lines.addWidget(label(text, "muted")); h.addLayout(lines, 1)
            h.addWidget(button("编辑", lambda checked=False, t=task: self.edit_task(t), "quiet")); v.addWidget(frame)
        v.addStretch(); return content

    def refresh(self):
        tasks = self.store.tasks()
        left = sum(not t["done"] for t in tasks)
        self.count_label.setText(f"{left} 件待完成 · {len(tasks) - left} 件已完成")
        self.subtitle.setText(datetime.now().strftime("%Y.%m.%d") + "  /  慢慢来，我陪着你。")
        old = self.task_scroll.takeWidget()
        if old: old.deleteLater()
        self.task_scroll.setWidget(self.rows(tasks, "今天想做什么呢？\n点「新待办」，让我陪你记下来。"))
        for date_str in self.marked_dates:
            self.calendar.setDateTextFormat(QDate.fromString(date_str, "yyyy-MM-dd"), QTextCharFormat())
        self.marked_dates = {t["due"][:10] for t in tasks if t["due"] and not t["done"]}
        fmt = QTextCharFormat(); fmt.setBackground(QColor("#eadcf2")); fmt.setForeground(QColor("#725485")); fmt.setFontWeight(QFont.Weight.Bold)
        for date_str in self.marked_dates: self.calendar.setDateTextFormat(QDate.fromString(date_str, "yyyy-MM-dd"), fmt)
        self.refresh_day()

    def refresh_day(self):
        day = self.calendar.selectedDate().toString("yyyy-MM-dd")
        tasks = self.store.tasks(day)
        self.day_label.setText(f"{day}  ·  {len(tasks)} 件事")
        old = self.day_scroll.takeWidget()
        if old: old.deleteLater()
        self.day_scroll.setWidget(self.rows(tasks, "这一天还没有安排，好好休息也可以。"))

    def toggle_task(self, task_id, done):
        self.store.complete(task_id, done); self.refresh(); self.changed.emit()

    def new_task(self):
        draft = self.store.get("new_task_draft", {})
        self.edit_task({"id": None, "title": draft.get("title", ""), "notes": draft.get("notes", ""),
                        "due": draft.get("due"), "important": draft.get("important", False)})

    def edit_task(self, task):
        self.loading_form = True
        self.edit_id = task["id"]
        self.form_heading.setText("编辑这件小事" if self.edit_id else "写一件想完成的事")
        self.title_input.setText(task["title"]); self.notes_input.setPlainText(task["notes"])
        self.has_due.setChecked(bool(task["due"])); self.due_input.setEnabled(bool(task["due"]))
        due = QDateTime.fromString(task["due"], Qt.DateFormat.ISODate) if task["due"] else QDateTime.currentDateTime().addSecs(3600)
        self.due_input.setDateTime(due); self.important.setChecked(bool(task["important"]))
        self.form_error.clear(); self.delete_button.setVisible(self.edit_id is not None)
        self.tabs.setCurrentIndex(0); self.task_stack.setCurrentIndex(1); self.title_input.setFocus()
        self.loading_form = False

    def form_data(self):
        return {"title": self.title_input.text(), "notes": self.notes_input.toPlainText(),
                "due": self.due_input.dateTime().toString("yyyy-MM-ddTHH:mm:00") if self.has_due.isChecked() else None,
                "important": self.important.isChecked()}

    def save_draft(self, *_):
        if getattr(self, "loading_form", True) or self.edit_id is not None: return
        self.store.set("new_task_draft", self.form_data())

    def save_task(self):
        try:
            self.store.save_task(**self.form_data(), task_id=self.edit_id)
        except ValueError as exc:
            self.form_error.setText(str(exc)); return
        if self.edit_id is None: self.store.set("new_task_draft", {})
        self.task_stack.setCurrentIndex(0); self.refresh(); self.changed.emit()

    def cancel_edit(self):
        self.task_stack.setCurrentIndex(0)

    def delete_task(self):
        if self.edit_id is None: return
        answer = QMessageBox.question(self, "删除待办", "要删除这件待办吗？", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.store.delete(self.edit_id); self.task_stack.setCurrentIndex(0); self.refresh(); self.changed.emit()

    @staticmethod
    def place_name(place):
        return " · ".join(dict.fromkeys(str(place[k]) for k in ("name", "admin1", "country") if place.get(k)))

    def search_city(self):
        name = self.city_input.text().strip()
        if len(name) < 2:
            self.weather_time.setText("请输入至少两个字；搜不到时可用拼音或英文。"); return
        self.search_button.setEnabled(False); self.weather_time.setText("正在查找城市…")
        self.client.search(name)

    def on_locations(self, places):
        self.search_button.setEnabled(True); self.locations_box.clear()
        for place in places: self.locations_box.addItem(self.place_name(place), place)
        self.locations_box.setVisible(bool(places)); self.location_button.setVisible(bool(places))
        self.weather_time.setText("选好城市后点击「使用这个城市」。" if places else "没有找到，试试城市的拼音或英文名。")

    def choose_city(self):
        place = self.locations_box.currentData()
        if place:
            self.store.set("weather_place", place); self.place_label.setText(self.place_name(place))
            self.locations_box.hide(); self.location_button.hide(); self.weather_selected.emit(place); self.refresh_weather()

    def refresh_weather(self):
        place = self.store.get("weather_place")
        if not place:
            self.weather_time.setText("先在上面查找并选择城市。"); self.city_input.setFocus(); return
        self.refresh_weather_button.setEnabled(False); self.weather_time.setText("猫猫正在看天气…")
        self.client.fetch(place)

    def on_forecast(self, data):
        self.refresh_weather_button.setEnabled(True)
        current = data["current"]; temp = current["temperature_2m"]; code = current.get("weather_code", 0)
        self.temp_label.setText(f"{temp:g} °C")
        daily = data.get("daily", {})
        low, high = daily.get("temperature_2m_min", [None])[0], daily.get("temperature_2m_max", [None])[0]
        concern = weather_concern(temp, code, current.get("precipitation", 0))
        description = weather_label(code)
        if low is not None and high is not None: description += f"  ·  今日 {low:g}–{high:g} °C"
        self.weather_description.setText(description + "\n\n" + (concern or "天气看起来还不错，带着好心情出门吧。"))
        self.weather_time.setText("天气时间：" + current.get("time", "").replace("T", " ") + "\n" + data.get("timezone", ""))
        self.concern.emit(concern)

    def weather_error(self, message):
        self.search_button.setEnabled(True); self.refresh_weather_button.setEnabled(True)
        self.weather_time.setText(message + ("\n上方如有数据，为上次查询结果。" if self.temp_label.text() != "— °C" else ""))

    def closeEvent(self, event):
        event.ignore(); self.hide_requested.emit()
