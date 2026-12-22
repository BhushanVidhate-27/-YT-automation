import os
import unittest
from unittest.mock import patch
import ancient_human_life as life
import cartoon_fiction as fiction


class AncientDailyLifeDiscoveryTest(unittest.TestCase):
    def test_two_lanes_cannot_overlap_and_have_only_verified_idea_sources(self):
        a=list(life.premises("v1"))
        b=list(life.premises("v2"))
        self.assertGreaterEqual(len(a),6)
        self.assertGreaterEqual(len(b),6)
        self.assertFalse({x["id"] for x in a}.intersection(x["id"] for x in b))
        for p in a+b:
            self.assertEqual(p["genre"],life.GENRE)
            self.assertEqual(p["reference_channel_id"],life.REFERENCE_CHANNEL_ID)
            self.assertRegex(p["reference_video_id"],r"^[A-Za-z0-9_-]{11}$")
            self.assertTrue(all(u.startswith("https://") and "youtube.com" not in u for u in p["source_urls"]))
        with self.assertRaises(ValueError):
            list(life.premises("other"))

    @patch.dict(os.environ,{life.MODE:"true","PDF_TOPIC_MODE":"true"},clear=True)
    def test_new_lane_wins_even_with_old_pdf_flag_and_respects_reservations(self):
        lane=list(life.premises("v1"))
        self.assertEqual(list(fiction.premises("v1")),lane)
        selected=fiction.available_premises("v1",{lane[0]["id"]},{fiction.normalized(lane[1]["topic"])})
        self.assertEqual(selected,lane[2:])
        with self.assertRaisesRegex(fiction.ShortsTopicExhausted,"ANI STICKLY"):
            fiction.available_premises("v1",{p["id"] for p in lane},set())
        with self.assertRaisesRegex(ValueError,"daily-life topic lock"):
            fiction.validate_lock({"genre":"pdf-ancient-history"},{})

    @patch.dict(os.environ,{life.MODE:"true","SHORTS_RESUME_RUN_ID":"48699071580"},clear=True)
    def test_explicit_legacy_resume_never_authorizes_a_different_identity(self):
        self.assertTrue(life.allows_legacy_pdf_resume("48699071580"))
        self.assertFalse(life.allows_legacy_pdf_resume("49000000000"))
        with self.assertRaisesRegex(ValueError,"Unknown reserved"):
            fiction.validate_lock({"genre":"pdf-ancient-history","catalog_id":"missing"},{})

    @patch.dict(os.environ,{life.MODE:"true"},clear=True)
    def test_unverified_idea_reference_is_rejected(self):
        from hashlib import sha256
        p=next(life.premises("v2"))
        brief={"genre":life.GENRE,"topic":p["topic"],"catalog_id":p["id"],"source_urls":p["source_urls"],
               "source_sha256":sha256(p["text"].encode()).hexdigest(),"lane":p["lane"],
               "reference_channel_id":"unexpected","reference_video_id":p["reference_video_id"]}
        with self.assertRaisesRegex(ValueError,"reference lock mismatch"):
            fiction.validate_lock(brief,{})

    @patch.dict(os.environ,{life.MODE:"true","SHORTS_TOPIC_VARIANT":"v2"},clear=True)
    def test_real_catalog_entrypoint_selects_the_hindi_workflow_lane(self):
        import shorts_stages as stages
        row=next(life.premises("v2"))
        brief={**row,"catalog_id":row["id"]}
        saved={"ids":["an-old-id"],"topics":["a used topic"]}
        example_scripts={"en":{"title":"Example test title"}, "hi":{"title":"उदाहरण शीर्षक"}}
        with patch.object(stages,"read",return_value=saved), patch.object(stages.b,"save") as write, \
                patch.object(fiction,"plan",return_value=(brief,example_scripts,{})) as plan, \
                patch.object(stages.catalog,"select",side_effect=AssertionError("old catalog must not run")):
            stages.select_catalog()
        plan.assert_called_once_with("v2",{"an-old-id"},{"a used topic"}, preflight=stages.preflight_candidate)
        write.assert_any_call("short_brief.json",brief)
        write.assert_any_call("reference_research.json",{"evidence":[{"id":row["id"]}],"failures":[]})

    def test_long_preview_automatic_seed_is_stable_and_uses_independent_evidence(self):
        seed=life.documentary_seed("48821857600")
        self.assertEqual(seed,life.documentary_seed("48821857600"))
        self.assertEqual(seed["source"]["channel_id"],life.REFERENCE_CHANNEL_ID)
        self.assertEqual(seed["source"]["role"],"idea_only")
        self.assertEqual(seed["editorial_status"],"UNREVIEWED")
        self.assertEqual(seed["research"]["genre"],life.GENRE)
        self.assertTrue(seed["research"]["curated_facts_and_uncertainty"])
        self.assertTrue(all("youtube.com" not in url for url in seed["research"]["source_urls"]))
        with self.assertRaisesRegex(ValueError,"workflow run ID"):
            life.documentary_seed("")


    @patch.dict(os.environ,{life.MODE:"true","SHORTS_TOPIC_VARIANT":"v1"},clear=True)
    def test_manual_reference_entrypoint_accepts_only_the_exact_ani_stickly_channel(self):
        from pathlib import Path
        from types import SimpleNamespace
        import manual_pipeline
        import shorts_youtube_api
        ids={p["reference_video_id"] for p in life.premises("v1")}
        rows=[{"id":i,"snippet":{"title":"Public reference","channelId":life.REFERENCE_CHANNEL_ID},
               "status":{"privacyStatus":"public"}} for i in ids]
        api=SimpleNamespace(videos=lambda: SimpleNamespace(list=lambda **_: SimpleNamespace(
            execute=lambda: {"items": rows})))
        with patch.object(manual_pipeline,"settings",return_value=("en",True,Path("."))), \
                patch.object(shorts_youtube_api,"client",return_value=api), \
                patch.object(manual_pipeline,"write") as write:
            manual_pipeline.discover("es")
            self.assertEqual({r["video_id"] for r in write.call_args.args[1]["candidates"]},ids)
            rows[0]["snippet"]["channelId"]="unrelated"
            with self.assertRaisesRegex(RuntimeError,"Unverified ancient daily-life reference"):
                manual_pipeline.discover("es")
            self.assertEqual(write.call_count,1)
