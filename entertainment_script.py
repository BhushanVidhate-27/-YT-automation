"""Entertainment-first first-person stickman story script prompts.

Original scripts only. Historical claims remain unverified until review.
"""
import json
import re
import os
import math

SCRIPT_POLICY_VERSION="entertainment-flex-v2"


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


def act_word_target(prior):
    """Distribute the remaining episode budget over remaining acts."""
    from script_narration import MIN_SECTION_WORDS, MAX_SECTION_WORDS
    remaining=5-len(prior)
    if remaining<=0:
        raise ValueError("No remaining acts")
    budget=5*section_word_target()-sum(len(str(x).split()) for x in prior)
    return max(MIN_SECTION_WORDS,min(MAX_SECTION_WORDS,round(budget/remaining)))


def preferred_bounds(target):
    from script_narration import MIN_SECTION_WORDS, MAX_SECTION_WORDS
    return max(MIN_SECTION_WORDS,math.floor(target*.85)), min(MAX_SECTION_WORDS,math.ceil(target*1.12))


def prompt(topic, act, previous, brief=None, target=None):
    if act not in range(1,6):
        raise ValueError("Exactly five acts are required")
    context=[{"act":i+1,"text":str(s)[:650]+(" ... "+str(s)[-650:] if len(str(s))>1300 else str(s)[650:])} for i,s in enumerate(previous)]
    target=section_word_target() if target is None else target
    low,high=preferred_bounds(target)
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
        f"Prefer {low}-{high} words of lively FIRST-PERSON dialogue for THIS act, "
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


def validate_act(narration,act):
    """Hard constraints are distinct from a soft length preference."""
    from script_narration import MIN_SECTION_WORDS, MAX_SECTION_WORDS, audit
    problems=[]
    words=len(narration.split())
    if not MIN_SECTION_WORDS<=words<=MAX_SECTION_WORDS:
        problems.append(f"word_count={words} outside {MIN_SECTION_WORDS}-{MAX_SECTION_WORDS}")
    result=audit(narration,opening=(act==1))
    if result["banned_phrases"]:
        problems.append("banned editorial phrase")
    if result["generic_opening"]:
        problems.append("generic opening")
    pronouns=len(re.findall(r"\b(?:I|me|my|we|our)\b",narration,re.I))
    if pronouns<4:
        problems.append(f"first_person_count={pronouns} below 4")
    return problems


def build_section(topic, act, prior, ask, brief=None, attempts=4):
    target=act_word_target(prior)
    low,high=preferred_bounds(target)
    best=None
    last_problem="no response"
    repair_text=""
    history=[]
    for attempt in range(1,attempts+1):
        request=prompt(topic,act,prior,brief,target=target)
        if attempt>1:
            request+=(
                "\nREPAIR: Previous attempt: "+last_problem+
                f". Prefer {low}-{high} words; preserve plot, factual claims and ending. "
                "Return only complete narration JSON; do not pad with repeated filler."
            )
            if repair_text:
                request+="\nRevise this draft rather than starting again: "+json.dumps(
                    {"draft":repair_text[:5000]},ensure_ascii=False)
        try:
            response=ask(request)
        except (ValueError,TypeError,KeyError,AttributeError):
            last_problem="malformed or incomplete structured response"
            history.append({"attempt":attempt,"problems":[last_problem]})
            print(f"Entertainment act {act} attempt {attempt}: {last_problem}",flush=True)
            continue
        narration=response.get("narration","") if isinstance(response,dict) else ""
        narration=narration.strip() if isinstance(narration,str) else ""
        words=len(narration.split())
        problems=validate_act(narration,act)
        history.append({"attempt":attempt,"words":words,"problems":problems,
                        "preferred_length":low<=words<=high})
        if not problems:
            if best is None or abs(words-target)<abs(len(best.split())-target):
                best=narration
            if low<=words<=high:
                print(f"Entertainment act {act} accepted: {words} words; target {target}",flush=True)
                return narration,{"attempts":attempt,"entertainment_mode":True,
                    "target_words":target,"actual_words":words,"fallback_used":False,
                    "attempt_history":history}
            last_problem=f"clean draft of {words} words outside preferred {low}-{high}"
            repair_text=best
        else:
            last_problem="; ".join(problems)
            repair_text=best or narration
        print(f"Entertainment act {act} attempt {attempt}: {last_problem}",flush=True)
    if best is not None:
        print(f"Entertainment act {act}: retaining best clean draft ({len(best.split())} words)",flush=True)
        return best,{"attempts":attempts,"entertainment_mode":True,"target_words":target,
            "actual_words":len(best.split()),"fallback_used":True,"attempt_history":history}
    raise ValueError(f"Entertainment act {act} failed after {attempts} attempts: {last_problem}")
