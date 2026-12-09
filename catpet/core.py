"""Deterministic pet behavior, independent of Qt and wall-clock changes."""
from dataclasses import dataclass, field
from datetime import date, datetime

HAPPY_TEXT = [
    "(=^.^=)", "/\\_/\\\n( ^.^ )", "(=^o^=)", "(=^_^=)",
    " /\\_/\\\n(= ^w^ =)\n  /   \\", "(=^.-=) *", "(= >w< =) !", "(= ^3^ =) <3",
]
ANNOYED_TEXT = [
    "... (= -.- =)", "/\\_/\\\n( -.- ) ...", "(= -_- =) ...",
    " /\\_/\\\n(= >.< =)\n  ...", "(= -w- =) ...",
]
FEED_TEXT = [
    "开动！\n /\\_/\\\n(= ^o^ =)\n  / >o  [___]",
    "好吃。\n /\\_/\\\n(= ^w^ =)\n  / ><>  [___]",
    "再嚼一口。\n(= >w< =)\n / >o   [___]",
    "收下啦！\n(= ^3^ =)\n / ><>  [___]",
]
MEAL_TEXT = {
    "lunch": [
        "午饭时间，开饭啦！\n /\\_/\\\n(= ^o^ =)  [___]",
        "到午饭点啦。\n(= ^w^ =)\n / ><>  [___]",
        "午饭一起吃？\n /\\_/\\\n(= ^.^ =)  [___]",
    ],
    "dinner": [
        "晚饭时间到！\n /\\_/\\\n(= ^o^ =)  [___]",
        "开饭啦，晚饭吃什么？\n(= ^w^ =)\n / >o   [___]",
        "晚饭点啦。\n /\\_/\\\n(= >w< =)  [___]",
    ],
}


@dataclass
class MealScheduler:
    """Observe local meal minutes; hold only today's notices while the UI is busy.

    Nothing is caught up on an ordinary launch after a meal minute. Persisted
    tokens supplied by the controller make a restart in that minute idempotent.
    """
    pending: list[str] = field(default_factory=list)

    def observe(self, now: datetime, sent=()):
        prefix = now.date().isoformat() + "@"
        self.pending = [key for key in self.pending if key.startswith(prefix) and key not in sent]
        slot = {12: "lunch", 18: "dinner"}.get(now.hour) if now.minute == 0 else None
        if slot:
            key = prefix + slot
            if key not in sent and key not in self.pending:
                self.pending.append(key)

    def next_due(self, now: datetime, sent=()) -> str | None:
        self.observe(now, sent)
        return self.pending[0] if self.pending else None

    def mark_sent(self, key: str):
        self.pending = [item for item in self.pending if item != key]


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
        return "有强降雨或雷雨。"
    if temperature >= 35:
        return "高温，注意补水。"
    if temperature <= 5:
        return "低温，注意保暖。"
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
