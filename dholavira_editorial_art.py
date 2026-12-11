"""Editorially authored explanatory plates for the pinned Dholavira outline."""
import hashlib
import json
from pathlib import Path

from dholavira_opening_art import (
    FROZEN_KEY, TITLE, PLAN, WATER, PALETTE, arrow, canvas, label,
)
from production_standards import validate_source_image

OPENING_HASHES = (
    "2102f2abd1c42f1303182f5b2087528244e7390bcdc471c4a4fcbc6cd6af128d",
    "7b5f2e7fd7abd7eac5636a5db84c4fce0e49f47ca94a07bc8da1c7fa81467b4a",
)


def frame(index, title, subtitle):
    im, draw = canvas(index, title, subtitle)
    draw.rectangle((1040,40,1192,73), fill=PALETTE["dark"])
    label(draw,1190,47,f"{index+1:02d} / 09",20,"gold",True,"ra")
    return im, draw


def panel(d, x1, y1, x2, y2, title):
    d.rounded_rectangle((x1,y1,x2,y2),radius=18,fill=PALETTE["panel"],
                        outline="#48615a",width=2)
    label(d,(x1+x2)//2,y1+26,title,26,"ink",True,"mt")


def wave(d, line):
    d.line(line,fill=PALETTE["deep"],width=24,joint="curve")
    d.line(line,fill=PALETTE["blue"],width=5,joint="curve")


def channel(d, x, y, water=True, outlet=False):
    d.line([(x,y),(x+70,y+121),(x+262,y+121),(x+333,y)],
           fill=PALETTE["rock"],width=18,joint="curve")
    if water:
        d.polygon([(x+40,y+66),(x+294,y+66),(x+262,y+110),
                   (x+70,y+110)],fill=PALETTE["deep"])
        d.line((x+40,y+66,x+294,y+66),fill=PALETTE["blue"],width=4)
    if outlet:
        arrow(d,(x+296,y+65),(x+419,y+65))


def seasonal():
    im,d=frame(2,"The same stream, two seasons","Conceptual section through a seasonal streambed")
    panel(d,106,189,626,567,"While water is flowing")
    panel(d,652,189,1172,567,"After the flow passes")
    channel(d,200,311)
    channel(d,745,311,water=False)
    label(d,366,494,"Divert some water",24,"blue",True,"mt")
    label(d,912,494,"Keep what was stored",24,"quiet",True,"mt")
    return im


def diversion():
    im,d=frame(3,"First, turn the flow","A small barrier and a side channel change where some water goes")
    river=[(170,320),(370,293),(536,314),(710,300),(898,306),(1111,286)]
    wave(d,river)
    d.rectangle((581,257,627,348),fill=PALETTE["rock"],outline=PALETTE["ink"],width=3)
    wave(d,[(529,314),(534,386),(603,448),(794,448),(956,510)])
    arrow(d,(680,448),(803,449))
    arrow(d,(228,312),(403,304))
    label(d,605,218,"Check dam",26,"gold",True,"mt")
    label(d,813,525,"Side channel",26,"blue",True,"mt")
    return im


def route():
    im,d=frame(4,"Then, lead it to storage","A route for water and a place for it to collect")
    for x,title in ((108,"Seasonal stream"),(489,"Diversion channel"),(869,"Storage basin")):
        panel(d,x,227,x+302,482,title)
    wave(d,[(153,367),(230,343),(286,361),(371,344)])
    wave(d,[(538,376),(591,335),(649,367),(741,342)])
    d.ellipse((939,315,1104,418),fill=PALETTE["deep"],outline=PALETTE["blue"],width=4)
    arrow(d,(422,351),(477,351))
    arrow(d,(803,351),(858,351))
    label(d,641,532,"The basin alone cannot tell us how it filled.",24,"quiet",True,"mt")
    return im


def rock():
    im,d=frame(5,"A reservoir cut into rock","Conceptual cross-section of a southern storage basin")
    d.polygon([(190,329),(430,329),(471,363),(484,401),(558,444),
               (828,444),(914,329),(1100,329),(1100,551),(190,551)],fill=PALETTE["rock"])
    d.polygon([(493,409),(858,409),(828,444),(558,444)],fill=PALETTE["deep"])
    d.line((493,408,858,408), fill=PALETTE["blue"],width=4)
    for y in (470,494,516):
        d.line((223,y,1060,y), fill="#9c714a",width=3)
    label(d,643,232,"Storage space",32,"ink",True,"mt")
    arrow(d,(647,277),(647,383),"gold")
    label(d,924,496,"Solid rock",25,"ink",True)
    return im


def overflow():
    im,d=frame(6,"When the basin is full","How an overflow route can carry away surplus water")
    panel(d,185,203,1091,565,"A simplified overflow section")
    channel(d,326,327,outlet=True)
    wave(d,[(749,394),(825,394),(895,408),(995,413)])
    arrow(d,(867,405),(976,413))
    label(d,847,471,"Surplus water leaves",27,"blue",True,"mt")
    return im


def evidence():
    im,d=frame(7,"What stone can tell us","Evidence of engineering is not a record of daily routines")
    panel(d,102,207,620,552,"What survives")
    panel(d,662,207,1179,552,"What remains unknown")
    for i,t in enumerate(("Reservoirs and channels","Clues to how water moved")):
        label(d,148,326+75*i,t,24,"ink")
    for i,t in enumerate(("Who fetched water on a given day","Which daily rules applied")):
        label(d,696,326+75*i,t,24,"quiet")
    return im


def summary():
    im,d=frame(8,"The whole system at a glance","Three jobs: redirect, store, and give extra water an exit")
    wave(d,[(126,368),(287,335),(418,360),(560,329)])
    arrow(d,(493,352),(599,374))
    d.ellipse((601,311,874,476),fill=PALETTE["deep"],outline=PALETTE["blue"],width=5)
    wave(d,[(867,390),(974,396),(1075,438),(1143,450)])
    arrow(d,(1039,425),(1140,448))
    label(d,159,281,"1  Seasonal flow",28,"blue",True)
    label(d,744,385,"2  Store",28,"ink",True,"mt")
    label(d,918,511,"3  Release extra flow",23,"blue",True)
    return im


def create(out):
    out=Path(out)
    pin=json.loads((out/"compact_storyboard.json").read_text(encoding="utf-8"))
    scenes=[s for act in pin["result"]["acts"] for s in act["scenes"]]
    if (pin.get("key") != FROZEN_KEY or len(scenes) != 9
            or pin["result"] != json.loads(Path("ops/dec11-dholavira-storyboard.json").read_text(encoding="utf-8"))):
        raise ValueError("Diagrams require the exact reviewed outline")
    draws=(None,None,seasonal,diversion,route,rock,overflow,evidence,summary)
    images=[]; credits=[]
    for i,draw in enumerate(draws):
        p=out/f"dholavira-original-schematic-{i+1:02d}.png"
        if draw is None:
            if hashlib.sha256(p.read_bytes()).hexdigest()!=OPENING_HASHES[i]:
                raise ValueError("Reviewed opening plate changed")
        else:
            draw().save(p)
        if validate_source_image(p)["width"]!=1280:
            raise ValueError("Wrong plate size")
        images.append(p)
        source=PLAN if i in (1,2) else WATER
        credits.append({"scene":i+1,"kind":"original_editorial_schematic","source":source,
                        "url":source,"source_url":source,"license":"Original artwork; ASI plan cited as evidence",
                        "credit":"Original explanatory schematic based on ASI plans; not to scale."})
    if len({hashlib.sha256(p.read_bytes()).hexdigest() for p in images})!=len(scenes):
        raise ValueError("Each scene needs distinct art")
    return images,credits
