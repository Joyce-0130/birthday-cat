"""First-run adoption; persistence and the following surprise belong to the controller."""

import math
import time

from PySide6.QtCore import Qt, QTimer, Signal, QPointF
from PySide6.QtGui import QPainter, QColor, QPolygonF, QFont
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit


class _BoxCanvas(QWidget):
    clicked = Signal()

    def __init__(self, sprite, parent=None):
        super().__init__(parent)
        self.sprite = sprite
        self.progress = 0.0
        self.setMinimumHeight(100)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        scale = min(self.width() / 340, self.height() / 248)
        painter.translate((self.width() - 340 * scale) / 2, (self.height() - 248 * scale) / 2)
        painter.scale(scale, scale)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.fillRect(78, 226, 184, 5, QColor("#d8e7f4"))

        eased = 1 - (1 - self.progress) ** 3
        flap = min(1, self.progress * 2.8)
        shake = round(math.sin(self.progress * math.pi * 20) * (1 - flap) * 3) if self.progress else 0
        painter.translate(shake, 0)

        # All box geometry is code-native pixel artwork.
        painter.fillRect(87, 140, 166, 84, QColor("#725747"))
        painter.fillRect(92, 145, 156, 74, QColor("#ae8058"))

        if self.progress:
            image = self.sprite
            if image.width() > 184 or image.height() > 184:
                image = image.scaled(184, 184, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
            rise = max(0, (eased - .12) / .88)
            painter.save()
            painter.setClipRect(0, 0, 340, 223)
            painter.drawPixmap((340 - image.width()) // 2, int(220 - image.height() * rise), image)
            painter.restore()

        # Flaps hinge out, revealing the cat behind the front of the box.
        left = QPolygonF([QPointF(87, 141), QPointF(170 - 130 * flap, 141 - 37 * flap),
                          QPointF(170 - 130 * flap, 159 - 37 * flap), QPointF(87, 160)])
        right = QPolygonF([QPointF(253, 141), QPointF(170 + 130 * flap, 141 - 37 * flap),
                           QPointF(170 + 130 * flap, 159 - 37 * flap), QPointF(253, 160)])
        painter.setPen(QColor("#725747"))
        painter.setBrush(QColor("#d8b58a"))
        painter.drawPolygon(left)
        painter.drawPolygon(right)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.fillRect(87, 160, 166, 64, QColor("#725747"))
        painter.fillRect(92, 165, 156, 54, QColor("#c99b70"))
        painter.fillRect(156, 165, 28, 54, QColor("#e5c49a"))
        painter.fillRect(156, 165, 4, 54, QColor("#d9b78e"))

        # Small blue paw seal; no birthday clue is shown before naming.
        painter.fillRect(111, 181, 25, 24, QColor("#eaf5ff"))
        painter.fillRect(119, 191, 9, 7, QColor("#6994bb"))
        for x, y in [(115, 185), (122, 183), (129, 186)]:
            painter.fillRect(x, y, 4, 5, QColor("#6994bb"))
        painter.end()


class Adoption(QWidget):
    finished = Signal(str)
    cancelled = Signal()

    def __init__(self, screen_rect, sprite, parent=None):
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle("领养猫猫")
        self.setObjectName("adoption")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._completed = False
        self._cancelled = False
        self._opening = False
        self._opened = False
        self._started = None
        self.setStyleSheet("""
            QWidget#adoption { background: #f3f8ff; border: 2px solid #abc6df; }
            QLabel { color: #254565; background: transparent; border: none; }
            QLineEdit { background: white; color: #254565; border: 1px solid #b3ccdf;
                        border-radius: 7px; padding: 7px 10px; min-height: 20px; }
            QPushButton { background: #dcebf8; color: #294d6d; border: none;
                          border-radius: 7px; padding: 8px 14px; min-height: 20px; }
            QPushButton:hover { background: #c9e0f4; }
            QPushButton:disabled { color: #879db1; background: #e4edf5; }
            QPushButton#submit { color: white; background: #5689b7; }
            QPushButton#submit:hover { background: #4778a4; }
            QPushButton#submit:disabled { color: #f3f8fc; background: #b1c8dc; }
            QPushButton#dismiss { background: transparent; padding: 0; min-height: 24px; }
        """)
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(14)
        self.setFont(font)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 14, 22, 22)
        outer.setSpacing(10)
        header = QHBoxLayout()
        self.heading = QLabel("有一位新朋友")
        heading_font = QFont(font)
        heading_font.setPixelSize(20)
        heading_font.setBold(True)
        self.heading.setFont(heading_font)
        header.addWidget(self.heading, 1)
        dismiss = QPushButton("×")
        dismiss.setObjectName("dismiss")
        dismiss.setFixedSize(28, 28)
        dismiss.clicked.connect(self.close)
        header.addWidget(dismiss)
        outer.addLayout(header)
        self.canvas = _BoxCanvas(sprite, self)
        self.canvas.clicked.connect(self.open_box)
        outer.addWidget(self.canvas, 1)

        self.name_input = QLineEdit()
        self.name_input.setMaxLength(20)
        self.name_input.setPlaceholderText("名字")
        self.name_input.setAccessibleName("猫猫名字")
        self.name_input.textChanged.connect(self._name_changed)
        self.name_input.returnPressed.connect(self._finish)
        self.name_input.hide()
        outer.addWidget(self.name_input)
        self.action = QPushButton("打开箱子")
        self.action.setObjectName("submit")
        self.action.clicked.connect(self._activate)
        outer.addWidget(self.action)

        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self._animate)
        width = min(400, max(1, screen_rect.width() - 24))
        height = min(420, max(1, screen_rect.height() - 24))
        self.resize(width, height)
        self.move(screen_rect.center().x() - self.width() // 2, screen_rect.center().y() - self.height() // 2)

    def _activate(self):
        if self._opened:
            self._finish()
        else:
            self.open_box()

    def open_box(self):
        if self._opening or self._opened or self._completed:
            return
        self._opening = True
        self._started = time.monotonic()
        self.action.setEnabled(False)
        self.timer.start()

    def _animate(self):
        self.canvas.progress = min(1, (time.monotonic() - self._started) / 1.4)
        self.canvas.update()
        if self.canvas.progress >= 1:
            self.timer.stop()
            self._opening = False
            self._opened = True
            self.heading.setText("给猫猫取个名字")
            self.action.setText("就叫这个名字")
            self.name_input.show()
            self.name_input.setFocus()
            self.canvas.setCursor(Qt.CursorShape.ArrowCursor)
            self._name_changed()

    def _name_changed(self, *_):
        self.action.setEnabled(self._opened and bool(self.name_input.text().strip()))

    def _finish(self):
        name = self.name_input.text().strip()
        if not self._opened or self._completed or not name or len(name) > 20:
            return
        self._completed = True
        self.timer.stop()
        self.close()
        self.finished.emit(name)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.timer.stop()
        if not self._completed and not self._cancelled:
            self._cancelled = True
            self.cancelled.emit()
        super().closeEvent(event)
