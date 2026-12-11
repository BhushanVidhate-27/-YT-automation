"""Independent private editorial preview, no image inference and no YouTube writes."""
import asyncio
import base64
import hashlib
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import textwrap

import edge_tts
from PIL import Image, ImageDraw, ImageFont

W,H=540,960
PAPER="#f5e6c8"; INK="#3f3029"; GOLD="#ba6c41"; COOL="#4f766f"; MOSS="#727a49"
EPISODES={
 "en":{
 "title":"They Made Bread Before They Farmed",
 "source":"https://pubmed.ncbi.nlm.nih.gov/30012614/",
 "reference":"ahXokfyHstY",
 "voice":"en-US-GuyNeural",
 "beats":[
 ("No farms. So where did the bread come from?", "seed"),
 ("At Shubayqa in Jordan, archaeologists found tiny charred crumbs.", "crumb"),
 ("Hunter-gatherers had gathered wild grain and other plants.", "gather"),
 ("Careful analysis points to a flat, bread-like food.", "flat"),
 ("Those crumbs are about fourteen thousand four hundred years old.", "time"),
 ("They do not name the first baker. They show what was possible.", "payoff"),
 ]},
 "hi":{
 "title":"प्राचीन लोग घास का बिस्तर राख पर क्यों बनाते थे?",
 "source":"https://pubmed.ncbi.nlm.nih.gov/32792402/",
 "reference":"SZdmpB4nSqM",
 "voice":"hi-IN-SwaraNeural",
 "beats":[
 ("पत्थर पर सोना मुश्किल था। लेकिन घास के नीचे राख क्यों?", "cave"),
 ("दक्षिण अफ्रीका की बॉर्डर गुफा में घास के पुराने निशान मिले।", "grass"),
 ("लोग गुफा के पीछे राख पर घास बिछाते थे।", "layers"),
 ("ये निशान कम से कम दो लाख साल पुराने हैं।", "time"),
 ("राख रेंगते कीड़ों को रोकती होगी। यह एक अनुमान है।", "insects"),
 ("पुराने बिस्तर जलाने से भी कुछ राख बनी होगी।", "payoff"),
 ]}}
OUT=Path("editorial-previews")

def sh(*args):
 return subprocess.check_output(args,text=True,timeout=55)

def font(n,lang,bold=False):
 name=("NotoSansDevanagari-" if lang=="hi" else "NotoSans-")+("Bold" if bold else "Regular")+".ttf"
 return ImageFont.truetype("/usr/share/fonts/truetype/noto/"+name,n)

def label_lines(draw,line,lang):
 f=font(32,lang,True)
 rows=[]
 words=line.split()
 while words:
  row=words.pop(0)
  while words and draw.textlength(row+" "+words[0],font=f)<420:row+=" "+words.pop(0)
  rows.append(row)
 if len(rows)>3:raise RuntimeError("Caption is too wide for the preview")
 for i,row in enumerate(rows):
  draw.text((270,735+i*44),row,font=f,anchor="mt",fill=PAPER)

def frame(lang,idx,t):
 line,kind=EPISODES[lang]["beats"][idx]
 dxy=round(9*math.sin(t*3.1))
 im=Image.new("RGB",(W,H),PAPER);d=ImageDraw.Draw(im)
 for y in range(310,685):
  c=240-int((y-310)/7)
  d.line((0,y,W,y),fill=(c+5,c-9,c-26))
 d.rectangle((0,684,W,H),fill=INK)
 d.line((42,95,498,95),fill=GOLD,width=3)
 d.text((42,48),"DAILY LIFE  /  ARCHAEOLOGY" if lang=="en" else "रोज़मर्रा की ज़िंदगी  /  पुरातत्व",font=font(25,lang,True),fill=INK)
 for j in range(6):
  d.rounded_rectangle((43+j*78,920,105+j*78,929),4,fill=GOLD if j<=idx else "#8b7769")
 d.text((42,107),f"{idx+1:02d} / 06",font=font(17,"en",True),fill=COOL)

 def stick(x,y):
  d.ellipse((x-27,y-72,x+27,y-18),outline=INK,width=7,fill="#f5dba9")
  d.ellipse((x+3,y-48,x+7,y-44),fill=INK)
  d.arc((x-3,y-45,x+18,y-32),0,135,fill=INK,width=2)
  d.line((x,y-17,x+3,y+64),fill=INK,width=8)
  d.line((x+3,y+64,x-23,y+110,x-44,y+114),fill=INK,width=7)
  d.line((x+3,y+64,x+29,y+105,x+50,y+108),fill=INK,width=7)
  d.line((x+1,y+10,x-34,y+43,x-50,y+26),fill=INK,width=7)
  d.line((x+1,y+10,x+45,y+33,x+73,y+10+dxy),fill=INK,width=7)
 stick(132,475)
 if lang=="en":
  d.ellipse((218,523,479,568),fill="#745a45")
  if kind=="crumb":
   for j in range(14):
    x=245+j*14;y=473+(j%4)*12
    d.ellipse((x,y,x+8+(j%3)*4,y+10),fill=INK)
   d.ellipse((273,400,400,525),outline=COOL,width=10)
   d.line((384,506,445,565),fill=COOL,width=13)
  elif kind in ("seed","gather"):
   for j in range(6):
    x=243+j*37
    d.line((x,533,x+15,375+j%2*18),fill=MOSS,width=5)
    for k in range(5):
     y=400+k*22
     d.ellipse((x-6,y,x+19,y+10),fill=GOLD)
  else:
   d.ellipse((226,445+dxy//3,475,540+dxy//3),fill=GOLD,outline=INK,width=4)
   for j in range(14):
    x=246+j*15;y=476+(j%4)*8
    d.ellipse((x,y,x+6,y+4),fill="#874526")
 else:
  d.arc((35,235,520,716),180,360,fill="#716052",width=22)
  d.polygon(((229,537),(439,508),(486,562),(267,595)),fill="#7f716a",outline=INK,width=3)
  if kind not in ("cave",):
   for j in range(16):
    x=231+j*15
    d.line((x,528+(j%4)*9,x+35,505+(j%4)*7+dxy//3),fill=MOSS,width=5)
  if kind=="insects":
   for j in range(3):
    x=440+j*16+dxy;y=619+5*j
    d.ellipse((x,y,x+7,y+4),fill=INK)
    d.line((x,y-4,x+7,y+7),fill=INK,width=2)
 label_lines(d,line,lang)
 return im

def duration(path):
 return float(sh("ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(path)).strip())

async def main(lang):
 es=EPISODES[lang];OUT.mkdir(exist_ok=True)
 seq=[]; durations=[]; contact=Image.new("RGB",(540,640))
 for i,(line,kind) in enumerate(es["beats"]):
  audio=OUT/f"{lang}-{i}.mp3"
  await edge_tts.Communicate(line,es["voice"],rate="+7%").save(str(audio))
  heard=duration(audio)
  span=max(4.4,min(6.6,heard+0.30))
  if heard<1 or heard>6.3:raise RuntimeError("Voice not in approved caption window")
  durations.append(heard);f=OUT/f"{lang}-{i}.mp4";seq.append(f.name)
  args=["ffmpeg","-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","540x960","-r","24","-i","-","-i",str(audio),
        "-af","loudnorm=I=-16:TP=-2:LRA=7,apad","-t",str(span),"-vf","scale=720:1280,format=yuv420p",
        "-c:v","libx264","-preset","ultrafast","-crf","25","-c:a","aac","-ar","48000","-ac","1",str(f)]
  with subprocess.Popen(args,stdin=subprocess.PIPE) as child:
   try:
    for n in range(math.ceil(span*24)):
     child.stdin.write(frame(lang,i,n/24).tobytes())
   finally:child.stdin.close()
   if child.wait()!=0:raise RuntimeError("Preview encoder failed")
  contact.paste(frame(lang,i,1).resize((180,320)),(i%3*180,i//3*320))
 manifest=OUT/f"{lang}-shots.txt";manifest.write_text("".join(f"file '{p}'\n" for p in seq))
 name=f"ancient-life-{lang}-editorial-preview.mp4";final=OUT/name
 subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-f","concat","-safe","1","-i",str(manifest),
  "-c","copy","-movflags","+faststart",str(final)],check=True,timeout=45)
 subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(final),"-f","null","-"],check=True,timeout=45)
 length=duration(final)
 if not 25<=length<=40:raise RuntimeError("Wrong preview runtime")
 d=hashlib.sha256(final.read_bytes()).hexdigest()
 receipt={"title":es["title"],"file":name,"sha256":d,"length":length,"language":lang,"draft_only":True,
          "source":es["source"],"reference_video_id":es["reference"],"image_inference_calls":0}
 (OUT/f"{lang}-preview.json").write_text(json.dumps(receipt,ensure_ascii=False),encoding="utf-8")
 buf=io.BytesIO();contact.save(buf,format="JPEG",quality=65,optimize=True)
 print("EDITORIAL_CONTACT",lang,base64.b64encode(buf.getvalue()).decode())
 print("EDITORIAL_RECEIPT",json.dumps(receipt,ensure_ascii=False))

if __name__=="__main__":
 lang=sys.argv[1]
 if lang not in EPISODES or os.getenv("PUBLISH")!="false":raise SystemExit("Private preview only")
 asyncio.run(main(lang))
