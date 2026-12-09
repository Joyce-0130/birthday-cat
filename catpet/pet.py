import math
from pathlib import Path
from PySide6.QtCore import Qt, QPoint, QRect, QRectF, Signal
from PySide6.QtGui import QPixmap, QPainter, QColor, QFont, QRegion, QTransform
from PySide6.QtWidgets import QWidget, QApplication


class Sprites:
    def __init__(self, folder: Path, size=210):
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
        for name in ("happy", "blink", "annoyed"):
            pix = QPixmap(str(folder / (name + ".png")))
            if pix.isNull(): raise RuntimeError("缺少猫猫表情：" + name)
            self.originals[name] = pix.copy(QRegion(pix.mask()).boundingRect())
        self.resize(size)

    def resize(self, size):
        self.size = size
        self.images = {}
        for name, pix in self.originals.items():
            # Keep the cat's width stable, allowing the hat / thought cloud extra headroom.
            limit = round(size * 1.08) if name in ("reading", "birthday") else size
            scaled = pix.scaled(size, limit, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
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
        self.setWindowTitle("生日猫猫")
        self.sprites = sprites
        self.setFixedSize(sprites.size + 24, sprites.size + 55)
        self.visual, self.phase, self.right = "idle", 0.0, False
        self.press_pos = None; self.dragging = False; self.last_mask = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip("点击摸摸 · 拖动换位置 · 右键菜单")

    def set_size(self, size):
        self.sprites.resize(size); self.setFixedSize(size + 24, size + 55)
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
        if self.visual == "happy": y -= int(abs(math.sin(self.phase * 9)) * 5)
        if self.visual == "sleep": y -= int((math.sin(self.phase * 2) + 1) * 1.2)
        return pix, (self.width() - pix.width()) // 2, y, visual

    def paintEvent(self, event):
        pix, x, y, name = self.frame()
        painter = QPainter(self); painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.drawPixmap(x, y, pix)
        key = (name, self.right, x, y, self.sprites.size, self.visual == "sleep")
        if key != self.last_mask:
            region = QRegion(pix.mask()).translated(x, y)
            if self.visual == "sleep": region |= QRegion(self.width() - 78, y - 52, 78, 65)
            self.setMask(region); self.last_mask = key
        if self.visual == "sleep":
            for i in range(3):
                fraction = (self.phase * 0.45 + i / 3) % 1
                painter.setPen(QColor(139, 122, 157, int(230 * (1 - fraction))))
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
        self.text = ""; self.setFixedSize(262, 90)

    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor("#d8c7dc")); p.setBrush(QColor("#fffbf6"))
        p.drawRoundedRect(QRectF(1, 1, self.width()-2, self.height()-10), 15, 15)
        p.setPen(QColor("#796183")); p.setFont(QFont("Segoe UI", 12))
        p.drawText(QRect(12, 7, self.width()-24, self.height()-22), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.text)
        p.end()

    def mousePressEvent(self, event):
        self.activated.emit()
