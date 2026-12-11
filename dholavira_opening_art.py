"""Original explanatory artwork for one reviewed Dholavira opening, not site photos."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FROZEN_KEY = "809ec6d7c2276f2da760415bb1c3145730a2a3e12210d407d180d1d998cc24c9"
TITLE = "How an Ancient City Stored Water in the Rann of Kutch"
PLAN = "https://whc.unesco.org/document/184543#page=13"
WATER = "https://whc.unesco.org/document/185385#page=44"
PALETTE = {"ink":"#f5e9d3", "quiet":"#c0ad91", "dark":"#142522", "panel":"#1c332e",
           "gold":"#f4b75e", "rock":"#bf8f61", "blue":"#65d6df", "deep":"#285b59"}

def font(size, bold=False):
    names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
             "NotoSans-Bold.ttf" if bold else "NotoSans-Regular.ttf"]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    raise RuntimeError("No suitable diagram font")

def label(d, x, y, s, size=25, tint="ink", bold=False, anchor=None):
    d.text((x,y), s, font=font(size,bold), fill=PALETTE[tint], anchor=anchor)

def arrow(d, a, b, color="blue"):
    import math
    d.line([a,b], fill=PALETTE[color], width=5)
    ang=math.atan2(b[1]-a[1], b[0]-a[0])
    head=[b]+[(b[0]-17*math.cos(ang+delta),b[1]-17*math.sin(ang+delta)) for delta in (-.55,.55)]
    d.polygon(head, fill=PALETTE[color])

def canvas(index, heading, sub):
    im = Image.new("RGB", (1280,720), PALETTE["dark"])
    d = ImageDraw.Draw(im)
    for x in range(92,1190,60):
        d.line((x,155,x,606), fill="#1b302d", width=1)
    for y in range(170,610,60):
        d.line((85,y,1190,y), fill="#1b302d", width=1)
    label(d,85,47,"DHOLAVIRA  /  WATER WORKS",20,"gold",True)
    label(d,1190,47,f"{index+1:02d} / 02",20,"gold",True,"ra")
    label(d,85,82,heading,44,"ink",True)
    label(d,88,140,sub,22,"quiet")
    d.line((86,620,1194,620),fill="#48615a",width=2)
    label(d,86,643,"EXPLANATORY SCHEMATIC  /  NOT TO SCALE",18,"quiet",True)
    label(d,1191,643,"ASI site plans via UNESCO World Heritage Centre",18,"quiet",False,"ra")
    return im,d

def basin():
    im,d=canvas(0,"Where would the water collect?","A simplified cutaway of a rock-cut storage basin")
    profile=[(115,319),(319,319),(319,358),(379,358),(379,398),(440,398),
             (440,438),(504,438),(504,479),(568,479),(568,520),(879,520),
             (916,340),(1164,340)]
    d.polygon(profile+[(1164,578),(115,578)],fill=PALETTE["rock"])
    for y in (534,550,567):
        d.line((134,y,1147,y),fill="#9c714a",width=3)
    d.line(profile,fill=PALETTE["ink"],width=4)
    label(d,676,450,"Storage basin",36,"ink",True,"mt")
    label(d,921,388,"Cut rock",26,"ink",True)
    arrow(d,(271,432),(407,415),"gold")
    label(d,134,440,"Steps",25,"ink",True)
    return im

def streams():
    im,d=canvas(1,"Two seasonal streams","Site relationship only; no geographic outline is implied")
    north=[(182,267),(290,245),(409,266),(518,241),(657,261),(799,238),(920,268),(1097,246)]
    south=[(182,491),(303,472),(423,493),(556,477),(660,494),(788,475),(956,495),(1097,472)]
    for line in (north,south):
        d.line(line, fill=PALETTE["deep"], width=22, joint="curve")
        d.line(line, fill=PALETTE["blue"], width=5, joint="curve")
    d.rounded_rectangle((401,321,884,425),radius=20,fill=PALETTE["panel"],outline=PALETTE["gold"],width=4)
    label(d,642,348,"Dholavira",38,"ink",True,"mt")
    label(d,642,393,"Harappan settlement",20,"quiet",False,"mt")
    label(d,182,197,"Mansar  /  North",28,"blue",True)
    label(d,182,519,"Manhar  /  South",28,"blue",True)
    arrow(d,(1104,365),(1104,309),"gold")
    label(d,1104,286,"N",26,"gold",True,"mt")
    return im

def opening_visuals(plan, topic, output):
    out=Path(output)
    pin=json.loads((out/"compact_storyboard.json").read_text(encoding="utf-8"))
    scenes=[s for act in pin["result"]["acts"] for s in act["scenes"]]
    if (topic!=TITLE or pin["key"]!=FROZEN_KEY or len(plan)!=2 or
            [row["narration"] for row in plan] != [row["narration"] for row in scenes[:2]]):
        raise ValueError("Original diagrams are pinned to the two-scene Dholavira opening")
    images=[]
    credits=[]
    for i,(draw,source) in enumerate(((basin,WATER),(streams,PLAN))):
        path=out/f"dholavira-original-schematic-{i+1:02d}.png"
        draw().save(path)
        images.append(path)
        credits.append({"scene":i+1, "kind":"original_editorial_schematic",
                        "source":source, "url":source,
                        "credit":"Original schematic based on ASI site plan; not a site image."})
    return images,set(),credits,0
