"""Cinematography for the opt-in script preview. Plans shots; never renders or publishes."""
import argparse
import json
from script_editor_bridge import approved_handoff
from script_editor_preview import digest, object_, string

GUIDE = """Direct a visual story, not pretty wallpaper. Open on a readable odd action or a visible problem, not a logo, title card or a random establishing view. For suspense, let the viewer see the threat or setup before the character notices. Do not rely on the voice to explain the first frame. Wide shows where things are; medium shows action or gesture; close shows the prop, face or consequence. Don't force every size into every scene. Use eye-level as a neutral starting point; camera movement and angle must reveal something or change how it feels.
Name the visible focal subject and exactly where it sits in the frame. Use contrast, foreground depth, quiet background and negative space. In vertical, keep the face, hands, important prop and required labels out of the lower/right interface area, and leave room for captions. Don't bake text into generated imagery. Horizontal lets spatial relationships breathe. State one motivated light direction and a simple palette. Keep props, wardrobe, light, eyeline and screen direction across cuts. Reestablish in a wide shot if direction really changes.
Cut because something changes: new information, action, reaction, reveal or consequence. Prefer cutting on a real action rather than adding a distracting zoom. Hold for a readable diagram, an ongoing gesture, an earned reaction or a purposeful visual joke; describe why. A shot can gain attention through an action within the frame, not only a new camera angle. Captions, camera shake and empty punch-ins aren't new story information. In the first shot, put a story change into the first second of a Short; in long form, make the title premise visible early. Never swap the reviewed script or invent a factual scene."""

CHOICES = {
    "size": ("wide", "medium", "close", "detail", "diagram"),
    "angle": ("level", "low", "high", "overhead", "pov"),
    "camera": ("locked", "track", "pan", "push", "pull", "tilt"),
    "side": ("left_to_right", "right_to_left", "neutral", "reset"),
    "entry": ("open", "cut", "match_action", "reframe", "reveal"),
    "hold": ("none", "performance", "diagram_read", "reaction", "visual_joke"),
}
DESCRIPTION = ("focus", "layout", "light", "action", "why_now")
INTENT = ("planned", "measured")


def inputs(envelope):
    report = approved_handoff(envelope)
    h = report["preview_handoff"]
    rows = h["scenes"]
    timing = object_(envelope["shot_timing"], "shot_timing")
    if timing.get("basis") not in INTENT or timing.get("language") not in {"en", "hi"}:
        raise ValueError("shot_timing needs a planned/measured basis and one language")
    ms = object_(timing.get("scene_ms"), "shot_timing.scene_ms")
    if set(ms) != {r["id"] for r in rows} or any(type(v) is not int or not 450 <= v <= 60_000 for v in ms.values()):
        raise ValueError("provide 450–60000 ms for every approved scene, once")
    if timing["basis"] == "measured":
        audition = object_(envelope.get("audition_report"), "audition_report")
        spans = object_(audition.get("lines"), "audition lines").get(timing["language"])
        if audition.get("handoff_digest") != report["preview_handoff_digest"] or not isinstance(spans,list) or len(spans)!=len(rows):
            raise ValueError("audition report must match the reviewed script and selected language")
        offset=0
        for span,row in zip(spans,rows):
            if (span.get("id")!=row["id"] or span.get("start_ms")!=offset or
                    span.get("end_ms")!=offset+ms[row["id"]] or span.get("text_digest")!=digest(row["tts"][timing["language"]])):
                raise ValueError("measured spans and approved text do not match")
            offset=span["end_ms"]
    lane = envelope["brief"]["format"]
    if sum(ms.values()) > (180_000 if lane == "shorts" else 1_800_000):
        raise ValueError("timeline is too long for this preview format")
    key = digest({"handoff": report["preview_handoff_digest"], "timing": timing})
    return rows, timing, lane, key


def packet(envelope):
    rows,timing,lane,key=inputs(envelope)
    example = {"plan_digest": key, "scenes": [{"id": "s01", "shots": [{
        "start_ms": 0, "end_ms": 2000, "size": "detail", "angle": "level", "camera": "locked",
        "side": "neutral", "entry": "open", "hold": "none", "hold_reason": "",
        "focus": "Hand gripping a red zipper pull", "layout": "Hand in middle; clean caption strip",
        "light": "Warm light from left, muted pavement", "action": "The hand yanks the zipper; the road splits",
        "why_now": "Show the impossible cause before the cart arrives",
        "changes": [{"at_ms": 550, "see": "The teeth separate in view"}]}]}]}
    scenes = [{"id":r["id"], "actor":r["actor"], "approved_action":r["visual_action"],
               "consequence":r["consequence"], "staging":r["required_on_screen_label"],
               "spoken":r["tts"][timing["language"]], "duration_ms":timing["scene_ms"][r["id"]]} for r in rows]
    return {"schema_version":1, "stage":"director", "plan_digest":key, "applied":False,
            "publish_allowed":False, "prompt": GUIDE +
            "\nReturn this shape using only the supplied scenes, in order. Time offsets are scene-local. Use each exact scene duration, no overlaps or gaps; use 'open' once for the whole video. " +
            "Do not use the example as story instructions. Use one focus and one action per shot, list visible events as an offset and concrete description. A long quiet hold needs a named purpose, not generic motion.\n" +
            json.dumps({"choices":CHOICES,"example":example,"format":lane,"scenes":scenes}, ensure_ascii=False)}


def validate(envelope):
    rows,timing,lane,key=inputs(envelope)
    plan=object_(envelope["director_plan"], "director_plan")
    if plan.get("plan_digest") != key:
        raise ValueError("shot plan is for a different approved script or timing")
    scenes=plan.get("scenes")
    if not isinstance(scenes,list) or [s.get("id") for s in scenes if isinstance(s,dict)] != [r["id"] for r in rows] or len(scenes)!=len(rows):
        raise ValueError("shot plan must cover every reviewed scene in order")
    result,notes=[],[]
    absolute=0
    axis=None
    previous=None
    for row, scene in zip(rows,scenes):
        shots=scene.get("shots")
        if not isinstance(shots,list) or not 1<=len(shots)<=16:
            raise ValueError("each scene needs 1–16 designed shots")
        cursor=0
        for j,raw in enumerate(shots):
            sh=object_(raw,"shot")
            for k, allowed in CHOICES.items():
                if sh.get(k) not in allowed:
                    raise ValueError(f"unknown {k} in {row['id']}")
            start,end=sh.get("start_ms"),sh.get("end_ms")
            if type(start) is not int or type(end) is not int or start!=cursor or end-start<350 or end>timing["scene_ms"][row["id"]]:
                raise ValueError("shot windows need ordered contiguous timing, at least 350 ms each")
            first=(absolute+start==0)
            if (sh["entry"]=="open") != first:
                raise ValueError("only the first shot can use the opening entry")
            desc={k:string(sh.get(k),k,240,6) for k in DESCRIPTION}
            hold_reason=sh.get("hold_reason","")
            if sh["hold"]!="none":
                string(hold_reason,"hold_reason",200,12)
            elif hold_reason!="":
                raise ValueError("hold_reason needs a purposeful hold type")
            side=sh["side"]
            if side=="reset":
                if sh["size"] not in {"wide","diagram"}:
                    raise ValueError("reset screen direction with a wide or diagram bridge")
                axis=None
            if side in {"left_to_right","right_to_left"}:
                if axis and axis!=side:
                    raise ValueError("screen direction reversed without a readable reset")
                axis=side
            changes=sh.get("changes")
            if not isinstance(changes,list) or len(changes)>10:
                raise ValueError("changes must be a list of up to ten visible events")
            marks=[start]
            events=[]
            for c in changes:
                c=object_(c,"visible change")
                at=c.get("at_ms")
                if type(at) is not int or not marks[-1]<at<end:
                    raise ValueError("visible change times must increase within the shot")
                seen=string(c.get("see"),"visible change description",180,8)
                if any(x["see"].casefold()==seen.casefold() for x in events):
                    raise ValueError("a repeated description is not a new in-frame event")
                events.append({"at_ms":at,"see":seen})
                marks.append(at)
            gap=max(b-a for a,b in zip(marks,marks[1:]+[end]))
            cap=4500 if lane=="shorts" else 8000
            if gap>cap:
                if sh["hold"]=="none" or gap>2*cap:
                    raise ValueError(f"{row['id']} goes {gap} ms without progression; add a real change, trim, or justify a bounded hold")
                notes.append({"scene":row["id"],"note":"Purposeful hold: check the approved action or information earns this time."})
            if first and lane=="shorts" and (not events or events[0]["at_ms"]>1000) and end>1000:
                notes.append({"scene":row["id"],"note":"Check first second with sound off; no timed visual progression is marked there."})
            signature=(desc["focus"].casefold(),desc["action"].casefold())
            if signature==previous and not events and sh["hold"]=="none":
                notes.append({"scene":row["id"],"note":"Adjacent shot repeats subject and action. Drop a cosmetic crop or add a real reveal."})
            previous=signature
            staging=row["required_on_screen_label"]
            instructions=f"{sh['size']} / {sh['angle']}, {sh['camera']} camera. Subject: {desc['focus']}. Composition: {desc['layout']}. Light: {desc['light']}. Show: {desc['action']}. Keep approved actor {row['actor']} and action {row['visual_action']} consistent; don't add lettering."
            result.append({"scene":row["id"],"shot":j+1,"start_ms":absolute+start,"end_ms":absolute+end,
                           **{k:sh[k] for k in CHOICES},**desc,"hold_reason":hold_reason,
                           "image_direction":instructions,"changes":[{"at_ms":absolute+x["at_ms"],"see":x["see"]} for x in events],
                           "required_on_screen_label":staging})
            cursor=end
        if cursor!=timing["scene_ms"][row["id"]]:
            raise ValueError("shots must fully cover their approved scene timing")
        absolute+=cursor
    return {"schema_version":1,"stage":"shot_manifest","plan_digest":key,"timing_basis":timing["basis"],
            "language":timing["language"],"runtime_ms":absolute,"frame_format":"9:16" if lane=="shorts" else "16:9",
            "shots":result,"review_notes":notes,"applied":False,"publish_allowed":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("director","shots"))
    parser.add_argument("input")
    options=parser.parse_args()
    with open(options.input,encoding="utf-8") as source:
        env=json.load(source)
    print(json.dumps((packet if options.mode=="director" else validate)(env),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
