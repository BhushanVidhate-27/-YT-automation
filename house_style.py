"""Original editorial policy and topic bank. Topics are questions, not verified claims."""
import json
import hashlib
import re
from pathlib import Path

NARRATION = "Write like a witty friend explaining ancient everyday life, not a lecturer. Start with a concrete relatable problem, surprise, or awkward situation immediately; use short spoken sentences and clear cause/effect. Use one earned visual joke, playful modern analogy or callback every 20–30 seconds in long-form, and 2–3 natural comedy beats in a Short. Keep Hindi natural conversational Devanagari and preserve meaning. Humor must never introduce invented historical facts, insult real groups, use sexualized bait, or overstate uncertain evidence. Distinguish hypothetical jokes from evidence. No copied competitor dialogue, hooks, characters or scene sequence. Avoid filler, repetitive catchphrases and forced jokes."

def normalized_topic(topic):
    return " ".join(re.findall(r"\w+",str(topic).casefold()))

def choose_topic(lang,used_topics,run_id,used_ids=()):
    """Disjoint language assignments; all 50 questions become eligible.
    Return None when the assigned bank is exhausted, never recycle an entry."""
    if lang not in ("hi","en"):raise ValueError("Unknown topic language")
    topics=json.loads(Path(__file__).with_name("original_history_topics.json").read_text())
    used={normalized_topic(x) for x in used_topics}
    reserved=set(used_ids)
    parity=1 if lang=="hi" else 0
    available=[x for x in topics
               if int(x["id"].rsplit("-",1)[-1])%2==parity
               and x["id"] not in reserved
               and normalized_topic(x["topic"]) not in used]
    if not available:return None
    # Stable rotation spreads different topic categories without repeating IDs.
    seed=int(hashlib.sha256((str(run_id)+":"+lang).encode()).hexdigest()[:8],16)
    return available[seed%len(available)]

def validate_packaging(raw,lang,short,count):
    if not isinstance(raw,dict):raise ValueError("Invalid editorial metadata")
    title=" ".join(str(raw.get("title","")).split()).replace("<","").replace(">","")
    if short and "#Shorts" not in title:title=title[:88].rstrip()+" #Shorts"
    if not 8<=len(title)<=100:raise ValueError("Invalid title length")
    desc=" ".join(str(raw.get("description","")).split())
    label=" ".join(str(raw.get("thumbnail_text","")).split())
    if not 25<=len(desc)<=700 or not 1<=len(label.split())<=4 or len(label)>65:raise ValueError("Invalid description or thumbnail text")
    if lang=="hi" and any(not re.search(r"[\u0900-\u097f]",x) for x in (title,desc,label)):
        raise ValueError("Hindi metadata must be localized")
    index=raw.get("frame_index")
    if type(index) is not int or not 0<=index<count:raise ValueError("Invalid approved frame choice")
    hashtags=raw.get("hashtags",[])
    tags=raw.get("tags",[])
    if not isinstance(hashtags,list) or not isinstance(tags,list):raise ValueError("Invalid tags")
    hashtags=list(dict.fromkeys(x for x in hashtags if isinstance(x,str) and re.fullmatch(r"#[\w\u0900-\u097f]{2,45}",x)))
    if short and not any(x.lower()=="#shorts" for x in hashtags):hashtags.insert(0,"#Shorts")
    if len(hashtags)<3:raise ValueError("Need relevant hashtags")
    tags=list(dict.fromkeys(" ".join(x.split())[:60] for x in tags if isinstance(x,str) and x.strip()))
    if len(tags)<4:raise ValueError("Need specific tags")
    while len(",".join(tags).encode("utf-8"))>450:tags.pop()
    if len(tags)<4:raise ValueError("Tag byte budget exceeded")
    return {"title":title,"description":desc,"thumbnail_text":label,"frame_index":index,"hashtags":hashtags[:5],"tags":tags[:10]}
