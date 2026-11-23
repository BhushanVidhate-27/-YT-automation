"""Pre-release integration checks using local media and mocked cloud APIs.

Runs a real H264/AAC FFmpeg render and final audio mastering without using any
LLM, cloud image API, Google OAuth secrets, or YouTube quota.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch

from PIL import Image,ImageDraw

import audio_engine
import captioning
import documentary_v2 as documentary
import drive_handoff as drive
import production_preflight as preflight
import production_standards as standards
import youtube_packaging as packaging
import youtube_uploader as uploader


class OvernightReadinessTests(unittest.TestCase):
    def test_configuration_validation_never_requires_exposing_secrets(self):
        env={key:"example" for key in preflight.REQUIRED}
        env.update({"MODEL_BASE_URL":"https://models.example.com/v1",
                    "GOOGLE_DRIVE_FOLDER_ID":"folder123",
                    "CLOUDFLARE_ACCOUNT_ID":"account",
                    "CLOUDFLARE_API_TOKEN":"token"})
        self.assertEqual(preflight.validate_environment(env)["config"],"OK")
        bad=dict(env);bad["YOUTUBE_REFRESH_TOKEN"]=""
        with self.assertRaisesRegex(preflight.PreflightError,"YOUTUBE_REFRESH_TOKEN"):
            preflight.validate_environment(bad)
        bad=dict(env);bad["MODEL_BASE_URL"]="http://insecure.example.com"
        with self.assertRaisesRegex(preflight.PreflightError,"HTTPS"):
            preflight.validate_environment(bad)

    def test_remote_preflight_is_read_only_and_verifies_google_accounts(self):
        env={key:"example" for key in preflight.REQUIRED}
        env.update({"MODEL_BASE_URL":"https://models.example.com/v1",
                    "GOOGLE_DRIVE_FOLDER_ID":"folder123",
                    "CLOUDFLARE_ACCOUNT_ID":"account",
                    "CLOUDFLARE_API_TOKEN":"token"})
        scopes=("https://www.googleapis.com/auth/youtube.upload "
                "https://www.googleapis.com/auth/youtube.readonly")
        responses=[
            {"access_token":"private_drive_token"},
            {"access_token":"private_youtube_token","scope":scopes},
            {"id":"folder123","mimeType":"application/vnd.google-apps.folder","trashed":False},
            {"items":[{"id":"channel123"}]}]
        with patch.object(preflight,"api_request",side_effect=responses) as mocked:
            result=preflight.verify_remote(env)
        self.assertEqual(result["youtube_channel"],"OK")
        self.assertEqual(result["drive_folder"],"OK")
        self.assertEqual(mocked.call_count,4)
        self.assertTrue(all("youtube/v3/channels" not in str(c.args[0]) or
                            c.kwargs.get("method","GET")=="GET"
                            for c in mocked.call_args_list))

    def test_packaging_source_attributions_have_actual_newlines(self):
        chapters=packaging.chapters_from_durations([18.0]*12)
        desc=packaging.description("Historical irrigation","en",chapters,
             "YT-AUTO-EPISODE:gha_2_1:en",
             [{"credit":"Historian A","license":"CC BY 4.0",
               "source_url":"https://commons.wikimedia.org/wiki/File:Example"}])
        self.assertIn("\n\nMedia credits (review license terms):\nHistorian A",desc)
        self.assertNotIn("\\n",desc)

    def test_uploader_checkpoint_retries_thumbnail_without_reuploading_video(self):
        youtube=Mock()
        youtube.videos.return_value.list.return_value.execute.return_value={
            "items":[{"id":"en_id","status":{"privacyStatus":"private"}},
                     {"id":"hi_id","status":{"privacyStatus":"private"}}]}
        expected=[{"name":x,"drive_id":x,"size":1000} for x in
                  ("documentary_en.mp4","documentary_hi.mp4",
                   "render_report.json","thumbnail_en_1.jpg","thumbnail_hi_1.jpg")]
        manifest={"production_id":"gha_2_1","status":"READY","files":expected,"youtube":{}}
        pack={"title":"Original Roman History","description":"Original educational history",
              "title_variants":["Original Roman History","Roman Origins","Roman Aqueducts"],
              "privacyStatus":"private","language":"en"}
        with patch.object(uploader,"read_packaging",return_value=pack), \
             patch.object(uploader,"upload_private",side_effect=["en_id","hi_id"]) as upload, \
             patch.object(uploader,"upload_thumbnail",side_effect=[
                 RuntimeError("Transient thumbnail API error"),True,True]) as thumb, \
             patch.object(uploader,"download_media") as download, \
             patch.object(uploader,"update_manifest"):
            def fake_download(service,item_id,dest):
                Path(dest).write_bytes(b"0"*1000)
                return Path(dest)
            download.side_effect=fake_download
            with self.assertRaisesRegex(RuntimeError,"Transient thumbnail"):
                uploader.process(Mock(),youtube,{},{"id":"ready"},manifest,live=True)
            self.assertEqual(manifest["youtube"]["en"]["id"],"en_id")
            # Retry must use existing en_id and upload only the missing HI video.
            result=uploader.process(Mock(),youtube,{},{"id":"ready"},manifest,live=True)
        self.assertEqual(upload.call_count,2)
        self.assertEqual(thumb.call_count,3)
        self.assertEqual(result["youtube"]["hi"]["id"],"hi_id")
        self.assertEqual(manifest["status"],"UPLOADED_PRIVATE")

    def test_drive_ready_uploaded_last_after_required_packaging(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            required=[
                "documentary_en.mp4","documentary_hi.mp4","script.json",
                "render_report.json","scene_plan.json","quality_report.json",
                "captions_en.srt","captions_hi.srt","media_credits.json",
                "script_audit.json","narration_plan_en.json",
                "narration_plan_hi.json","audio_master_report.json",
                "packaging_en.json","packaging_hi.json"]
            required += [f"thumbnail_{lang}_{i}.jpg"
                         for lang in ("en","hi") for i in (1,2,3)]
            for name in required:
                (root/name).write_bytes(b"x"*150)
            events=[]
            class FakeService:
                def files(self):return self
                def create(self,body,media_body,fields):
                    events.append(("READY",body["name"]))
                    return SimpleNamespace(execute=lambda: {
                        "id":"ready_id","size":media_body.size()})
            def record_upload(service,folder,source):
                name=Path(source).name
                events.append(("asset",name))
                return {"name":name,"drive_id":"file_"+name,"size":Path(source).stat().st_size}
            with patch.object(drive,"drive_client",return_value=FakeService()), \
                 patch.object(drive,"create_folder",return_value="episode_folder"), \
                 patch.object(drive,"list_children",return_value=[]), \
                 patch.object(drive,"upload_file",side_effect=record_upload), \
                 patch.dict(os.environ,{"GOOGLE_DRIVE_FOLDER_ID":"folder_root"}):
                result=drive.upload_ready(root,"gha_777_1")
            self.assertEqual(result["manifest_id"],"ready_id")
            self.assertEqual(len(result["files"]),len(required))
            self.assertEqual(events[-1],("READY","READY.json"))
            self.assertEqual({name for kind,name in events if kind=="asset"},set(required))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "FFmpeg and ffprobe required for media integration")
    def test_real_ffmpeg_render_master_captions_and_thumbnail_pack(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);work=root/"scenes";work.mkdir()
            img=root/"keyframe.jpg"
            pic=Image.new("RGB",(1280,720),(33,62,80))
            pen=ImageDraw.Draw(pic)
            pen.rectangle((640,150,1100,540),fill=(190,147,83))
            pen.ellipse((780,180,990,400),fill=(235,210,154))
            pic.save(img,quality=90)
            voice=root/"narration.wav"
            subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",
                            "-f","lavfi","-i","sine=frequency=500:sample_rate=48000",
                            "-t","8","-c:a","pcm_s16le",str(voice)],
                           check=True,timeout=45)
            scenes=["Ancient engineers created the canal.",
                    "The water later reached the city."]
            edits=[{"camera":"push_in","shot_type":"illustration",
                    "overlay_type":"none","transition":"cut"} for _ in scenes]
            env={"VIDEO_WIDTH":"1280","VIDEO_HEIGHT":"720","VIDEO_FPS":"24",
                 "MAX_SHOT_SECONDS":"8","MIN_SHOTS_PER_MINUTE":"10",
                 "TARGET_SHOTS_PER_MINUTE":"12","AUDIO_MASTERING":"true"}
            with patch.dict(os.environ,env), \
                 patch.object(documentary,"OUT",root), \
                 patch.object(documentary,"WORK",work):
                try:
                    result=documentary.render_language([img,img],[4.0,4.0],
                                                    voice,"en",edits)
                except ValueError:
                    movie=root/"documentary_en.mp4"
                    if movie.exists():
                        print("ACTUAL_VIDEO_FFPROBE",standards.ffprobe(movie),flush=True)
                    raise
                self.assertTrue(result.exists())
                audio_info=audio_engine.master(result)
                self.assertTrue(audio_info["enabled"])
                qa=standards.validate_video(result,8.0,require_mastered=True)
                self.assertEqual(qa["fps"],24)
                self.assertEqual(qa["width"],1280)
                self.assertEqual(qa["video_codec"],"h264")
                srt=captioning.save_srt(scenes,[4.0,4.0],root/"captions_en.srt")
                self.assertTrue(captioning.validate_srt(srt,8.0)["caption_count"]>=2)
                with open(root/"shot_plan_en.json",encoding="utf-8") as stream:
                    import json
                    plan=json.load(stream)
                self.assertGreaterEqual(plan["shots_per_minute"],10)
                self.assertEqual(plan["unique_source_images"],1)
                # Real full-length video is not necessary for testing thumbnails;
                # 8-second fixture is intentionally below auto-chapter minimum.
                package=packaging.safe_metadata("History of Aqueducts","en",
                    packaging.chapters_from_durations([15.0]*10),
                    "YT-AUTO-EPISODE:PRODUCTION_ID:en")
                self.assertEqual(package["privacyStatus"],"private")
                thumbnail=packaging.render_thumbnail(
                    img,root/"thumbnail_en_1.jpg","Roman aqueducts")
                self.assertTrue(thumbnail.exists())
                self.assertLess(thumbnail.stat().st_size,2_000_000)


if __name__=="__main__":
    unittest.main()
