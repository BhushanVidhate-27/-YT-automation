"""Source-backed, exact-draft editorial corrections for the wayfinding preview."""
import json

def apply_review(topic, scenes, plan, edits, path, style_block):
    briefing=json.loads(path.read_text(encoding="utf-8"))
    rows=briefing["scenes"]
    if topic!=briefing["topic"] or [r["original"] for r in rows]!=list(scenes):
        raise ValueError("Saved narration differs from the reviewed storyboard; do not regenerate")
    if len(scenes)!=len(plan) or len(scenes)!=len(edits):
        raise ValueError("Incomplete saved storyboard")
    replacements={int(i)-1:v for i,v in briefing["visual_replacements"].items()}
    if set(replacements)!={4,12}:
        raise ValueError("Reviewed visual changes are scoped to scenes 5 and 13")
    for item in replacements.values():
        item["image_prompt"]=style_block+" "+item["image_prompt"]
    narration=[r["narration"] for r in rows]
    fixed=[{**row,**replacements.get(i,{}),"narration":narration[i]} for i,row in enumerate(plan)]
    updates=[{**row,**({"overlay_type":"none","overlay_text":""} if i in replacements else {})}
             for i,row in enumerate(edits)]
    return narration,fixed,updates,briefing["sources"]
