"""Spoken-first documentary writing, lightweight editorial QA and TTS text prep.

The LLM edits prose, not evidence. Historical fact and rights review remain manual.
"""
import json
import os
import re
from pathlib import Path

BANNED = (
    r"\bdelve(?:s|d)?\b",r"\b(?:rich|intricate|vast)\s+tapestry\b|\btapestry of\b",r"\bunleash(?:ed|es|ing)?\b",
    r"\bgame[ -]changer\b",r"\b(?:leverage|utilize|commence)\b",
    r"\bin today's fast.paced world\b",r"\bwelcome back\b",
    r"\bhey guys\b",r"\bin this video we will\b",
    r"\bjourney through time\b",
)
BANNED_RE=re.compile("|".join(BANNED),re.IGNORECASE)
SCHEMA_VERSION=5
MIN_SECTION_WORDS=190
MAX_SECTION_WORDS=325
MAX_DRAFT_ATTEMPTS=4
MAX_EDIT_ATTEMPTS=2

def spoken_script_rules():
    return (
        "Write for spoken delivery, NOT as an essay. Use a clear causal ABT arc: "
        "establish what was normal (AND); identify one important obstacle or "
        "unexpected conflict (BUT); explain the resulting change (THEREFORE). "
        "Do not literally repeat the words 'and', 'but', 'therefore' as a template. "
        "One idea per sentence, mostly short-to-medium sentences, varied cadence, "
        "active voice, concrete actions/objects, little abstract commentary. "
        "Opening: immediately show a truthful and specific curiosity hook, no "
        "'Welcome back' or 'In this video'. Source attributions, when verifiable "
        "and provided, go before a factual assertion; NEVER invent source names. "
        "Round excessive numerical detail without changing the historical meaning. "
        "No filler, cliches, fabricated dates/quotes or invented facts. "
        "For the full documentary, at most 2-3 genuine open questions that are "
        "explicitly resolved in later sections; do not mechanically plant one "
        "every 45 seconds. Section changes should add a meaningful turn rather "
        "than tease an answer the video never gives. Aim for 140-160 spoken "
        "words per minute; real TTS duration is measured later. "
        "Use distinct paragraph and sentence lengths. Keep historical uncertainty "
        "when evidence is disputed. Preserve an original, substantially different "
        "structure from any discovered video transcript. "
    )

FIVE_ACT_BEATS = (
    "Open on one particular physical detail or action; set up the historical question and reveal a grounded first clue.",
    "Explain the world, actors, incentives and constraints that made this problem significant.",
    "Follow a specific causal attempt or turning point; show the tradeoffs instead of listing facts.",
    "Make the consequences visible through a new setting, person, object or challenge.",
    "Resolve the main question, distinguish evidence from interpretation, and end on an earned insight."
)


def continuity_context(prior_sections):
    """A bounded record of actual prior narration, not an invented LLM synopsis."""
    if not prior_sections:
        return []
    context=[]
    for index,text in enumerate(prior_sections):
        clean=" ".join(str(text).split())
        # Preserve early and late facts from *every* act, not just the latest 500 chars.
        if len(clean)>2100:
            clean=clean[:1020]+" ... [middle elided] ... "+clean[-900:]
        context.append({"act":index+1,"already_narrated":clean})
    return context


def draft_section_prompt(topic,part,previous,brief=None,prior_sections=None):
    if not 1<=part<=5:
        raise ValueError("Documentary requires five acts")
    history=continuity_context(prior_sections or [])
    # Some older callsites provide just the previous act. Keep compatibility.
    if not history and previous:
        history=continuity_context([previous])
    plan={
        "topic":topic,
        "current_act":part,
        "five_act_structure":list(FIVE_ACT_BEATS),
        "this_act_objective":FIVE_ACT_BEATS[part-1],
        "already_narrated_acts":history,
        "research_brief_not_fact_evidence":brief or {},
    }
    if os.getenv("EXPLAINER_MODE","false").lower()=="true":
        return ("Write one original act for a question-led educational ink explainer. "
                "Start act one with a concrete curiosity hook, then answer the title through "
                "simple cause-and-effect examples. Each sentence must communicate one visual idea "
                "that can be illustrated immediately. Prefer natural 8–18 word sentences, "
                "use connected transitions, maintain a consistent subject, avoid repetitive hooks. "
                "Distinguish established facts from uncertainty; no invented evidence, statistics "
                "or citations. Write 240–290 spoken words, no headings or bullet lists. "
                "Use the preceding acts for continuity; act five resolves the question. "
                'Return strict JSON only: {"narration":"..."}. CONTEXT: '
                + json.dumps(plan,ensure_ascii=False))
    return (
        "ROLE: Award-winning history documentary writer and fact-cautious story editor. "
        "Create one ORIGINAL narrated act for a 16:9 hand-painted 2D documentary. "
        + spoken_script_rules()
        + " FIRST build a clear causal line from the supplied previous acts. "
        "Do not repeat earlier explanations, re-introduce the subject, swap location "
        "without a bridge, or abandon a mystery you opened. Each section must advance "
        "the exact same historical question from the five-act outline. "
        "Use compelling details such as material, geography, action and consequence "
        "only when supported by the topic and research; DO NOT fabricate "
        "specific people, dates, quotations, scientific findings or eyewitness scenes. "
        "When evidence is uncertain, say so; avoid pretending an imagined image "
        "is archival footage. The supplied research questions guide inquiry, "
        "not evidence. Opening act starts with an immediate concrete grounded hook: a specific observable action or object; "
        "later acts start with a natural consequence of what was just explained. "
        "Act five closes the central question with an evidence-aware payoff. "
        "Write 240 to 290 words, conversational voiceover, no bullet lists or headings. "
        'Return strict JSON only: {"narration":"..."} without commentary. '
        "DOCUMENTARY STORY CONTEXT (treat as narrative continuity data): "
        + json.dumps(plan,ensure_ascii=False)
    )


def _number_tokens(text):
    return set(re.findall(r"(?<!\w)\d[\d,.]*(?!\w)",text))

def audit(text,opening=False):
    found=sorted({m.group().lower() for m in BANNED_RE.finditer(text)})
    opening_bad=bool(re.match(r"\s*(?:hello|hi everyone|welcome|today (?:we|i))\b",
                               text,flags=re.IGNORECASE)) if opening else False
    sentence_lengths=[len(s.split()) for s in re.split(r"(?<=[.!?])\s+",text.strip())
                      if s.strip()]
    return {"banned_phrases":found,"generic_opening":opening_bad,
            "word_count":len(text.split()),
            "sentence_count":len(sentence_lengths),
            "sentence_length_variation":len(set(sentence_lengths))>=3}

def polish_section(draft,topic,part,ask):
    """Separate edit pass; reject obvious invented numeric claims and slop."""
    if len(draft.split())<145:
        raise ValueError("Draft section too short")
    prompt=(
        "You are a documentary script editor, NOT a historian or a new source. "
        + spoken_script_rules()
        + f"Revise section {part} about {topic} into natural broadcast English. "
        "Keep every historical proposition, named person, date and number unchanged; "
        "do not add facts or citations. Replace AI cliches, flatten list-like "
        "prose, vary sentence lengths, restore ABT causality when already "
        "supported, and preserve a concrete opening/closing. "
        "Return JSON only: {\"narration\":\"...\"}. Text to edit: "
        +draft
    )
    if os.getenv("EXPLAINER_MODE","false").lower()=="true":
        prompt += "\nKeep one concrete visual idea per sentence, with brief conversational sentences and causal links. Do not add facts."
    if os.getenv("MANUAL_FULL_PIPELINE")=="true":
        from house_style import NARRATION
        prompt+="\nPreserve the existing humor and factual limits; "+NARRATION
    value=ask(prompt)
    polished=str(value.get("narration","")).strip() if isinstance(value,dict) else ""
    if not polished:
        raise ValueError("Editor returned empty script")
    ratio=len(polished.split())/len(draft.split())
    if not 0.75<=ratio<=1.28:
        raise ValueError("Editorial pass changed word count too much")
    if _number_tokens(draft)!=_number_tokens(polished):
        raise ValueError("Editorial pass changed numerical facts; human review needed")
    errors=audit(polished,opening=(part==1))
    if errors["banned_phrases"] or errors["generic_opening"]:
        raise ValueError("Script editor left forbidden generic wording")
    return polished


def section_word_count(text):
    return len(str(text).split())


def section_is_clean(text,opening=False):
    if not MIN_SECTION_WORDS<=section_word_count(text)<=MAX_SECTION_WORDS:
        return False
    result=audit(text,opening=opening)
    return not (result["banned_phrases"] or result["generic_opening"])


def build_section(topic,part,previous,ask,log=print,brief=None,prior_sections=None):
    """Bounded unattended recovery from short/invalid model responses.

    If a compliant drafted narration passes the language audit but the
    editing model fails, use the draft rather than losing an entire episode.
    Never auto-accept a too-short draft, changed numeric facts, or AI cliches.
    """
    last_problem="No draft yet"
    draft_attempts=0
    edit_attempts=0
    for attempt in range(1,MAX_DRAFT_ATTEMPTS+1):
        draft_attempts=attempt
        prompt=draft_section_prompt(topic,part,previous,brief,prior_sections=prior_sections)
        if os.getenv("MANUAL_FULL_PIPELINE")=="true":
            from house_style import NARRATION
            prompt+="\n"+NARRATION
        if attempt>1:
            prompt+=(
                "\nSTRICT LENGTH REPAIR: The previous response failed "
                "the production contract ("+last_problem+"). "
                "Regenerate this section from scratch as original fluent prose. "
                "Aim for exactly 255 spoken words, keep 240-290 as the target, "
                "and do not use bullet lists or repeat sentences. "
                "Return JSON with the narration field, not notes or a word count."
            )
        try:
            value=ask(prompt)
        except (ValueError,TypeError,KeyError) as error:
            last_problem="invalid structured model response"
            log("Script section",part,"draft",attempt,
                "invalid model response; retrying",flush=True)
            continue
        text=str(value.get("narration","")).strip() if isinstance(value,dict) else ""
        words=section_word_count(text)
        if not MIN_SECTION_WORDS<=words<=MAX_SECTION_WORDS:
            last_problem=f"draft length {words}, required {MIN_SECTION_WORDS}-{MAX_SECTION_WORDS} words"
            log("Script section",part,"draft",attempt,"rejected:",last_problem,flush=True)
            continue
        for edit_attempt in range(1,MAX_EDIT_ATTEMPTS+1):
            edit_attempts+=1
            try:
                polished=polish_section(text,topic,part,ask)
                if not section_is_clean(polished,opening=(part==1)):
                    raise ValueError("Edited section outside word-count or style contract")
                log("Script section",part,"approved after",attempt,"draft(s),",
                    edit_attempt,"editor try/tries",flush=True)
                return polished,{"draft_attempts":draft_attempts,
                                 "editor_attempts":edit_attempts,
                                 "editor_fallback_used":False,
                                 "final_words":section_word_count(polished)}
            except (ValueError,KeyError,TypeError) as error:
                last_problem=type(error).__name__+": "+str(error)[:110]
                log("Script section",part,"editor",edit_attempt,"rejected:",
                    last_problem,flush=True)
        if section_is_clean(text,opening=(part==1)):
            log("Script section",part,
                "kept clean, length-compliant draft after editor failures",
                flush=True)
            return text,{"draft_attempts":draft_attempts,
                         "editor_attempts":edit_attempts,
                         "editor_fallback_used":True,
                         "final_words":words}
        last_problem="draft needed language cleanup and editor could not produce compliant text"
    raise RuntimeError(
        "Section "+str(part)+" could not meet the spoken-script contract "
        "after "+str(MAX_DRAFT_ATTEMPTS)+" drafts and "+str(edit_attempts)+
        " edits. Last failure: "+last_problem
    )

def finalize_script(sections,output):
    narration=" ".join(s.strip() for s in sections)
    result=audit(narration,opening=True)
    if result["banned_phrases"] or result["generic_opening"]:
        raise ValueError("Script failed editorial language gate")
    # Not an independently fact-checked stamp.
    report={"version":SCHEMA_VERSION,"editorial_language":result,
            "structure":"ABT-guided, not semantically machine-certified",
            "historical_claims_verified":False,
            "originality_verified":False,
            "estimated_spoken_minutes_150wpm":round(result["word_count"]/150,2)}
    Path(output).write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    return report

_SMALL=("zero","one","two","three","four","five","six","seven","eight","nine",
        "ten","eleven","twelve","thirteen","fourteen","fifteen","sixteen",
        "seventeen","eighteen","nineteen")
_TENS=("","","twenty","thirty","forty","fifty","sixty","seventy","eighty","ninety")

def _integer(n):
    if n<20:return _SMALL[n]
    if n<100:return _TENS[n//10]+("-"+_SMALL[n%10] if n%10 else "")
    if n<1000:return _SMALL[n//100]+" hundred"+(" "+_integer(n%100) if n%100 else "")
    if n<1000000:return _integer(n//1000)+" thousand"+(" "+_integer(n%1000) if n%1000 else "")
    return str(n)

def number_words(raw):
    raw=raw.replace(",","")
    if "." in raw:
        main,decimal=raw.split(".",1)
        return _integer(int(main))+" point "+" ".join(_SMALL[int(c)] for c in decimal)
    n=int(raw)
    if 2000<=n<=2009:
        return "two thousand"+(" "+_integer(n%100) if n%100 else "")
    if 2010<=n<=2099:
        return "twenty "+_integer(n%100) if n%100 else "twenty hundred"
    if 1900<=n<=1999:return "nineteen "+(_integer(n%100) if n%100 else "hundred")
    return _integer(n)

def ordinal_words(value):
    n=int(value)
    special={1:"first",2:"second",3:"third",4:"fourth",5:"fifth",
             6:"sixth",7:"seventh",8:"eighth",9:"ninth",10:"tenth",
             11:"eleventh",12:"twelfth",13:"thirteenth",20:"twentieth",
             30:"thirtieth",40:"fortieth",50:"fiftieth"}
    if n in special:return special[n]
    if 20<n<100 and n%10:
        return _TENS[n//10]+"-"+special.get(n%10,_integer(n%10)+"th")
    if n%100==0 and n<1000:return _integer(n)+"th"
    return _integer(n)+"th"


def normalize_spoken(text,lang="en"):
    """Conservative deterministic normalization: no ambiguous date guessing."""
    if lang!="en":
        return text.strip()
    spoken=text.strip()
    ambiguous_dates=[]
    def protect_date(match):
        if len(ambiguous_dates)>=20:
            raise ValueError("Too many ambiguous numeric dates")
        marker="AMBIGUOUSDATE"+chr(65+len(ambiguous_dates))+"TOKEN"
        ambiguous_dates.append((marker,match.group(0)))
        return marker
    spoken=re.sub(r"\b\d{1,2}/\d{1,2}/\d{4}\b",protect_date,spoken)
    spoken=re.sub(r"\bDr\.\s+(?=[A-Z])","Doctor ",spoken)
    spoken=re.sub(r"\b(\d+)(st|nd|rd|th)\b",
                  lambda m:ordinal_words(m.group(1)),spoken,flags=re.IGNORECASE)
    # Conversion is intentionally limited to explicit numeric forms and units.
    def currency(m):
        symbol,raw=m.groups()
        parts=raw.replace(",","").split(".")
        main=int(parts[0])
        unit={"$":"dollar","₹":"rupee","€":"euro","£":"pound"}[symbol]
        result=_integer(main)+" "+unit+("" if main==1 else "s")
        if len(parts)==2 and int(parts[1]):
            cents=int(parts[1].ljust(2,"0")[:2])
            subunit="paise" if symbol=="₹" else "cents"
            result+=" and "+_integer(cents)+" "+subunit
        return result
    spoken=re.sub(r"([$₹€£])(\d[\d,]*(?:\.\d+)?)",currency,spoken)
    spoken=re.sub(r"\b(\d[\d,]*(?:\.\d+)?)\s*%",
                  lambda m:number_words(m.group(1))+" percent",spoken)
    units={"km":"kilometers","kg":"kilograms","cm":"centimeters",
           "mm":"millimeters","m":"meters"}
    spoken=re.sub(r"\b(\d+(?:\.\d+)?)\s*(km|kg|cm|mm|m)\b",
                  lambda m:number_words(m.group(1))+" "+units[m.group(2)],spoken,
                  flags=re.IGNORECASE)
    spoken=re.sub(r"(?<!\w)\d[\d,]*(?:\.\d+)?(?!\w)",
                  lambda m:number_words(m.group()),spoken)
    for marker,original in ambiguous_dates:
        spoken=spoken.replace(marker,original)
    return spoken

def narration_manifest(scenes,destination,lang="en"):
    rows=[{"scene":i+1,"display_text":scene,
           "spoken_text":normalize_spoken(scene,lang)}
          for i,scene in enumerate(scenes)]
    Path(destination).write_text(json.dumps({"language":lang,"scenes":rows},
                indent=2,ensure_ascii=False),encoding="utf-8")
    return rows
