from datetime import datetime

from PySide6.QtCore import Qt, Signal, QDate, QDateTime, QTime, QPoint, QEvent
from PySide6.QtGui import QColor, QTextCharFormat, QFont, QPainter, QPolygon
from PySide6.QtWidgets import (
    QApplication, QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTabWidget, QStackedWidget, QLineEdit, QPlainTextEdit, QCheckBox,
    QScrollArea, QCalendarWidget, QComboBox, QMessageBox, QListWidget,
    QSizePolicy, QLayout,
)
from .core import weather_label, weather_concern

STYLE = """
QWidget { font-family: 'Microsoft YaHei UI', 'Segoe UI'; font-size: 13px; color: #304d68; }
QFrame#shell { background: #f4f9ff; border: 1px solid #b8d1e8; border-radius: 16px; }
QLabel { background: transparent; }
QLabel#title { font-size: 21px; font-weight: bold; color: #28577f; }
QLabel#muted { color: #718aa1; font-size: 12px; }
QLabel#status { background: #e2effc; color: #37638b; border-radius: 8px; padding: 7px; }
QPushButton { background: #e3eef9; border: none; border-radius: 8px; padding: 7px 10px; }
QPushButton:hover { background: #d0e4f6; }
QPushButton:pressed { background: #b8d6f0; }
QPushButton:checked { background: #d0e4f6; color: #28577f; font-weight: bold; }
QPushButton:disabled { color: #a1b3c2; background: #edf3f8; }
QPushButton#primary { background: #5d91bf; color: white; font-weight: bold; }
QPushButton#primary:hover { background: #477fae; }
QPushButton#danger { color: #b45c6e; background: #f9e9ee; }
QPushButton#quiet { background: transparent; color: #6389aa; padding: 4px; }
QPushButton#selector { background: white; border: 1px solid #bfd5e9; text-align: left; padding-right: 30px; }
QTabWidget::pane { border: none; }
QTabBar::tab { background: #eaf2fa; color: #708ba4; padding: 8px 13px; margin: 4px 5px 9px 0; border-radius: 8px; }
QTabBar::tab:selected { background: #d6e8f8; color: #35658e; font-weight: bold; }
QLineEdit, QPlainTextEdit, QComboBox { background: white; border: 1px solid #bfd5e9; border-radius: 8px; padding: 7px; selection-background-color: #9fc7e8; }
QLineEdit:focus, QPlainTextEdit:focus { border: 1px solid #6b9ec9; }
QComboBox::drop-down { width: 22px; border: none; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 6px; }
QScrollBar::handle:vertical { background: #bfd6e9; border-radius: 3px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QFrame#task { background: white; border: 1px solid #dce8f3; border-radius: 9px; }
QCheckBox { spacing: 7px; }
QCheckBox::indicator { width: 16px; height: 16px; }
QCalendarWidget { background: white; }
QCalendarWidget QWidget#qt_calendar_navigationbar { background: #e4effa; }
QCalendarWidget QToolButton { color: #35658e; background: #e4effa; border-radius: 4px; padding: 4px; }
QCalendarWidget QAbstractItemView { selection-background-color: #79acd5; selection-color: white; font-size: 11px; }
QFrame#picker { background: #f4f9ff; border: 1px solid #aecce5; border-radius: 9px; }
QListWidget { background: white; border: 1px solid #c5dbea; border-radius: 6px; outline: none; }
QListWidget::item { min-height: 28px; padding: 1px 10px; }
QListWidget::item:selected { background: #c7e1f5; color: #28577f; }
"""


def label(text, object_name=None, wrap=False):
    w = QLabel(text)
    if object_name:
        w.setObjectName(object_name)
    w.setWordWrap(wrap)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
    w.setMinimumHeight(w.fontMetrics().height() + 5)
    return w


def button(text, slot, kind=None):
    w = QPushButton(text)
    if kind:
        w.setObjectName(kind)
    w.setCursor(Qt.CursorShape.PointingHandCursor)
    w.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
    w.setMinimumHeight(w.fontMetrics().height() + 16)
    w.clicked.connect(slot)
    return w


def scroll_page(content):
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(content)
    return scroll


def show_popup(popup, anchor):
    """Position a picker without putting its bottom below the current monitor."""
    popup.adjustSize()
    screen = anchor.screen().availableGeometry()
    point = anchor.mapToGlobal(QPoint(0, anchor.height() + 4))
    if point.y() + popup.height() > screen.bottom():
        point.setY(anchor.mapToGlobal(QPoint(0, 0)).y() - popup.height() - 4)
    point.setX(max(screen.left(), min(point.x(), screen.right() - popup.width() + 1)))
    point.setY(max(screen.top(), point.y()))
    popup.move(point)
    popup.show()
    popup.raise_()


class PickerButton(QPushButton):
    """A real painted disclosure indicator, independent of font glyphs."""
    def __init__(self, slot):
        super().__init__()
        self.expanded = False
        self.setObjectName("selector")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(self.fontMetrics().height()+16)
        self.clicked.connect(slot)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#527da1" if self.isEnabled() else "#a1b3c2"))
        x, y = self.width()-17, self.height()//2
        points = (QPoint(x-4,y+2),QPoint(x+4,y+2),QPoint(x,y-3)) if self.expanded else (QPoint(x-4,y-2),QPoint(x+4,y-2),QPoint(x,y+3))
        painter.drawPolygon(QPolygon(points))
        painter.end()


class ChoiceBox(QComboBox):
    """Click-only choices with a visible, font-independent arrow."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEditable(False)
        self.setStyleSheet("QComboBox::down-arrow { image: none; }")
        self.setMinimumHeight(self.fontMetrics().height()+20)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor("#527da1"))
        x,y = self.width()-17,self.height()//2
        p.drawPolygon(QPolygon([QPoint(x-4,y-2),QPoint(x+4,y-2),QPoint(x,y+3)])); p.end()


class DeadlineSelector(QWidget):
    """Two click-only pickers. No deadline input accepts typed date/time text."""

    dateTimeChanged = Signal(QDateTime)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.value = QDateTime.currentDateTime().addSecs(3600)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.date_button = PickerButton(self.show_date)
        self.time_button = PickerButton(self.show_time)
        self.date_button.setAccessibleName("截止日期")
        self.time_button.setAccessibleName("截止时间，24 小时制")
        row.addWidget(self.date_button, 3)
        row.addWidget(self.time_button, 2)

        self.date_popup = QFrame(self, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.date_popup.setObjectName("picker")
        date_layout = QVBoxLayout(self.date_popup)
        date_layout.setContentsMargins(8, 8, 8, 8)
        self.calendar = QCalendarWidget()
        self.calendar.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        self.calendar.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        self.calendar.setDateEditEnabled(False)
        self.calendar.setFixedSize(292, 230)
        date_layout.addWidget(self.calendar)
        self.calendar.clicked.connect(self.choose_date)
        self.calendar.activated.connect(self.choose_date)

        self.time_popup = QFrame(self, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.time_popup.setObjectName("picker")
        time_layout = QVBoxLayout(self.time_popup)
        time_layout.setContentsMargins(12, 10, 12, 12)
        headings = QHBoxLayout()
        headings.addWidget(label("时"))
        headings.addWidget(label("分"))
        time_layout.addLayout(headings)
        lists = QHBoxLayout()
        self.hours, self.minutes = QListWidget(), QListWidget()
        self.hours.addItems([f"{hour:02d}" for hour in range(24)])
        self.minutes.addItems([f"{minute:02d}" for minute in range(60)])
        for widget in (self.hours, self.minutes):
            widget.setFixedSize(92, 184)
            widget.setEditTriggers(QListWidget.EditTrigger.NoEditTriggers)
            lists.addWidget(widget)
        self.hours.setAccessibleName("小时，00 至 23")
        self.minutes.setAccessibleName("分钟，00 至 59")
        time_layout.addLayout(lists)
        time_layout.addWidget(button("确定", self.choose_time, "primary"))
        self.date_popup.installEventFilter(self)
        self.time_popup.installEventFilter(self)
        self.update_text()

    def update_text(self):
        self.date_button.setText(self.value.date().toString("yyyy-MM-dd"))
        self.time_button.setText(self.value.time().toString("HH:mm"))

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.Show, QEvent.Type.Hide):
            selector = self.date_button if obj is self.date_popup else self.time_button if obj is self.time_popup else None
            if selector is not None:
                selector.expanded = event.type() == QEvent.Type.Show
                selector.update()
        return super().eventFilter(obj, event)

    def dateTime(self):
        return QDateTime(self.value)

    def setDateTime(self, value):
        if not value.isValid():
            value = QDateTime.currentDateTime().addSecs(3600)
        self.value = QDateTime(value.date(), QTime(value.time().hour(), value.time().minute()))
        self.update_text()
        self.dateTimeChanged.emit(self.dateTime())

    def setDate(self, value):
        self.setDateTime(QDateTime(value, self.value.time()))

    def setTime(self, value):
        self.setDateTime(QDateTime(self.value.date(), value))

    def show_date(self):
        self.calendar.setSelectedDate(self.value.date())
        show_popup(self.date_popup, self.date_button)

    def choose_date(self, value):
        self.setDate(value)
        self.date_popup.hide()

    def show_time(self):
        self.hours.setCurrentRow(self.value.time().hour())
        self.minutes.setCurrentRow(self.value.time().minute())
        self.hours.scrollToItem(self.hours.currentItem(), QListWidget.ScrollHint.PositionAtCenter)
        self.minutes.scrollToItem(self.minutes.currentItem(), QListWidget.ScrollHint.PositionAtCenter)
        show_popup(self.time_popup, self.time_button)

    def choose_time(self):
        if self.hours.currentRow() >= 0 and self.minutes.currentRow() >= 0:
            self.setTime(QTime(self.hours.currentRow(), self.minutes.currentRow()))
        self.time_popup.hide()

    def hideEvent(self, event):
        self.date_popup.hide()
        self.time_popup.hide()
        super().hideEvent(event)


class Panel(QWidget):
    hide_requested = Signal()
    edge_requested = Signal()
    rename_requested = Signal()
    changed = Signal()
    task_completed = Signal(int)
    task_saved = Signal(int)
    journal_saved = Signal(str)
    schedule_considered = Signal(str)
    reading_changed = Signal(bool)
    concern = Signal(str)
    weather_selected = Signal(dict)

    def __init__(self, store, client):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("日程表")
        self.setStyleSheet(STYLE)
        self.store, self.client = store, client
        self.edit_id = None
        self.marked_dates = set()
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        shell = QFrame()
        shell.setObjectName("shell")
        root.addWidget(shell)
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(5)
        top = QHBoxLayout()
        top.addWidget(label("日程表", "title"))
        top.addStretch()
        close_button = button("×", self.hide_requested.emit, "quiet")
        close_button.setAccessibleName("收起日程表")
        close_button.setFixedWidth(28)
        top.addWidget(close_button)
        layout.addLayout(top)
        meta = QHBoxLayout()
        self.subtitle = label(datetime.now().strftime("%Y.%m.%d"), "muted")
        meta.addWidget(self.subtitle)
        meta.addStretch()
        self.name_button = button("猫猫", self.rename_requested.emit, "quiet")
        self.name_button.setMaximumWidth(140)
        self.name_button.setAccessibleName("修改猫猫名字")
        meta.addWidget(self.name_button)
        layout.addLayout(meta)
        self.update_pet_name(store.get("cat_name", "猫猫"))
        self.notice = label("", "status", True)
        self.notice.hide()
        layout.addWidget(self.notice)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        layout.addWidget(self.tabs, 1)
        self.make_tasks()
        self.make_calendar()
        self.make_weather()
        from .journal import Journal
        self.journal = Journal(store)
        self.tabs.addTab(self.journal, "随记")
        self.journal.saved.connect(self.journal_saved.emit)
        self.journal.reading_changed.connect(self.emit_reading)
        self.tabs.currentChanged.connect(self.on_tab)
        footer = QHBoxLayout()
        footer.addWidget(button("去底边散步", self.edge_requested.emit, "quiet"))
        footer.addStretch()
        layout.addLayout(footer)
        client.locations.connect(self.on_locations)
        client.forecast.connect(self.on_forecast)
        client.failed.connect(self.weather_error)
        self.refresh()
        self.fit_to_screen()

    def fit_to_screen(self, available=None):
        available = available or self.screen().availableGeometry()
        self.setFixedSize(min(350, max(280, available.width() - 24)), min(480, max(280, available.height() - 24)))

    def update_pet_name(self, name):
        self.name_button.setText(self.name_button.fontMetrics().elidedText(str(name), Qt.TextElideMode.ElideRight, 125))

    def make_tasks(self):
        self.task_stack = QStackedWidget()
        self.tabs.addTab(self.task_stack, "待办")
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        h = QHBoxLayout()
        self.count_label = label("", "muted")
        h.addWidget(self.count_label)
        h.addStretch()
        h.addWidget(button("+ 新待办", self.new_task, "primary"))
        v.addLayout(h)
        self.task_scroll = QScrollArea()
        self.task_scroll.setWidgetResizable(True)
        self.task_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        v.addWidget(self.task_scroll)
        self.task_stack.addWidget(page)
        form = QWidget()
        f = QVBoxLayout(form)
        f.setContentsMargins(0, 0, 5, 0)
        f.setSpacing(8)
        f.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.form_heading = label("新待办", "muted")
        f.addWidget(self.form_heading)
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("标题")
        self.title_input.setMaxLength(120)
        self.title_input.setMinimumHeight(self.title_input.fontMetrics().height() + 20)
        f.addWidget(self.title_input)
        self.notes_input = QPlainTextEdit()
        self.notes_input.setPlaceholderText("备注（可选）")
        self.notes_input.setFixedHeight(70)
        f.addWidget(self.notes_input)
        self.has_due = QCheckBox("设置截止时间")
        self.has_due.setMinimumHeight(25)
        f.addWidget(self.has_due)
        self.due_input = DeadlineSelector()
        self.due_input.hide()
        f.addWidget(self.due_input)
        self.has_due.toggled.connect(self.due_input.setVisible)
        self.important = QCheckBox("重要")
        self.important.setMinimumHeight(25)
        f.addWidget(self.important)
        self.form_error = label("", "muted", True)
        self.form_error.hide()
        f.addWidget(self.form_error)
        buttons = QHBoxLayout()
        self.delete_button = button("删除", self.delete_task, "danger")
        buttons.addWidget(self.delete_button)
        buttons.addStretch()
        buttons.addWidget(button("返回", self.cancel_edit))
        buttons.addWidget(button("保存", self.save_task, "primary"))
        f.addLayout(buttons)
        f.addStretch()
        self.form_scroll = scroll_page(form)
        self.task_stack.addWidget(self.form_scroll)
        self.task_stack.currentChanged.connect(lambda _: self.emit_reading())
        for signal in (self.title_input.textChanged, self.notes_input.textChanged, self.has_due.toggled,
                       self.due_input.dateTimeChanged, self.important.toggled):
            signal.connect(self.save_draft)
        self.loading_form = False

    def make_calendar(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(5)
        v.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.calendar = QCalendarWidget()
        self.calendar.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        self.calendar.setGridVisible(False)
        self.calendar.setDateEditEnabled(False)
        self.calendar.setFixedHeight(213)
        self.calendar.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        v.addWidget(self.calendar)
        weekend = QTextCharFormat()
        weekend.setForeground(QColor("#7e91ac"))
        self.calendar.setWeekdayTextFormat(Qt.DayOfWeek.Saturday, weekend)
        self.calendar.setWeekdayTextFormat(Qt.DayOfWeek.Sunday, weekend)
        self.day_label = label("", "muted")
        v.addWidget(self.day_label)
        self.day_scroll = QScrollArea()
        self.day_scroll.setWidgetResizable(True)
        self.day_scroll.setMinimumHeight(90)
        self.day_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        v.addWidget(self.day_scroll, 1)
        self.calendar.selectionChanged.connect(self.refresh_day)
        self.calendar.selectionChanged.connect(self.consider_calendar)
        self.calendar_scroll = scroll_page(page)
        self.tabs.addTab(self.calendar_scroll, "日历")

    def make_weather(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 6, 0)
        v.setSpacing(9)
        v.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)

        heading = QHBoxLayout()
        self.place_label = label("今日天气", None, True)
        self.place_label.setStyleSheet("font-size: 16px; color: #35658e; font-weight: bold;")
        self.place_label.ensurePolished()
        self.place_label.setMinimumHeight(self.place_label.fontMetrics().height() + 8)
        heading.addWidget(self.place_label, 1)
        self.change_city_button = button("更换城市", self.toggle_city_editor, "quiet")
        heading.addWidget(self.change_city_button)
        v.addLayout(heading)

        self.location_editor = QWidget()
        search_layout = QVBoxLayout(self.location_editor)
        search_layout.setContentsMargins(0, 0, 0, 0)
        search_layout.setSpacing(9)
        h = QHBoxLayout()
        self.city_input = QLineEdit()
        self.city_input.setPlaceholderText("搜索城市")
        self.city_input.setAccessibleName("搜索天气城市")
        self.city_input.setMinimumWidth(0)
        self.city_input.setMinimumHeight(self.city_input.fontMetrics().height() + 20)
        h.addWidget(self.city_input, 1)
        self.search_button = button("搜索", self.search_city)
        h.addWidget(self.search_button)
        search_layout.addLayout(h)
        self.city_input.returnPressed.connect(self.search_city)
        self.locations_box = QComboBox()
        self.locations_box.setAccessibleName("选择搜索到的城市")
        self.locations_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.locations_box.setMinimumContentsLength(8)
        self.locations_box.setMinimumHeight(self.locations_box.fontMetrics().height() + 22)
        self.locations_box.hide()
        search_layout.addWidget(self.locations_box)
        self.location_button = button("使用这个城市", self.choose_city, "primary")
        self.location_button.hide()
        search_layout.addWidget(self.location_button)
        v.addWidget(self.location_editor)

        self.temp_label = label("-- °C")
        self.temp_label.setStyleSheet("font-size: 34px; color: #467da9; font-weight: bold;")
        self.temp_label.ensurePolished()
        self.temp_label.setMinimumHeight(self.temp_label.fontMetrics().height() + 10)
        v.addWidget(self.temp_label)
        self.weather_description = label("", None, True)
        v.addWidget(self.weather_description)
        self.weather_time = label("", "muted", True)
        v.addWidget(self.weather_time)
        self.refresh_weather_button = button("刷新天气", self.refresh_weather, "primary")
        v.addWidget(self.refresh_weather_button)
        source = QLabel('<a href="https://open-meteo.com/">Open-Meteo</a> · GeoNames')
        source.setOpenExternalLinks(True)
        source.setStyleSheet("color: #718aa1; font-size: 11px;")
        source.setMinimumHeight(source.fontMetrics().height() + 8)
        source.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        v.addWidget(source)
        v.addStretch()
        self.weather_scroll = scroll_page(page)
        self.tabs.addTab(self.weather_scroll, "天气")
        self.update_weather_place()

    def update_weather_place(self):
        place = self.store.get("weather_place")
        self.place_label.setText(f"{place['name']} · 今日天气" if place else "今日天气")
        self.change_city_button.setVisible(bool(place))
        self.change_city_button.setText("更换城市")
        self.location_editor.setVisible(not bool(place))
        self.refresh_weather_button.setVisible(bool(place))
        self.temp_label.setVisible(bool(place))
        self.weather_description.setVisible(bool(place))
        self.city_input.clear()
        self.locations_box.hide()
        self.location_button.hide()

    def toggle_city_editor(self):
        opening = self.location_editor.isHidden()
        self.location_editor.setVisible(opening)
        self.change_city_button.setText("取消" if opening else "更换城市")
        self.locations_box.hide()
        self.location_button.hide()
        self.city_input.clear()
        if opening:
            self.city_input.setFocus()

    def on_tab(self, _):
        self.emit_reading()
        if self.tabs.currentIndex() == 1:
            self.refresh_day()
            self.consider_calendar()
        elif self.tabs.currentIndex() == 0:
            self.schedule_considered.emit(datetime.now().date().isoformat())
        if self.tabs.currentWidget() is self.journal:
            self.journal.refresh()

    def emit_reading(self):
        self.reading_changed.emit(self.tabs.currentIndex() in (1, 3) or (self.tabs.currentIndex() == 0 and self.task_stack.currentIndex() == 1))

    def consider_calendar(self):
        if self.tabs.currentIndex() == 1:
            self.schedule_considered.emit(self.calendar.selectedDate().toString("yyyy-MM-dd"))

    def rows(self, tasks, empty_text):
        content = QWidget()
        v = QVBoxLayout(content)
        v.setContentsMargins(0, 3, 5, 0)
        v.setSpacing(7)
        v.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        if not tasks:
            blank = label(empty_text, "muted", True)
            blank.setAlignment(Qt.AlignmentFlag.AlignCenter)
            blank.setMinimumHeight(62)
            v.addWidget(blank)
        for task in tasks:
            frame = QFrame()
            frame.setObjectName("task")
            h = QHBoxLayout(frame)
            h.setContentsMargins(9, 9, 6, 9)
            check = QCheckBox()
            check.setChecked(bool(task["done"]))
            check.setAccessibleName("完成 / 重新打开")
            check.toggled.connect(lambda done, i=task["id"]: self.toggle_task(i, done))
            h.addWidget(check)
            lines = QVBoxLayout()
            lines.setSpacing(3)
            name = label(("* " if task["important"] else "") + task["title"], None, True)
            font = name.font()
            font.setStrikeOut(bool(task["done"]))
            name.setFont(font)
            lines.addWidget(name)
            due = task["due"]
            if due:
                text = due[:16].replace("T", "  ")
                if not task["done"] and datetime.fromisoformat(due) <= datetime.now():
                    text = "已到期 · " + text
                lines.addWidget(label(text, "muted", True))
            h.addLayout(lines, 1)
            h.addWidget(button("编辑", lambda checked=False, t=task: self.edit_task(t), "quiet"))
            v.addWidget(frame)
        v.addStretch()
        return content

    def refresh(self):
        tasks = self.store.tasks()
        left = sum(not t["done"] for t in tasks)
        self.count_label.setText(f"{left} 件待完成")
        self.subtitle.setText(datetime.now().strftime("%Y.%m.%d"))
        old = self.task_scroll.takeWidget()
        if old:
            old.deleteLater()
        self.task_scroll.setWidget(self.rows(tasks, "还没有待办"))
        for date_str in self.marked_dates:
            self.calendar.setDateTextFormat(QDate.fromString(date_str, "yyyy-MM-dd"), QTextCharFormat())
        self.marked_dates = {t["due"][:10] for t in tasks if t["due"] and not t["done"]}
        fmt = QTextCharFormat()
        fmt.setBackground(QColor("#d4e8fa"))
        fmt.setForeground(QColor("#35658e"))
        fmt.setFontWeight(QFont.Weight.Bold)
        for date_str in self.marked_dates:
            self.calendar.setDateTextFormat(QDate.fromString(date_str, "yyyy-MM-dd"), fmt)
        self.refresh_day()

    def refresh_day(self):
        day = self.calendar.selectedDate().toString("yyyy-MM-dd")
        tasks = self.store.tasks(day)
        self.day_label.setText(f"{day}  ·  {len(tasks)} 件事")
        old = self.day_scroll.takeWidget()
        if old:
            old.deleteLater()
        self.day_scroll.setWidget(self.rows(tasks, "这一天还没有安排，好好休息也可以。"))

    def toggle_task(self, task_id, done):
        completed = self.store.complete(task_id, done)
        self.refresh()
        self.changed.emit()
        if completed: self.task_completed.emit(task_id)
        if not done:
            task = next((task for task in self.store.tasks() if task["id"] == task_id), None)
            if task: self.schedule_considered.emit(task["due"][:10] if task["due"] else datetime.now().date().isoformat())

    def new_task(self):
        draft = self.store.get("new_task_draft", {})
        self.edit_task({"id": None, "title": draft.get("title", ""), "notes": draft.get("notes", ""),
                        "due": draft.get("due"), "important": draft.get("important", False)})

    def edit_task(self, task):
        self.loading_form = True
        self.edit_id = task["id"]
        self.form_heading.setText("编辑待办" if self.edit_id else "新待办")
        self.title_input.setText(task["title"])
        self.notes_input.setPlainText(task["notes"])
        self.has_due.setChecked(bool(task["due"]))
        self.due_input.setVisible(bool(task["due"]))
        due = QDateTime.fromString(task["due"], Qt.DateFormat.ISODate) if task["due"] else QDateTime.currentDateTime().addSecs(3600)
        self.due_input.setDateTime(due)
        self.important.setChecked(bool(task["important"]))
        self.form_error.clear()
        self.form_error.hide()
        self.delete_button.setVisible(self.edit_id is not None)
        self.tabs.setCurrentIndex(0)
        self.task_stack.setCurrentIndex(1)
        self.form_scroll.verticalScrollBar().setValue(0)
        self.title_input.setFocus()
        self.loading_form = False

    def form_data(self):
        return {"title": self.title_input.text(), "notes": self.notes_input.toPlainText(),
                "due": self.due_input.dateTime().toString("yyyy-MM-ddTHH:mm:00") if self.has_due.isChecked() else None,
                "important": self.important.isChecked()}

    def save_draft(self, *_):
        if getattr(self, "loading_form", True) or self.edit_id is not None:
            return
        self.store.set("new_task_draft", self.form_data())

    def save_task(self):
        data = self.form_data()
        try:
            task_id = self.store.save_task(**data, task_id=self.edit_id)
        except ValueError as exc:
            self.form_error.setText(str(exc))
            self.form_error.show()
            return
        if self.edit_id is None:
            self.store.set("new_task_draft", {})
        self.task_stack.setCurrentIndex(0)
        self.refresh()
        self.changed.emit()
        self.task_saved.emit(task_id)
        self.schedule_considered.emit(data["due"][:10] if data["due"] else datetime.now().date().isoformat())

    def cancel_edit(self):
        self.task_stack.setCurrentIndex(0)

    def delete_task(self):
        if self.edit_id is None:
            return
        answer = QMessageBox.question(self, "删除待办", "要删除这件待办吗？", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.store.delete(self.edit_id)
            self.task_stack.setCurrentIndex(0)
            self.refresh()
            self.changed.emit()

    @staticmethod
    def place_name(place):
        return " · ".join(dict.fromkeys(str(place[k]) for k in ("name", "admin1", "country") if place.get(k)))

    def search_city(self):
        name = self.city_input.text().strip()
        if len(name) < 2:
            self.weather_time.setText("请输入至少两个字。")
            return
        self.search_button.setEnabled(False)
        self.weather_time.setText("查找中...")
        self.client.search(name)

    def on_locations(self, places):
        self.search_button.setEnabled(True)
        self.locations_box.clear()
        for place in places:
            self.locations_box.addItem(self.place_name(place), place)
        self.locations_box.setVisible(bool(places))
        self.location_button.setVisible(bool(places))
        self.weather_time.setText("" if places else "没有找到，试试拼音或英文名。")

    def choose_city(self):
        place = self.locations_box.currentData()
        if place:
            self.store.set("weather_place", place)
            self.update_weather_place()
            self.temp_label.setText("-- °C")
            self.weather_description.clear()
            self.weather_selected.emit(place)
            self.refresh_weather()

    def refresh_weather(self):
        place = self.store.get("weather_place")
        if not place:
            self.weather_time.setText("请先选择城市。")
            self.city_input.setFocus()
            return
        self.refresh_weather_button.setEnabled(False)
        self.weather_time.setText("查询中...")
        self.client.fetch(place)

    def on_forecast(self, data):
        self.refresh_weather_button.setEnabled(True)
        current = data["current"]
        temp = current["temperature_2m"]
        code = current.get("weather_code", 0)
        self.temp_label.setText(f"{temp:g} °C")
        daily = data.get("daily", {})
        lows, highs = daily.get("temperature_2m_min") or [], daily.get("temperature_2m_max") or []
        low, high = (lows[0] if lows else None), (highs[0] if highs else None)
        concern = weather_concern(temp, code, current.get("precipitation", 0))
        description = weather_label(code)
        if low is not None and high is not None:
            description += f" · {low:g} ~ {high:g} °C"
        if concern:
            description += "\n" + concern
        self.weather_description.setText(description)
        self.weather_time.setText("更新 " + current.get("time", "").replace("T", " "))
        self.concern.emit(concern)

    def weather_error(self, message):
        self.search_button.setEnabled(True)
        self.refresh_weather_button.setEnabled(True)
        self.weather_time.setText(message + ("\n当前显示上次结果。" if self.temp_label.text() != "-- °C" else ""))

    def closeEvent(self, event):
        event.ignore()
        self.hide_requested.emit()
