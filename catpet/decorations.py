"""Small code-native pixel ornaments and completion effects."""
import math
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QColor, QRegion, QPen, QPolygon

PIXELS = {
    "bow": (
        "oo.......oo", "oboo...oobo", "obbbobobbbo", "obbbobobbbo",
        "obbbobobbbo", "oboo...oobo", "oo.......oo",
    ),
    "star": (
        "....o....", "...oyo...", "...oyo...", "oooyyyooo", "oyyyyyyyo",
        ".oyyyyyo.", "..oyyyo..", ".oyyoyyo.", ".ooo.ooo.",
    ),
    "birthday": (
        ".......ww........", "......wwww.......", ".......ww........",
        ".......oo........", "......oyyo.......", "......oyyo.......",
        ".....oyyyyo......", ".....oyrrro......", "....oyrrryyo.....",
        "....orrryyyo.....", "...orryyyyyyo....", "...oyyyyyyyyo....",
        "..oyyyyyrrryyo...", "..oyyrrrrrryyo...", ".oyrrrrryyyyyyo..",
        ".orrryyyyyyyyyo..", "oyyyyyyyyyyyyyyo.", "oooooooooooooooo.",
    ),
}
PALETTE = {"o": "#533b3c", "b": "#8bb9dd", "y": "#ffd76c", "r": "#ee9065", "w": "#fffbeb"}


def draw_accessory(painter, accessory, pix, x, y, name, right, size):
    if accessory not in PIXELS or name == "birthday": return QRegion()
    # Coordinates are relative to the head, accounting for the thinking bubble
    # in reading frames and the lower head of the lying-down pose.
    hx, hy = (.35, .145)
    if name == "reading": hx, hy = (.35, .29)
    elif name == "sleep": hx, hy = (.32, .22)
    elif name.startswith("walk"): hx, hy = (.32, .14)
    if accessory == "bow": hx -= .16; hy += .015
    elif accessory == "star": hx += .17; hy += .055
    mirrored = right and name.startswith("walk")
    if mirrored: hx = 1 - hx
    rows = PIXELS[accessory]
    unit = size / 85
    width, height = max(map(len, rows)) * unit, len(rows) * unit
    left = round(x + pix.width()*hx - width/2)
    top = round(y + pix.height()*hy - height)
    region = QRegion()
    for row, cells in enumerate(rows):
        for column, cell in enumerate(cells):
            if cell == ".": continue
            col = len(cells)-1-column if mirrored else column
            px, py = left + round(col*unit), top + round(row*unit)
            w = round((col+1)*unit)-round(col*unit)
            h = round((row+1)*unit)-round(row*unit)
            painter.fillRect(px, py, w, h, QColor(PALETTE[cell]))
            region |= QRegion(px, py, w, h)
    return region


def draw_completion(painter, age, width, height, size, body_height):
    region = QRegion()
    if not 0 <= age < 2.6: return region
    center_x, center_y = width/2, height-body_height*.68
    for i in range(7):
        if age > 1.6: break
        angle = -math.pi + i*math.pi/6
        radius = size*.34 + age*19
        x = round(center_x + math.cos(angle)*radius)
        y = round(center_y + math.sin(angle)*radius - age*10)
        color = QColor("#e6b955" if i%2 else "#8bb9dd")
        color.setAlphaF(max(0., min(1., (1.6-age)/.5)))
        painter.fillRect(x-2,y-7,4,14,color)
        painter.fillRect(x-7,y-2,14,4,color)
        region |= QRegion(x-7,y-7,14,14)
    if age >= .65:
        # A drawn check, not a font glyph, so it works on every recipient PC.
        x = min(width-35, round(center_x+size*.35))
        y = round(height-body_height*.86 - min(1.,(age-.65)*4)*6)
        color = QColor("#689dbe"); color.setAlphaF(min(1.,(2.6-age)/.4))
        painter.fillRect(x+3,y,24,30,color); painter.fillRect(x,y+3,30,24,color)
        painter.setPen(QPen(QColor("#ffffff"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        painter.drawPolyline(QPolygon([QPoint(x+7,y+15),QPoint(x+13,y+21),QPoint(x+24,y+9)]))
        region |= QRegion(x,y,30,30)
    return region


def draw_paw_visit(painter, outcome, age, height, size):
    """Two tiny pixel hands meet beside the cat; never stretch its sprite."""
    if not 0 <= age < 3: return QRegion()
    unit = size / 170
    ground = height - round(27 * unit)
    region = QRegion()

    def box(x, y, w, h, color):
        nonlocal region
        rect = (round(x * unit), ground + round(y * unit), max(1, round(w * unit)), max(1, round(h * unit)))
        painter.fillRect(*rect, QColor(color))
        region |= QRegion(*rect)

    # The offered hand is a deliberately small, blue-sleeved pixel drawing.
    box(4, 4, 12, 8, "#6198bd"); box(14, 1, 17, 11, "#b68f81")
    box(15, 2, 16, 8, "#f5d4bf"); box(26, -2, 5, 4, "#f5d4bf")
    progress = min(1., age / .75)
    if age > 2.25: progress = max(0., (3-age)/.75)
    distance = 21 if outcome == "touch" else 6 if outcome == "curious" else -5
    px = 49 - round(distance * progress)
    py = -10 - (2 if outcome == "curious" else 0)
    box(px + 3, py, 12, 3, "#533b3c")
    box(px, py + 3, 18, 10, "#533b3c")
    box(px + 3, py + 13, 12, 3, "#533b3c")
    box(px + 3, py + 3, 12, 10, "#d4d2d2")
    box(px + 5, py + 6, 2, 2, "#e6aeb8"); box(px + 11, py + 6, 2, 2, "#e6aeb8")
    box(px + 7, py + 9, 4, 3, "#e6aeb8")
    return region
