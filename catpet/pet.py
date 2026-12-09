import math
import random
import time
from pathlib import Path
from PySide6.QtCore import Qt, QPoint, QRect, QRectF, Signal
from PySide6.QtGui import QPixmap, QPainter, QColor, QFont, QRegion, QTransform, QFontMetrics, QPolygon, QPen, QBitmap
from PySide6.QtWidgets import QWidget, QApplication
from .decorations import draw_accessory, draw_completion, draw_paw_visit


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
            # Ignore nearly invisible generated edge noise when anchoring feet.
            # Dithered masks otherwise turn stray alpha into floating padding.
            bounds = QRegion(QBitmap.fromImage(pix.toImage().createAlphaMask(Qt.ImageConversionFlag.ThresholdDither))).boundingRect()
            self.originals[name] = pix.copy(bounds)
        expressions = QPixmap(str(folder / "expressions-v4.png"))
        if expressions.isNull(): raise RuntimeError("缺少猫猫表情图集")
        # Animate the generated face on ONE unchanged cat, rather than swapping
        # separately drawn ears, head outlines, tails and bodies. The source
        # patch includes BOTH WHOLE cheeks, not a crop through their middles.
        # No color-key holes: those combined two different face drawings.
        self.expression_rect = QRect(12, 107, 251, 102)
        self.expression_clip = QRegion(16, 107, 234, 91)
        for i, name in enumerate(("happy", "surprised", "blink", "annoyed")):
            left, top = (i % 2) * expressions.width() // 2, (i // 2) * expressions.height() // 2
            face = expressions.copy(left + 70, top + 206, 405, 165)
            face = face.scaledToWidth(self.expression_rect.width(), Qt.TransformationMode.FastTransformation)
            # The curved head outline touches the source crop's outer edges.
            # Exclude that edge-connected component, leaving eyes/mouth intact;
            # the destination already has the canonical head silhouette.
            im = face.toImage()
            w, h = im.width(), im.height()
            dark = set()
            for yy in range(h):
                for xx in range(w):
                    c = im.pixelColor(xx, yy)
                    if c.alpha() > 100 and c.red() < 130 and c.green() < 100 and c.blue() < 100:
                        dark.add((xx, yy))
            boundary = {pt for pt in dark if pt[0] in (0, w-1) or pt[1] in (0, h-1)}
            queue = list(boundary)
            for xx, yy in queue:
                for pt in ((xx-1,yy),(xx+1,yy),(xx,yy-1),(xx,yy+1)):
                    if pt in dark and pt not in boundary:
                        boundary.add(pt); queue.append(pt)
            clip = QRegion(self.expression_clip)
            for xx, yy in boundary:
                clip -= QRegion(xx+self.expression_rect.x(), yy+self.expression_rect.y(), 1, 1)
            # Do not paste a rectangular block of slightly different grey fur
            # onto the forehead. Keep the existing fur wherever both drawings
            # contain only grey background; expression/cheek pixels still draw.
            neutral = self.originals["idle"].toImage()
            for yy in range(h):
                run = None
                for xx in range(w+1):
                    keep = False
                    if xx < w:
                        new = im.pixelColor(xx, yy)
                        old = neutral.pixelColor(xx+self.expression_rect.x(), yy+self.expression_rect.y())
                        grey = lambda c: 150 < c.red() < 235 and abs(c.red()-c.green())<10 and abs(c.red()-c.blue())<10
                        keep = grey(new) and grey(old)
                    if keep and run is None: run = xx
                    elif not keep and run is not None:
                        clip -= QRegion(run+self.expression_rect.x(), yy+self.expression_rect.y(), xx-run, 1)
                        run = None
            pix = self.originals["idle"].copy()
            painter = QPainter(pix)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
            painter.setClipRegion(clip)
            painter.drawPixmap(self.expression_rect.topLeft(), face)
            painter.end()
            self.originals[name] = pix
        # Measured head spans in the source atlas. Accessories, the cake and
        # different poses are deliberately excluded from this scale reference.
        self.head_widths = {"idle": 292, "reading": 290, "worried": 295,
                            "birthday": 288, "sleep": 284,
                            "walk0": 280, "walk1": 276, "walk2": 280}
        self.head_widths.update({name: 292 for name in ("happy", "surprised", "blink", "annoyed")})
        self.resize(size)

    def resize(self, size):
        if not isinstance(size, int) or isinstance(size, bool) or not 120 <= size <= 240:
            size = 170
        self.size = size
        self.body_height = round(size * self.originals["idle"].height() / self.originals["idle"].width())
        self.images = {}
        for name, pix in self.originals.items():
            scale = size / self.originals["idle"].width() * 292 / self.head_widths[name]
            width = max(1, round(pix.width() * scale))
            scaled = pix.scaledToWidth(width, Qt.TransformationMode.FastTransformation)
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
        self.snack_started = None
        self.completion_started = None
        self.paw_started = None
        self.paw_outcome = "touch"
        self.accessory = "none"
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

    def snack(self):
        """A short bowl/crumb animation; feeding never accumulates a score."""
        self.snack_started = time.monotonic()
        self.bloom()
        self.update()

    def celebrate_task(self):
        self.completion_started = time.monotonic()
        self.update()

    def reach(self, outcome):
        self.paw_outcome = outcome
        self.paw_started = time.monotonic()
        self.update()

    def wear(self, accessory):
        self.accessory = accessory
        self.last_mask = None
        self.update()

    def paintEvent(self, event):
        pix, x, y, name = self.frame()
        painter = QPainter(self); painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.drawPixmap(x, y, pix)
        now = time.monotonic()
        self.flowers = [flower for flower in self.flowers if now-flower[2]<2.3]
        key = (name, self.right, x, y, self.sprites.size, self.visual == "sleep")
        region = QRegion(pix.mask()).translated(x, y)
        region |= draw_accessory(painter, self.accessory, pix, x, y, name, self.right, self.sprites.size)
        reaching = self.paw_started is not None and now-self.paw_started < 3
        if reaching:
            region |= draw_paw_visit(painter, self.paw_outcome, now-self.paw_started, self.height(), self.sprites.size)
        else:
            self.paw_started = None
        completing = self.completion_started is not None and now-self.completion_started < 2.6
        if completing:
            region |= draw_completion(painter, now-self.completion_started, self.width(), self.height(), self.sprites.size, self.sprites.body_height)
        else:
            self.completion_started = None
        feeding = self.snack_started is not None and now - self.snack_started < 3.6
        if feeding:
            age = now - self.snack_started
            bx, by = x + round(pix.width() * .16), self.height() - 18
            painter.setPen(Qt.PenStyle.NoPen)
            painter.fillRect(bx - 18, by, 36, 4, QColor("#477c9f"))
            painter.fillRect(bx - 15, by + 4, 30, 8, QColor("#a8d6ee"))
            painter.fillRect(bx - 10, by + 12, 20, 3, QColor("#477c9f"))
            for j in range(3):
                if age < 2.8 - j * .5:
                    painter.fillRect(bx - 11 + j * 8, by - 4, 6, 4, QColor("#bd8856"))
            # Pixel crumbs drift toward the mouth, without deforming the cat.
            progress = (age * 1.5) % 1
            cx = bx + int(progress * 15)
            cy = by - 7 - int(progress * self.sprites.body_height * .42)
            painter.fillRect(cx, cy, 4, 4, QColor("#bd8856"))
            region |= QRegion(bx - 20, by - self.sprites.body_height, 50, self.sprites.body_height + 16)
        elif self.snack_started is not None:
            self.snack_started = None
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
        if key != self.last_mask or self.flowers or getattr(self,"had_flowers",False) or feeding or getattr(self,"had_snack",False) or completing or getattr(self,"had_completion",False) or reaching or getattr(self,"had_paw",False):
            self.setMask(region); self.last_mask=key
        self.had_flowers = bool(self.flowers)
        self.had_snack = feeding
        self.had_completion = completing
        self.had_paw = reaching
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
        self.text = ""; self.lines = []; self.setFixedSize(220, 82)

    def set_text(self, text):
        self.text=text
        self.lines = []
        for paragraph in text.splitlines() or [""]:
            # Keep ASCII art monospaced even below a Chinese meal reminder.
            font=QFont("Consolas" if paragraph.isascii() else "Microsoft YaHei UI")
            font.setPixelSize(15 if paragraph.isascii() else 13)
            metrics=QFontMetrics(font)
            line=""
            for character in paragraph:
                if line and metrics.horizontalAdvance(line+character)>212:
                    self.lines.append((line,font,metrics.height()+2)); line=""
                line+=character
            self.lines.append((line,font,metrics.height()+2))
        width=min(248, max(154, max(QFontMetrics(font).horizontalAdvance(line) for line,font,_ in self.lines)+36))
        self.setFixedSize(width,max(64,sum(height for _,_,height in self.lines)+36))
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
        p.setPen(QColor("#365974"))
        y=max(8,(h-sum(height for _,_,height in self.lines))//2)
        index = 0
        while index < len(self.lines):
            line,font,height = self.lines[index]
            if line.isascii():
                end = index + 1
                while end < len(self.lines) and self.lines[end][0].isascii(): end += 1
                block = self.lines[index:end]
                block_width = max(QFontMetrics(f).horizontalAdvance(t) for t,f,_ in block)
                left = (w-block_width)//2
                for text,row_font,row_height in block:
                    p.setFont(row_font)
                    p.drawText(QRect(left,y,w-left-14,row_height), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,text)
                    y += row_height
                index = end
            else:
                p.setFont(font)
                p.drawText(QRect(14,y,w-28,height), Qt.AlignmentFlag.AlignCenter,line)
                y += height
                index += 1
        p.end()

    def mousePressEvent(self, event):
        self.activated.emit()
