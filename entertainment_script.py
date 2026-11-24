"""Entertainment-first first-person stickman story script prompts.

Original scripts only. Historical claims remain unverified until review.
"""
import json
import re
import os


def section_word_target():
    """Bounded by the existing five-act spoken-script validation contract."""
    try:
        target=int(os.getenv("TARGET_WORDS_PER_ACT","265"))
    except (ValueError,TypeError):
        target=265
    return max(250,min(315,target))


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
    target=section_word_target()
    low=max(220,target-16)
    high=min(325,target+10)
    return (
        "ROLE: Lead writer of a funny, fast-paced, ORIGINAL ~10-minute 2D "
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
        f"Write {low}-{high} words of lively FIRST-PERSON dialogue for THIS act, "
        f"aiming at {target} spoken words so total runtime follows the "
        "reference-derived length within our bounded long-form budget. "
        "as plain narration without headings, lists, or screenplay tags. "
        "Preserve the causal plot and avoid repeating earlier acts. "
        "AUDIENCE-LED EDITING FRAMEWORK: HOOK, VALUE, RESOLUTION, CTA. "
        "HOOK: act one starts with an unexpected physical event or stakes "
        "within the first three seconds, not a generic intro or question "
        "with no visual answer. VALUE: the body progressively satisfies "
        "the viewer's curiosity with specific meaningful discoveries, "
        "legible attempts and emotionally understandable reactions; do not "
        "enumerate audience frustrations, sell a service, or pad narration. "
        "RESOLUTION: act five explains what really happened in the story, "
        "shows the outcome, and answers the strongest setup/question; "
        "never promise an answer without paying it off. "
        "CTA: at most ONE small natural next action at the very end of act "
        "five, and ONLY if it genuinely fits the genre and the audience goal. "
        "For comments use a specific easy but meaningful story question; "
        "for follow offer a truthful reason to expect original future stories; "
        "for share identify who would appreciate the story; for save make "
        "the episode worth revisiting. If the best CTA goal is none, end "
        "on the punchline without asking for anything. Never force "
        "'like, share, subscribe', fabricate urgency, or weaken the payoff. "
        "Audience phrases in STORY STATE are plausible HYPOTHESES, not actual "
        "viewer quotes, factual evidence, or verified search trends. Use "
        "their tone to make dialogue accessible; do not copy their lists "
        "or explicitly mention research inside the narration. "
        'Return JSON ONLY: {"narration":"..."}. '
        "STORY STATE: "+json.dumps({
            "topic":topic,"act":act,"this_act":ACTS[act-1],
            "five_act_structure":ACTS,
            "earlier_acts":context,"creative_brief_not_verified_evidence":brief or {}
        },ensure_ascii=False)
    )


def build_section(topic, act, prior, ask, brief=None, attempts=4):
    from script_narration import section_is_clean
    target=section_word_target()
    low=max(220,target-16)
    high=min(325,target+10)
    last_problem="no response"
    for attempt in range(attempts):
        try:
            text=ask(prompt(topic,act,prior,brief)+(
                f" STRICT REPAIR: previous response failed ({last_problem}). "
                f"Regenerate this act with {low}-{high} spoken words; "
                "no headings, first person, no repeated filler." if attempt else ""))
        except (ValueError, TypeError, KeyError):
            last_problem="malformed structured response"
            continue
        narration=str(text.get("narration","")).strip() if isinstance(text,dict) else ""
        words=len(narration.split())
        if (low<=words<=high and section_is_clean(narration,opening=(act==1))
                and len(re.findall(r"\b(?:I|me|my|we|our)\b",narration,re.I))>=4):
            return narration,{"attempts":attempt+1,"entertainment_mode":True,
                              "target_words":target,"actual_words":words}
        last_problem=f"received {words} words or failed first-person/style audit"
    raise ValueError(f"Entertainment act {act} failed after {attempts} attempts: {last_problem}")
