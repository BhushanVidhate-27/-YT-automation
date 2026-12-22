import copy
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
import wave

import script_cinematography as cine
import script_editor_preview as p
import script_shot_render as render

ROOT=Path(__file__).resolve().parents[1]


def bundle(fixture="roman-tree"):
    s=json.loads((ROOT/"feedback"/"script-preview"/(fixture+".json")).read_text(encoding="utf-8"))
    b,d=s["brief"],s["variants"]["after"]["draft"]
    ed=p.editor_packet(b,d)
    ids=[row["id"] for row in d["scenes"]]
    review={"schema_version":1,"source":"human","brief_digest":ed["brief_digest"],
            "draft_digest":ed["draft_digest"],"scene_ids":ids,"verdict":"approve",
            "checks":dict.fromkeys(p.required_checks(b),True),"notes":[]}
    approved=p.finalize(b,d,review)
    lang="hi"
    offset=0
    spans=[]
    times={}
    for i,row in enumerate(d["scenes"]):
        ms=(820,1110,1370)[i%3]
        times[row["id"]]=ms
        spans.append({"id":row["id"],"start_ms":offset,"end_ms":offset+ms,
                      "text_digest":p.digest(row["narration_hi"])})
        offset+=ms
    env={"brief":b,"draft":d,"review":review,
         "shot_timing":{"basis":"measured","language":lang,"scene_ms":times},
         "audition_report":{"handoff_digest":approved["preview_handoff_digest"],"lines":{lang:spans}}}
    items=[]
    for i,row in enumerate(d["scenes"]):
        base={"size":"medium","angle":"level","camera":"locked","side":"neutral",
              "entry":"open" if i==0 else "cut","hold":"none","hold_reason":"",
              "focus":"Action at the center of frame","layout":"Clear bottom caption area",
              "light":"Warm light from the left","action":row["action"],
              "why_now":"Show what changes in the approved storyboard","changes":[]}
        end=times[row["id"]]
        shots=[{**base,"start_ms":0,"end_ms":end}]
        if i==0:
            shots=[{**base,"start_ms":0,"end_ms":400,"changes":[{"at_ms":200,"see":"Visible movement along the cloth"}]},
                   {**base,"entry":"match_action","size":"close","start_ms":400,"end_ms":end}]
        items.append({"id":row["id"],"shots":shots})
    env["director_plan"]={"plan_digest":cine.packet(env)["plan_digest"],"scenes":items}
    return env,offset


def input_file(path, color, *, seconds=None):
    src=f"color=c={color}:s=180x320:r=24" + ("" if seconds is None else f":d={seconds}")
    tail=["-frames:v","1"] if seconds is None else ["-c:v","libx264","-pix_fmt","yuv420p"]
    subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-f","lavfi","-i",src,*tail,
                    "-threads","1",str(path)],capture_output=True,check=True)


def make_project(folder, env, millis):
    assets=folder/"assets"; assets.mkdir()
    audition=folder/"audition"; audition.mkdir()
    (folder/"envelope.json").write_text(json.dumps(env,ensure_ascii=False),encoding="utf-8")
    audio=audition/"narration_hi.wav"
    with wave.open(str(audio),"wb") as f:
        f.setparams((1,2,16000,0,"NONE","not compressed"))
        f.writeframes(bytes(32*millis))
    return assets,audio


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"needs real FFmpeg")
class ShotsRender(unittest.TestCase):
    def test_real_cut_color_at_exact_frame_and_preview_only(self):
        env,millis=bundle("cato-sacred-grove")
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            assets,audio=make_project(d,env,millis)
            input_file(assets/"s01-01.mp4","red",seconds=.6)
            input_file(assets/"s01-02.png","blue")
            for scene in env["director_plan"]["scenes"][1:]:
                input_file(assets/f"{scene['id']}-01.png","green")
            movie=d/"demo.mp4"
            result=render.render(env,assets,audio,movie,resolution=(180,320))
            self.assertFalse(result["publish_allowed"])
            self.assertTrue(result["staging_labels_burned"])
            self.assertTrue(result["captions_burned"])
            self.assertEqual(result["rendered_frames"],render.frames(millis))
            def sample(n):
                o=subprocess.check_output(["ffmpeg","-v","error","-i",str(movie),
                    "-vf",f"select=eq(n\\,{n}),crop=2:2:40:140","-frames:v","1",
                    "-pix_fmt","rgb24","-f","rawvideo","-"])
                return tuple(o[:3])
            before=sample(render.frames(400)-1)
            after=sample(render.frames(400))
            self.assertGreater(before[0],before[2]+100)
            self.assertGreater(after[2],after[0]+100)

    def test_motion_plan_refuses_a_still(self):
        env,millis=bundle()
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            assets,audio=make_project(d,env,millis)
            input_file(assets/"s01-01.png","red")
            with self.assertRaisesRegex(ValueError,"provide a motion clip"):
                render.render(env,assets,audio,d/"demo.mp4",resolution=(180,320))
            self.assertFalse((d/"demo.mp4").exists())

    def test_refuses_timing_mismatch_and_unsafe_or_ambiguous_assets(self):
        env,millis=bundle()
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            assets,audio=make_project(d,env,millis-20)
            with self.assertRaisesRegex(ValueError,"audio does not match"):
                render.render(env,assets,audio,d/"demo.mp4",resolution=(180,320))
            (assets/"s01-01.mp4").symlink_to(audio)
            with self.assertRaisesRegex(ValueError,"exactly one regular"):
                render.asset(assets,"s01-01")
            (assets/"s01-01.mp4").unlink()
            (assets/"s01-01.mp4").write_bytes(b"m")
            (assets/"s01-01.png").write_bytes(b"p")
            with self.assertRaisesRegex(ValueError,"exactly one regular"):
                render.asset(assets,"s01-01")

    def test_rejects_planned_timeline_even_if_story_matches(self):
        env,millis=bundle()
        env["shot_timing"]["basis"]="planned"
        env["director_plan"]["plan_digest"]=cine.packet(env)["plan_digest"]
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            assets,audio=make_project(d,env,millis)
            with self.assertRaisesRegex(ValueError,"measured audition"):
                render.render(env,assets,audio,d/"demo.mp4",resolution=(180,320))
