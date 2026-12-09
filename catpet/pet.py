import math
import random
import time
from pathlib import Path
from PySide6.QtCore import Qt, QPoint, QRect, QRectF, Signal
from PySide6.QtGui import QPixmap, QPainter, QColor, QFont, QRegion, QTransform, QFontMetrics, QPolygon, QPen
from PySide6.QtWidgets import QWidget, QApplication


class Sprites:
    def __init__(self, folder: Path, size=170):
        atlas = QPixmap(str(folder / "atlas.png"))
        if atlas.isNull(): raise RuntimeError("缺少猫猫素材 assets/atlas.png")
        # Hand-verified cell regions of the generated atlas (1774 x 887).
        regions = {
            "idle": (12, 65, 438, 407), "reading": (463, 10, 425, 462),
            "worried": (914, 62, 420, 410), "birthday": (1340, 10, 434, 462),
            "sleep": (8, 550, 443, 300), "walk0": (453, 477, 434, 373),
            "walk1": (889, 477, 445, 373), "walk2": (1334, 477, 440, 383),
        }
        self.originals = {}
        for name, rect in regions.items():
            pix = atlas.copy(*rect)
            bounds = QRegion(pix.mask()).boundingRect()
            self.originals[name] = pix.copy(bounds)
        expressions = QPixmap(str(folder / "expressions-v2.png"))
        if expressions.isNull(): raise RuntimeError("缺少猫猫表情图集")
        for i, name in enumerate(("happy", "surprised", "blink", "annoyed")):
            # Four matching expressions, rather than mixing the old, larger drawings.
            left, top = (i % 2) * expressions.width() // 2, (i // 2) * expressions.height() // 2
            right, bottom = ((i % 2)+1) * expressions.width() // 2, ((i // 2)+1) * expressions.height() // 2
            pix = expressions.copy(left, top, right-left, bottom-top)
            self.originals[name] = pix.copy(QRegion(pix.mask()).boundingRect())
        self.resize(size)

    def resize(self, size):
        if not isinstance(size, int) or isinstance(size, bool) or not 120 <= size <= 240:
            size = 170
        self.size = size
        self.body_height = round(size * self.originals["idle"].height() / self.originals["idle"].width())
        self.images = {}
        for name, pix in self.originals.items():
            # One shared body box and foot anchor; only accessories extend above it.
            height = self.body_height
            if name in ("reading", "birthday"): height = round(height * 1.20)
            elif name == "sleep": height = round(height * .62)
            elif name.startswith("walk"): height = round(height * .94)
            scaled = pix.scaled(size, height, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
            self.images[name] = scaled
            self.images[name + "_right"] = scaled.transformed(QTransform().scale(-1, 1), Qt.TransformationMode.FastTransformation)

    def get(self, name, right=False):
        return self.images[name + ("_right" if right else "")]


class PetWidget(QWidget):
    tapped = Signal()
    drag_started = Signal()
    dropped = Signal()
    context_requested = Signal(QPoint)
    moved = Signal()

    def __init__(self, sprites):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("猫猫")
        self.sprites = sprites
        self.setFixedSize(sprites.size + 64, sprites.body_height + 90)
        self.visual, self.phase, self.right = "idle", 0.0, False
        self.press_pos = None; self.dragging = False; self.last_mask = None
        self.flowers = []
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def set_size(self, size):
        self.sprites.resize(size); self.setFixedSize(self.sprites.size + 64, self.sprites.body_height + 90)
        self.last_mask = None; self.update()

    def set_frame(self, visual, phase, right=False):
        self.visual, self.phase, self.right = visual, phase, right
        self.update()

    def frame(self):
        visual = self.visual
        if visual == "walk": visual = "walk" + str((0, 1, 2, 1)[int(self.phase * 7) % 4])
        elif visual == "idle" and self.phase % 5.8 > 5.63: visual = "blink"
        pix = self.sprites.get(visual, self.right and self.visual == "walk")
        y = self.height() - pix.height() - 1
        if self.visual == "sleep": y -= int((math.sin(self.phase * 2) + 1) * 1.2)
        return pix, (self.width() - pix.width()) // 2, y, visual

    def bloom(self):
        now = time.monotonic()
        # Small, animated pixel flowers; positions use normalized body coordinates.
        for i in range(6):
            side = -1 if i % 2 == 0 else 1
            self.flowers.append((side, random.uniform(.22, .83), now + i*.07,
                                 random.choice(("#a4cfe7", "#f2bfcf", "#c1dcae"))))
        self.flowers = self.flowers[-18:]
        self.update()

    def paintEvent(self, event):
        pix, x, y, name = self.frame()
        painter = QPainter(self); painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.drawPixmap(x, y, pix)
        now = time.monotonic()
        self.flowers = [flower for flower in self.flowers if now-flower[2]<2.3]
        key = (name, self.right, x, y, self.sprites.size, self.visual == "sleep")
        region = QRegion(pix.mask()).translated(x, y)
        if self.visual == "sleep": region |= QRegion(self.width() - 82, y - 52, 78, 65)
        for side, level, born, color in self.flowers:
            age = now-born
            if age<0: continue
            fx = round(self.width()/2 + side*(self.sprites.size*.42+8) + math.sin(age*3)*5)
            fy = round(self.height()-self.sprites.body_height*level-age*25-15)
            c = QColor(color); c.setAlphaF(min(1., max(0., (2.3-age)/.8)))
            painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(c)
            for dx,dy in ((-5,0),(5,0),(0,-5),(0,5)):
                painter.drawRect(fx+dx-2,fy+dy-2,5,5)
            center=QColor("#fff1b9"); center.setAlpha(c.alpha()); painter.setBrush(center)
            painter.drawRect(fx-2,fy-2,5,5)
            region |= QRegion(fx-8,fy-8,17,17)
        if key != self.last_mask or self.flowers or getattr(self,"had_flowers",False):
            self.setMask(region); self.last_mask=key
        self.had_flowers = bool(self.flowers)
        if self.visual == "sleep":
            for i in range(3):
                fraction = (self.phase * 0.45 + i / 3) % 1
                painter.setPen(QColor(93, 140, 171, int(230 * (1 - fraction))))
                font = QFont("Segoe UI", 10 + i * 3); font.setBold(True); painter.setFont(font)
                painter.drawText(QPoint(self.width() - 68 + i * 20, y + 8 - int(fraction * 45)), "z" if i == 0 else "Z")
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.press_pos = event.globalPosition().toPoint(); self.start_pos = self.pos(); self.dragging = False
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif event.button() == Qt.MouseButton.RightButton:
            self.context_requested.emit(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event):
        if self.press_pos is None: return
        delta = event.globalPosition().toPoint() - self.press_pos
        if not self.dragging and delta.manhattanLength() >= QApplication.startDragDistance():
            self.dragging = True; self.drag_started.emit()
        if self.dragging:
            self.move(self.start_pos + delta); self.moved.emit()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.press_pos is None: return
        if self.dragging: self.dropped.emit()
        else: self.tapped.emit()
        self.press_pos = None; self.dragging = False; self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self, event):
        # Qt substitutes the second press in a double-click; count both taps.
        self.mousePressEvent(event)


class Bubble(QWidget):
    activated = Signal()

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.text = ""; self.setFixedSize(220, 82)

    def set_text(self, text):
        self.text=text
        self.text_font=QFont("Consolas" if text.isascii() else "Microsoft YaHei UI")
        self.text_font.setPixelSize(15 if text.isascii() else 13)
        metrics=QFontMetrics(self.text_font)
        width=min(248, max(154, max((metrics.horizontalAdvance(line) for line in text.splitlines()), default=0)+36))
        bounds=metrics.boundingRect(QRect(0,0,width-32,600), Qt.TextFlag.TextWordWrap, text)
        self.setFixedSize(width,max(64,bounds.height()+42))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        w,h=self.width(),self.height()-12
        polygon=QPolygon([QPoint(10,2),QPoint(w-10,2),QPoint(w-10,6),QPoint(w-3,6),
                          QPoint(w-3,h-6),QPoint(w-10,h-6),QPoint(w-10,h),
                          QPoint(w//2+10,h),QPoint(w//2+10,h+5),QPoint(w//2+5,h+5),
                          QPoint(w//2+5,h+10),QPoint(w//2,h+10),QPoint(w//2,h),
                          QPoint(10,h),QPoint(10,h-6),QPoint(3,h-6),QPoint(3,6),QPoint(10,6)])
        p.setPen(QPen(QColor("#6994b3"),2)); p.setBrush(QColor("#f6fbff")); p.drawPolygon(polygon)
        p.setPen(QColor("#365974")); p.setFont(getattr(self,"text_font",QFont("Consolas",11)))
        p.drawText(QRect(14, 9, w-28, h-17), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.text)
        p.end()

    def mousePressEvent(self, event):
        self.activated.emit()
