"""Brief, playful schedule observations; no urgency scores or nagging."""
from datetime import date, timedelta

BUSY_THRESHOLD = 5
BUSY_LINES = (
    "{when}排了 {count} 件事？\n让我戴上眼镜……\n这份日程有点考验猫。",
    "{when}有 {count} 件待办。\n本喵已就位。\n负责陪坐，偶尔打个哈欠。",
    "{when}居然有 {count} 件事。\n我的爪子不够数了，\n借一下尾巴。",
    "{when}有 {count} 件事。\n摸鱼的位置替你留好了，\n休息时记得来坐。",
)


UNDATED_LINES = (
    "今天记下了 {count} 件待办。\n让我戴上眼镜……\n本喵负责陪坐。",
    "手边有 {count} 件事。\n我的爪子不够数了，\n借一下尾巴。",
    "今天记了 {count} 件事呀。\n我的计划只有一件：\n在旁边趴好。",
    "手边有 {count} 件待办。\n本喵已就位，\n可以慢慢看。",
)


def busy_line(day, count, today, choice=0, undated=0):
    if undated:
        return UNDATED_LINES[choice % len(UNDATED_LINES)].format(count=count)
    target = date.fromisoformat(day)
    if target == today:
        when = "今天"
    elif target == today + timedelta(days=1):
        when = "明天"
    else:
        when = (f"{target.year} 年 " if target.year != today.year else "") + f"{target.month} 月 {target.day} 日"
    return BUSY_LINES[choice % len(BUSY_LINES)].format(when=when, count=count)
