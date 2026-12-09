"""Local matching of explicit task keywords; no inference from private journals."""
import re
import unicodedata

# English aliases require a token boundary. A course number may follow a token:
# PHYS101 / COMP1021 / CS50 / PY3. Chinese text may touch an English keyword.
ALIASES = {
    "engineering": ("engineering", "engineer", "engg", "engr", "eng", "工程"),
    "physics": ("physics", "phys", "phy", "物理"),
    "math": ("mathematics", "maths", "math", "数学", "數學"),
    "computing": ("computer science", "computer", "computing", "compsci", "comp", "cse", "cs", "c.s.", "计算机", "計算機", "计算科学", "計算科學", "電腦", "电脑"),
    "python": ("python", "py"),
    "assignment": ("assignments", "assignment", "assign", "assgn", "assgmt", "asgmt", "asgnmt", "assignmt", "assn", "asgn", "asmt", "asg", "homework", "hw", "作业", "作業", "功课", "功課"),
}


def _pattern(alias):
    if alias.isascii():
        word = re.escape(alias).replace(r"\ ", r"\s+")
        return re.compile(r"(?<![a-z0-9])" + word + r"(?:\d{1,4}[a-z]?)?(?![a-z0-9])")
    return re.compile(re.escape(alias))


PATTERNS = {topic: tuple(_pattern(alias) for alias in aliases) for topic, aliases in ALIASES.items()}


def task_topic(title, notes=""):
    """Specific subjects win over generic homework; otherwise first mention wins."""
    text = unicodedata.normalize("NFKC", (title or "") + "\n" + (notes or "")).casefold()
    found = []
    for topic, patterns in PATTERNS.items():
        offsets = [match.start() for pattern in patterns if (match := pattern.search(text))]
        if offsets: found.append((topic == "assignment", min(offsets), topic))
    return min(found)[2] if found else None


TASK_LINES = {
    "engineering": {
        "saved": (
            "工程项目？\n本喵先戴好眼镜。\n纸箱结构是我的专长。",
            "工程师开工了。\n我的工位就设在旁边，\n主要负责观察。",
            "这份工程任务收到了。\n我先画个草图……\n怎么画成鱼了。",
        ),
        "completed": (
            "工程验收通过。\n本喵盖章：\n可以收工了。",
            "这项工程完成啦。\n我负责的部分：\n全程没有踩到图纸。",
            "工程师收工，\n猫猫也收工。\n我刚才真的有在看。",
        ),
    },
    "physics": {
        "saved": (
            "物理题呀。\n我先研究一下\n为什么爪子总想躺平。",
            "物理任务已收到。\n惯性我很熟：\n躺下就不想动。",
            "让我看看物理。\n如果题目里有小球，\n先别让它滚走。",
        ),
        "completed": (
            "物理这关过啦。\n现在我只想研究\n枕头的支撑力。",
            "题算完了，\n小球可以停下来了。\n猫猫也是。",
            "物理任务完成。\n本喵的庆祝方式：\n做一次自由躺下。",
        ),
    },
    "math": {
        "saved": (
            "数学？让我数数。\n四只爪子加一条尾巴……\n暂时够用。",
            "数学任务收好啦。\n我先把橡皮看住，\n不保证完全不碰。",
            "这些符号有点眼熟。\n本喵先戴上眼镜，\n看起来就会一点了。",
        ),
        "completed": (
            "数学算完啦。\n本喵核对了一下：\n休息的位置还在。",
            "从数学符号里出来了！\n现在可以数点别的，\n比如小鱼干。",
            "这道数学关卡结束。\n我给结尾画个勾，\n这次不是根号。",
        ),
    },
    "computing": {
        "saved": (
            "计算机任务收到。\n本喵进入观察模式，\n先不坐键盘。",
            "又要和电脑商量了？\n我在旁边听着。\n看不懂也会点头。",
            "计算机研究员就位。\n简称猫猫。\n眼镜已经戴好了。",
        ),
        "completed": (
            "计算机任务完成。\n本喵执行下一步：\n趴下。",
            "这项计算机任务\n顺利收尾啦。\n键盘暂时归你休息。",
            "任务已完成。\n猫猫进程切换为：\n悠闲待机。",
        ),
    },
    "python": {
        "saved": (
            "Python？\n我确认一下，\n这次没有真的蛇吧。",
            "Python 任务收到。\n你写代码，\n我负责盯住缩进。",
            "又来研究 Python 啦。\n本喵先坐好，\n不往键盘上加空格。",
        ),
        "completed": (
            "Python 写完啦。\n那条不会爬的蛇，\n今天先放过它。",
            "这份 Python 收工。\n本喵也缩进一下，\n缩进自己的窝里。",
            "Python 任务完成！\n下一行写什么？\n本喵投午觉一票。",
        ),
    },
    "assignment": {
        "saved": (
            "又一份作业。\n让我戴上眼镜……\n我负责在旁边陪坐。",
            "作业先收在这里。\n纸角归你，\n我这次不咬。",
            "作业已收到。\n本喵把位置挪好，\n给你留点桌面。",
        ),
        "completed": (
            "作业收尾啦。\n小星星已经就位，\n本喵负责撒。",
            "又划掉一份作业。\n我也伸个懒腰，\n假装刚刚出了力。",
            "作业这关过了。\n这一枚勾，\n由猫猫郑重画下。",
        ),
    },
}
