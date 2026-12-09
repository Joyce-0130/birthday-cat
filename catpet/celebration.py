import math
import random
import time
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QFont
from PySide6.QtWidgets import QWidget


class Celebration(QWidget):
    """Bounded, dismissible birthday overlay. Never runs at every ordinary launch."""
    def __init__(self, screen_rect, sprite, name="", on_close=None):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        width, height = min(760, screen_rect.width()), min(530, screen_rect.height())
        self.setGeometry(screen_rect.center().x()-width//2, screen_rect.center().y()-height//2, width, height)
        self.sprite = sprite; self.recipient = name; self.on_close = on_close
        self.started = time.monotonic(); self.last = self.started; self.particles = []; self.next_burst = 0
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(33)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def tick(self):
        now = time.monotonic(); elapsed = now - self.started; dt = min(0.08, now - self.last); self.last = now
        if elapsed > 13: self.close(); return
        if elapsed > self.next_burst and elapsed < 10:
            self.next_burst = elapsed + random.uniform(.35, .7)
            cx, cy = random.uniform(55, self.width()-55), random.uniform(55, self.height()*.48)
            color = random.choice(["#f4c576", "#f3aabb", "#c0b0e8", "#b7dbc6", "#fff1bc"])
            for _ in range(40):
                angle, speed = random.uniform(0, math.tau), random.uniform(30, 145)
                self.particles.append([cx, cy, math.cos(angle)*speed, math.sin(angle)*speed, 1.6, color])
        for particle in self.particles:
            particle[0] += particle[2]*dt; particle[1] += particle[3]*dt; particle[3] += 35*dt; particle[4] -= dt
        self.particles = [p for p in self.particles if p[4] > 0]; self.update()

    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(47, 36, 64, 242)); p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1), 30, 30)
        for x,y,_,__,life,color in self.particles:
            c = QColor(color); c.setAlphaF(min(1.0, life/1.1)); p.setBrush(c); p.drawEllipse(QRectF(x,y,4,4))
        p.setPen(QColor("#ead7f0")); p.setFont(QFont("Segoe UI", 11))
        p.drawText(QRectF(0,45,self.width(),35), Qt.AlignmentFlag.AlignCenter, "O C T O B E R   1 8")
        p.setPen(QColor("#fff5e3")); f = QFont("Microsoft YaHei UI", 30); f.setBold(True); p.setFont(f)
        p.drawText(QRectF(20,90,self.width()-40,65), Qt.AlignmentFlag.AlignCenter, "生日快乐！")
        p.setFont(QFont("Microsoft YaHei UI", 13)); p.setPen(QColor("#dac9df"))
        p.drawText(QRectF(20,160,self.width()-40,48), Qt.AlignmentFlag.AlignCenter, (self.recipient + "，" if self.recipient else "") + "愿你每天，都有小小的快乐。")
        pix = self.sprite.scaled(240,240,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.FastTransformation)
        p.drawPixmap((self.width()-pix.width())//2, 218, pix)
        p.setFont(QFont("Microsoft YaHei UI", 10)); p.setPen(QColor("#bbaaC8"))
        p.drawText(QRectF(0,self.height()-45,self.width(),30), Qt.AlignmentFlag.AlignCenter, "点击任意处或按 Esc 收起")
        p.end()

    def mousePressEvent(self, event): self.close()
    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape: self.close()
    def closeEvent(self, event):
        self.timer.stop()
        if self.on_close: self.on_close()
        super().closeEvent(event)
