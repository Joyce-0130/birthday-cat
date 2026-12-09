"""Offline character writing, based only on explicit moods and in-app events."""
from datetime import date

MOODS = {"": "心情（可选）", "happy": "开心", "calm": "平静", "tired": "有点累",
         "low": "低落", "mixed": "说不清"}
REPLIES = {
    "": "收好啦。我在这一页旁边留个爪印。",
    "happy": "这页有点亮，我也想在旁边晒一会儿。",
    "calm": "那我轻一点翻页。今天适合安静地趴着。",
    "tired": "这页我替你夹好了。剩下的空白可以明天再说。",
    "low": "嗯，我挪过来一点。不想说话也可以。",
    "mixed": "先原样收着吧。不用急着给今天下结论。",
}
STORIES = (
    "今天巡视了屏幕的最下面。没有发现入侵者，倒是发现自己的尾巴一直跟着我。",
    "研究了一下那个叫鼠标的东西。不会吱，也不给摸。名字起得很有迷惑性。",
    "决定找一块最舒服的地方睡觉。兜了一圈，还是刚才那块。调查结束。",
    "把一个小星星藏在爪子底下了。亮得睡不着，又把它放了回去。",
    "今天想练习严肃的表情。保持了三秒，耳朵先露馅了。",
    "窗边好像有风。我没有窗边，所以假装桌面这头就是窗边。",
    "给自己的尾巴起了一个名字。它没有回应，可能还在考虑。",
    "走到屏幕边上，又走回来。这不叫没事做，这叫确认世界还在。",
    "今天的计划是发呆。执行到一半睡着了。计划稍有变动。",
    "认真看了一会儿日历。人类给每一天都编了号码，好像怕日子走丢。",
    "想把云装进一个小盒子。盒子还没找到，先在脑袋里装一下。",
    "发现闭上眼睛也能认出自己的窝。看来我的方向感比想象中好。",
    "把耳朵竖起来，听见了一点安静。这个声音很适合收藏。",
    "今天尝试数自己的胡须。数到一半打了个喷嚏，改天再算。",
    "有个像素看起来很适合坐。我坐了。评价：小，但够用。",
    "想学人类写很长的日记。写到这里爪子就困了，明天再展示实力。",
    "今天没有特别的新闻。尾巴很好，耳朵也很好。就写这些。",
    "如果把午觉分成几小段，是不是就能多睡几次？我觉得值得试试。",
    "发现盯着一个地方很久，它也不会变成小鱼。还好我有耐心。",
    "整理了一下不存在的抽屉。里面有两片云，还有一个没想完的问题。",
    "想给屏幕最左边和最右边牵根线。后来想了想，走过去就好了。",
    "今天用爪子比了个勾。写得有点像鱼钩，但意思到了。",
    "听说人类会把事情写下来才放心。我把尾巴圈住，也有类似的效果。",
    "梦见自己长成了很大一只猫。醒来还是这个大小，刚好不用换窝。",
    "在一页空白上坐了一会儿。现在它是一页被猫坐过的空白。",
    "把今天的小发现藏进这里了。至于是什么，我忘了。可能是午觉。",
    "今天努力做到走路不发出声音。很成功，因为我本来就没开声音。",
    "盯着一朵小花看了很久。它没有工作，我也没有。我们相处得不错。",
    "突然想知道星星会不会掉毛。这个问题有点远，先记下来。",
    "打算给自己的日记配一张插画。画了个圆，决定称它为猫的背影。",
    "试着站得特别端正。尾巴有自己的想法，只能先随它。",
)


def choose_story(day):
    # Deterministic daily rotation; saved on first visit, never rewritten on restart.
    return STORIES[date.fromisoformat(day).toordinal() % len(STORIES)]


TASK_NOTES = (
    "看见你给待办打了勾。我在旁边撒了几颗星星，算是猫爪盖章。",
    "你划掉了一件事。我也伸了个懒腰，假装刚刚出了力。",
    "小星星已经就位。这件事的收尾仪式，由本喵负责。",
)


def cat_timeline(store, day):
    """Chronological observations, not categories. Unknown legacy times stay unknown."""
    story = store.cat_story(day)
    items = [{"at": store.cat_story_time(day), "kind": "story", "text": story, "order": 0}]
    completed = 0
    for event in store.events(day):
        kind = event["kind"]
        if kind == "adopted":
            text = "今天从一个箱子里探出了头。有人给我取了名字。这个地方，好像可以住下来。"
        elif kind == "task":
            text = TASK_NOTES[completed % len(TASK_NOTES)]
            completed += 1
        elif kind == "fed":
            text = "今天收到了一点好吃的。碗已经检查过了，很干净。是我检查的。"
        elif kind == "busy" and event["detail"]:
            text = event["detail"]
        else:
            continue
        items.append({"at": event["occurred_at"], "kind": kind, "text": text, "order": event["sequence"]})
    for entry in store.entries(day):
        # Preserve the time of the original entry when it is edited; deletion
        # removes this response as well. Free text is neither copied nor parsed.
        items.append({"at": entry["created"], "kind": "mood", "order": entry["id"],
                      "text": REPLIES.get(entry["mood"], REPLIES[""])})
    items.sort(key=lambda item: (item["at"] is not None, item["at"] or "", item["order"], item["kind"]))
    return items


def cat_note(store, day):
    paragraphs = []
    legacy_heading = False
    for item in cat_timeline(store, day):
        if item["at"]:
            paragraphs.append(item["at"][11:16] + "\n" + item["text"])
        else:
            if not legacy_heading:
                paragraphs.append("此前记录 · 未记录时间")
                legacy_heading = True
            paragraphs.append(item["text"])
    return "\n\n".join(paragraphs)


ACCESSORIES = {"none": "不戴饰品", "bow": "小蝴蝶结", "star": "小星星", "birthday": "生日帽"}


def accessory_for_day(store, today):
    selected = store.get("accessory", "none")
    if selected not in ACCESSORIES:
        return "none"
    # The automatically worn hat lasts for the birthday; manual choices persist.
    auto_day = store.get("accessory_auto_day")
    if selected == "birthday" and auto_day and auto_day != today.isoformat():
        store.set("accessory", "none")
        store.set("accessory_auto_day", None)
        return "none"
    return selected


def wear_birthday_hat(store, today):
    if (today.month, today.day) != (10, 18):
        return False
    store.set("birthday_hat_unlocked", True)
    store.set("accessory", "birthday")
    store.set("accessory_auto_day", today.isoformat())
    return True
