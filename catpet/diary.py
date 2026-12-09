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

# Separate from the daily serial: these are the cat's own passing thoughts,
# never copied from a speech bubble or from the person's private writing.
THOUGHT_INTERVAL_SECONDS = 5 * 60
THOUGHTS_PER_DAY = 4
THOUGHTS = (
    "刚才想给发呆定个主题。想了半天，主题就叫：刚才想了半天。",
    "本喵怀疑尾巴有独立的作息。明明我已经坐好了，它还在忙。",
    "在脑袋里搭了一座小桥。桥那头是枕头，所以工程进行得很顺利。",
    "试着用左爪写字，字歪了。换右爪也歪。看来问题可能出在字身上。",
    "想到一个很厉害的问题，决定先眯一会儿再回答。醒来只记得它很厉害。",
    "耳朵能不能同时听两个方向？做了一下实验。听见的都是安静，结果不太好区分。",
    "今天想当一只很有条理的猫。先把想法排成一队，它们趁我舔爪子的时候散了。",
    "如果纸箱里面再放一个纸箱，就是两居室吗？本喵暂时认为是。",
    "给自己的小星星擦了擦。没有布，用的是想象力。现在亮得很合理。",
    "我觉得打哈欠应该算伸展运动。嘴巴伸展了，耳朵也往后挪了，参与者很多。",
    "刚刚在心里画了一条直线。尾巴非要补个弯。好吧，这是合作作品。",
    "本喵决定研究圆形。爪印是圆的，碗是圆的，睡着的我也差不多。样本很充分。",
    "想象中开了一家小店，只卖舒服的位置。还没开门，我先把最好的那个占了。",
    "如果梦也有文件夹，我要单独建一个放鱼。文件夹的名字就叫：不许自动清理。",
    "给一朵想象中的云剪了个猫耳朵。它现在像我了，就是飘得有点慢。",
    "试了一下不看尾巴能不能找到它。能。它碰到了我的脚。这算双方合作。",
    "本喵的研究笔记出现了一个空白。认真看了看，觉得也挺有道理，先留着。",
    "想给午觉写一份使用说明。第一步是闭眼。后面的步骤暂时没来得及记录。",
    "在心里数到十，突然觉得九很像一只勾着尾巴的猫。于是从九开始走神了。",
    "今天想练习藏东西。把一个念头藏得特别好，连我自己也找不到。",
    "给脑袋里的小屋加了一盏灯。亮度刚好，适合假装在认真读书。",
    "我发现伸懒腰的时候，前爪和后爪意见不一致。一个往前，一个往后，最后都很满意。",
    "试图给安静称一下重量。没有秤，不过趴在里面的感觉很轻。",
    "想做一个自动翻页的机器。后来发现我只想看这一页。项目先放在纸箱里。",
    "刚刚想起一个笑话。自己笑完以后忘记了，只好在这里记下：很好笑。",
    "本喵准备学习导航。先把最舒服的位置设为终点。起点也是那里，今天不用出发。",
    "想象中的小船做好了。船长是我，乘客是尾巴。它没买票，但我决定通融一下。",
    "拿两个爪印排了一下版。怎么看都像猫走过，这种风格还挺稳定。",
    "我想给胡须编号。刚排好第一根，其他几根就碰在一起了。先允许它们自由组合。",
    "今天的一个小发现：不一定要想出结论，光是把耳朵竖起来也很好玩。",
    "在脑袋里写了一段程序：如果困了，就睡。测试到第一行就结束了。",
    "本喵刚刚决定要非常认真地休息。为此调整了三次姿势，准备工作相当充分。",
)


def choose_story(day, visits=None):
    from .character import STORY_ARCS
    if visits is None:
        return STORIES[date.fromisoformat(day).toordinal() % len(STORIES)]
    series, chapter = divmod(visits, 4)
    if chapter < 3:
        return STORY_ARCS[series % len(STORY_ARCS)][chapter]
    return STORIES[series % len(STORIES)]


def cat_timeline(store, day):
    """Daily serial, spaced musings, and one event-inspired thought; no chat log."""
    story = store.cat_story(day)
    items = [{"at": store.cat_story_time(day), "kind": "story", "text": story, "order": 0}]
    for thought in store.cat_thoughts(day):
        items.append({"at": thought["created"], "kind": "musing", "text": thought["body"], "order": thought["id"]})
    completed = 0
    thoughts = []
    for event in store.events(day):
        kind = event["kind"]
        if kind == "adopted":
            text = "今天从一个箱子里探出了头。有人给我取了名字。这个地方，好像可以住下来。"
        elif kind == "task":
            completed += 1
            if completed != 3: continue
            text = "纸上的事情少了好几件。我原本打算替人类站岗，结果站成了趴着。应该也算一种支援。"
        elif kind == "fed":
            text = "认真研究了碗底为什么会这么干净。研究到一半想起来，是我刚才舔的。这个发现先不发表。"
        else:
            continue
        thoughts.append({"at": event["occurred_at"], "kind": kind, "text": text, "order": event["sequence"]})
    order = lambda item: (item["at"] is not None, item["at"] or "", item["order"], item["kind"])
    # v4.1 chatter is retained in storage for compatibility, but no longer shown.
    # Limit event summaries; the new musings have an independent time cadence.
    items.extend(sorted(thoughts, key=order)[:1])
    items.sort(key=order)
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
