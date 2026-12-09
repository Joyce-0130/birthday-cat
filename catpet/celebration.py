"""A short, self-contained celebration with no visible preview controls."""

import math
import random
import time

from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QFont, QFontMetricsF
from PySide6.QtWidgets import QWidget


class Celebration(QWidget):
    def __init__(self, screen_rect, sprite, on_close=None):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle("猫猫")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        width = min(600, max(1, screen_rect.width() - 24))
        height = min(420, max(1, screen_rect.height() - 24))
        self.setGeometry(screen_rect.center().x() - width // 2, screen_rect.center().y() - height // 2, width, height)
        self.sprite = sprite
        self.on_close = on_close
        self._closed = False
        self.started = time.monotonic()
        self.last = self.started
        self.particles = []
        self.next_burst = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def tick(self):
        now = time.monotonic()
        elapsed = now - self.started
        dt = min(0.08, max(0, now - self.last))
        self.last = now
        if elapsed >= 13:
            self.close()
            return
        if elapsed > self.next_burst and elapsed < 10:
            self.next_burst = elapsed + random.uniform(.35, .7)
            cx = random.uniform(self.width() * .12, self.width() * .88)
            cy = random.uniform(self.height() * .1, self.height() * .48)
            color = random.choice(["#bfe4ff", "#f3bed7", "#c4c8ff", "#a9ebdb", "#ffe3a4"])
            for _ in range(36):
                angle, speed = random.uniform(0, math.tau), random.uniform(30, 120)
                self.particles.append([cx, cy, math.cos(angle) * speed, math.sin(angle) * speed, 1.6, color])
        for particle in self.particles:
            particle[0] += particle[2] * dt
            particle[1] += particle[3] * dt
            particle[3] += 35 * dt
            particle[4] -= dt
        self.particles = [particle for particle in self.particles if particle[4] > 0]
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(22, 44, 78, 250))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 20, 20)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        for x, y, _, __, life, color in self.particles:
            color = QColor(color)
            color.setAlphaF(min(1.0, life / 1.1))
            painter.fillRect(QRectF(int(x), int(y), 4, 4), color)

        # Fit a single line in logical pixels, including on high-DPI displays.
        text = "Happy Birthday, Jackie!"
        font = QFont("Segoe UI")
        font.setBold(True)
        font.setPixelSize(30)
        while font.pixelSize() > 8 and QFontMetricsF(font).horizontalAdvance(text) > max(1, self.width() - 40):
            font.setPixelSize(font.pixelSize() - 1)
        painter.setFont(font)
        painter.setPen(QColor("#eef8ff"))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        title_y = self.height() * .13
        painter.drawText(QRectF(16, title_y, max(1, self.width() - 32), 54), Qt.AlignmentFlag.AlignCenter, text)

        sprite_size = int(min(226, self.width() - 48, self.height() * .57))
        if sprite_size > 0 and not self.sprite.isNull():
            pixmap = self.sprite.scaled(sprite_size, sprite_size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
            painter.drawPixmap((self.width() - pixmap.width()) // 2, int(self.height() * .35), pixmap)
        painter.end()

    def mousePressEvent(self, event):
        self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.timer.stop()
        if not self._closed:
            self._closed = True
            callback, self.on_close = self.on_close, None
            if callback:
                callback()
        super().closeEvent(event)
