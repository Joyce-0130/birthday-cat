"""Deterministic pet behavior, independent of Qt and wall-clock changes."""
from dataclasses import dataclass
from datetime import date

HAPPY_TEXT = ["(=^-ω-^=)", "＞𐋣＜", "꜀(^. .^꜀  )꜆੭", "^. .^ ੭", "ᔦ ° ꒳ ° ᔨ ̖́-"]
ANNOYED_TEXT = ["...₌ᗜ ֊ ᗜ₌", ".../ᐠ - ˕ -マ Ⳋ"]


@dataclass
class PetState:
    mode: str = "center"
    last_interaction: float = 0.0
    asleep: bool = False
    last_tap: float = -100.0
    tap_count: int = 0
    reaction: str = ""
    reaction_until: float = 0.0
    reading: bool = False

    def interact(self, now: float):
        self.last_interaction = now
        self.asleep = False

    def set_mode(self, mode: str, now: float):
        if mode not in ("edge", "center"):
            raise ValueError(mode)
        self.mode = mode
        self.reading = False
        self.interact(now)

    def tap(self, now: float) -> str:
        self.interact(now)
        self.tap_count = self.tap_count + 1 if now - self.last_tap <= 1.5 else 1
        self.last_tap = now
        result = "annoyed" if self.tap_count >= 10 else "happy"
        self.react(result, now, 4.0 if result == "annoyed" else 1.7)
        return result

    def react(self, reaction: str, now: float, seconds: float):
        self.reaction, self.reaction_until = reaction, now + seconds

    def tick(self, now: float) -> bool:
        timeout = 120 if self.mode == "edge" else 60
        if not self.asleep and now - self.last_interaction >= timeout:
            self.asleep = True
            self.reading = False
            return True
        return False

    def visual(self, now: float) -> str:
        if self.asleep:
            return "sleep"
        if now < self.reaction_until:
            return self.reaction
        if self.reading:
            return "reading"
        return "walk" if self.mode == "edge" else "idle"


def birthday_due(today: date, celebrated_year: int | None) -> bool:
    return (today.month, today.day) == (10, 18) and celebrated_year != today.year


def weather_concern(temperature: float, code: int, precipitation: float = 0) -> str:
    if code in (65, 67, 82, 95, 96, 99) or precipitation >= 10:
        return "外面有强降雨或雷雨，出门记得带伞。"
    if temperature >= 35:
        return "今天好热，记得喝水、找阴凉处休息。"
    if temperature <= 5:
        return "今天有点冷，出门多穿一件。"
    return ""


def weather_label(code: int) -> str:
    if code == 0: return "晴"
    if code in (1, 2, 3): return "多云"
    if code in (45, 48): return "雾"
    if code in (51, 53, 55, 56, 57): return "毛毛雨"
    if code in (61, 63, 65, 66, 67): return "雨"
    if code in (71, 73, 75, 77, 85, 86): return "雪"
    if code in (80, 81, 82): return "阵雨"
    if code in (95, 96, 99): return "雷雨"
    return "天气变化中"
