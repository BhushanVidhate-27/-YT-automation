"""Entertainment-first first-person stickman story script prompts.

Original scripts only. Historical claims remain unverified until review.
"""
import json
import re

ACTS=[
    "Cold open mid-action. Stickman addresses the viewer immediately, surprised or in trouble. Establish his concrete goal.",
    "Stickman explores the world, makes a funny mistake and discovers the first real obstacle. Escalate, don't lecture.",
    "The obstacle becomes worse. Show a physical attempt, a surprising consequence and a believable character reaction.",
    "A major reversal forces Stickman to change his plan. Escalate stakes without inventing historical facts.",
    "Deliver the earned payoff, resolve every setup, and end on one funny or emotionally satisfying callback.",
]


def prompt(topic, act, previous, brief=None):
    if act not in range(1,6):
        raise ValueError("Exactly five acts are required")
    context=[{"act":i+1,"text":str(s)[:1000]} for i,s in enumerate(previous)]
    return (
        "ROLE: Lead writer of a funny, fast-paced, ORIGINAL 10-minute 2D "
        "stickman animated adventure. NOT a history lecture, not a classroom "
        "explainer, not an essay. The recurring black stickman talks DIRECTLY "
        "to the audience in FIRST PERSON. Give him a consistent curious, "
        "quick-witted, sometimes panicked personality. "
        "His eyes blink, mouth moves, hands gesture, and he walks/runs/reacts. "
        "Write scenes with concrete physical actions that a reusable 2D rig "
        "can actually perform. Avoid generic educational exposition, lists, "
        "stock-photo directions, static slides and 8-second empty image holds. "
        "Use a sharp 3-second cold open with an actual visible anomaly, "
        "escalating surprises, physical stakes, humor rooted in the situation "
        "and a satisfying payoff. Every major beat needs a clear desire, "
        "attempt, physical obstacle, consequence, and reaction. The host must "
        "handle tangible objects or make decisions; moving the camera over "
        "background art is not a story beat. Vary rhythm: short punchy moments "
        "followed by enough time to understand discoveries and jokes. "
        "Keep consistent locations and props, use set-up/payoff callbacks, "
        "and give the director distinct actable scenes every 20-40 seconds "
        "without fake cliffhangers or unnecessary effects. Dialogue should sound "
        "spoken, natural and varied, not exaggerated or repetitive. "
        "For history or real events, distinguish imagined time-travel reactions "
        "from established facts; do not invent real people, dates, quotes, "
        "victims, crimes or historical evidence. Do not copy or closely "
        "paraphrase any source video or transcript. "
        "Write 240-290 words of lively FIRST-PERSON dialogue for THIS act, "
        "as plain narration without headings, lists, or screenplay tags. "
        "Preserve the causal plot and avoid repeating earlier acts. "
        'Return JSON ONLY: {"narration":"..."}. '
        "STORY STATE: "+json.dumps({
            "topic":topic,"act":act,"this_act":ACTS[act-1],
            "five_act_structure":ACTS,
            "earlier_acts":context,"creative_brief_not_verified_evidence":brief or {}
        },ensure_ascii=False)
    )


def build_section(topic, act, prior, ask, brief=None, attempts=4):
    from script_narration import section_is_clean
    for attempt in range(attempts):
        text=ask(prompt(topic,act,prior,brief)+(
            " STRICT REPAIR: 240-290 words, no headings, first person." if attempt else ""))
        narration=str(text.get("narration","")).strip() if isinstance(text,dict) else ""
        if (section_is_clean(narration,opening=(act==1))
                and len(re.findall(r"\b(?:I|me|my|we|our)\b",narration,re.I))>=4):
            return narration,{"attempts":attempt+1,"entertainment_mode":True}
    raise ValueError("Entertainment script failed original first-person quality contract")
