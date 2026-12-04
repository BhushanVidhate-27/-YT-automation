import copy
import json
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave
from pathlib import Path
import unittest
from unittest.mock import Mock

import script_editor_preview as p
import script_editor_bridge as bridge
import script_cinematography as cine
from script_editor_demo import demo

EXAMPLE = Path(__file__).resolve().parents[1] / "feedback" / "script-preview" / "roman-tree.json"


class ScriptPreviewTests(unittest.TestCase):
    def setUp(self):
        self.fixture=json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.brief=self.fixture["brief"]
        self.after=self.fixture["variants"]["after"]["draft"]

    def review(self,draft,source="human"):
        pack=p.editor_packet(self.brief,draft)
        return {"schema_version":1,"source":source,"brief_digest":pack["brief_digest"],
            "draft_digest":pack["draft_digest"],"scene_ids":[s["id"] for s in draft["scenes"]],
            "verdict":"approve","checks":dict.fromkeys(p.required_checks(self.brief),True),"notes":[]}

    def test_before_after_fixture_reports_quality_not_live_performance(self):
        report=demo(self.fixture)
        self.assertEqual(report["variants"]["before"]["status"],"revision_required")
        self.assertEqual(report["variants"]["after"]["status"],"fixture_only")
        self.assertFalse(report["publish_allowed"])
        self.assertNotIn("preview_handoff",report["variants"]["after"])

    def test_writer_and_editor_are_distinct_and_use_same_brief_for_ab(self):
        old=p.writer_packet(self.brief,variant="baseline")
        new=p.writer_packet(self.brief,variant="candidate")
        self.assertEqual(old["brief_digest"],new["brief_digest"])
        self.assertNotEqual(old["prompt"],new["prompt"])
        self.assertIn("not literal English",new["prompt"])
        self.assertIn("Independently review",p.editor_packet(self.brief,self.after)["prompt"])

    def test_short_hook_policy_guides_candidate_without_leaking_to_baseline(self):
        old=p.writer_packet(self.brief,variant="baseline")
        new=p.writer_packet(self.brief)
        self.assertIn("two genuinely different",new["prompt"])
        self.assertIn("small consequence",new["prompt"])
        self.assertIn("impossible props",new["prompt"])
        self.assertNotIn("impossible props",old["prompt"])
        pack=p.editor_packet(self.brief,self.after)
        self.assertIn("first frame with sound off",pack["prompt"])
        self.assertIn("without replaying",pack["prompt"])

    def test_spoken_load_flags_both_languages_without_blocking_manual_words(self):
        draft=copy.deepcopy(self.after)
        draft["origin"]="manual"
        draft["scenes"][0].update(
            narration_en="The worker tries to move the tree while his neighbor explains why nobody has ever been allowed to cut it down.",
            narration_hi="वह पेड़ खींचता रहा लेकिन उसके पास खड़ा आदमी उसे समझाता रहा कि गली के लोग इस पेड़ को क्यों नहीं काटना चाहते।")
        pack=p.editor_packet(self.brief,draft)
        hint=pack["spoken_load_advisory"]
        self.assertTrue(hint["advisory_only"])
        self.assertEqual({x["language"] for x in hint["findings"] if x["scene_id"]=="s01"},{"en","hi"})
        result=p.finalize(self.brief,draft,self.review(draft))
        self.assertEqual(result["preview_handoff"]["scenes"][0]["tts"]["en"],draft["scenes"][0]["narration_en"])
        self.assertFalse(result["publish_allowed"])

    def test_spoken_load_counts_sentences_not_whole_beat(self):
        draft={"scenes":[{"id":"s01","narration_en":"Don't pull that rope. The road just zipped shut.",
                          "narration_hi":"रस्सी मत खींच। सड़क बंद हो गई।"}]}
        self.assertEqual(p.spoken_load_advisory(draft,"shorts")["findings"],[])

    def test_absurd_fiction_allowed_but_not_in_factual_lane(self):
        draft=copy.deepcopy(self.after)
        draft["scenes"][0]["consequence"]="The street zips shut like a jacket"
        draft["scenes"][0]["narration_en"]="He pulls. The road zips shut."
        draft["scenes"][0]["narration_hi"]="उसने खींचा। सड़क ज़िप की तरह बंद हो गई।"
        self.assertIs(p.checked_draft(draft,self.brief),draft)
        factual={**self.brief,"genre":"factual","sources":[{"id":"museum","url":"https://museum.example/street","excerpt":"An account of a street."}]}
        self.assertNotIn("impossible props",p.writer_packet(factual)["prompt"])
        with self.assertRaisesRegex(ValueError,"fictional scene is not allowed"):
            p.checked_draft(draft,factual)
        mixed={**factual,"genre":"mixed"}
        self.assertIn("never as evidence",p.writer_packet(mixed)["prompt"])

    def shot_envelope(self, first_duration=2500):
        moments={r["id"]:2500 for r in self.after["scenes"]}
        moments["s01"]=first_duration
        env={"brief":self.brief,"draft":self.after,"review":self.review(self.after),
             "shot_timing":{"basis":"planned","language":"en","scene_ms":moments}}
        key=cine.packet(env)["plan_digest"]
        shots=[]
        for i,row in enumerate(self.after["scenes"]):
            id_=row["id"]
            shot={"start_ms":0,"end_ms":moments[id_],"size":"medium","angle":"level",
                  "camera":"locked","side":"left_to_right","entry":"open" if i==0 else "match_action",
                  "hold":"none","hold_reason":"","focus":"Rope held in the caretaker's hand",
                  "layout":"Rope mid-frame; leave space for lower captions",
                  "light":"Warm sidelight separates hands from the wall",
                  "action":row["action"],"why_now":"Show the result of the last gesture",
                  "changes":[{"at_ms":650,"see":"The rope pulls taut across the lower wall"}] if i==0 else []}
            shots.append({"id":id_,"shots":[shot]})
        env["director_plan"]={"plan_digest":key,"scenes":shots}
        return env

    def test_director_and_shot_manifest_cli(self):
        env=self.shot_envelope()
        self.assertIn("name the visible focal subject",cine.packet(env)["prompt"].lower())
        root=EXAMPLE.parents[2]
        with TemporaryDirectory() as tmp:
            file=Path(tmp)/"plan.json"
            file.write_text(json.dumps(env),encoding="utf-8")
            result=subprocess.run([sys.executable,str(root/"script_cinematography.py"),"shots",str(file)],
                                  check=True,capture_output=True,text=True,cwd=root)
        manifest=json.loads(result.stdout)
        self.assertEqual(manifest["frame_format"],"9:16")
        self.assertEqual(manifest["shots"][1]["start_ms"],2500)
        self.assertEqual(manifest["shots"][0]["changes"][0]["at_ms"],650)
        self.assertEqual(manifest["runtime_ms"],20000)
        self.assertFalse(manifest["publish_allowed"])
        self.assertIn(self.after["scenes"][0]["actor"],manifest["shots"][0]["image_direction"])

    def test_director_rejects_unmotivated_hold_but_allows_timed_action(self):
        env=self.shot_envelope(6200)
        with self.assertRaisesRegex(ValueError,"without progression"):
            cine.validate(env)
        s=env["director_plan"]["scenes"][0]["shots"][0]
        s["changes"].append({"at_ms":3500,"see":"The birdhouse swings into view above him"})
        self.assertEqual(cine.validate(env)["runtime_ms"],23700)

    def test_bounded_purposeful_hold_and_continuity(self):
        env=self.shot_envelope(6500)
        first=env["director_plan"]["scenes"][0]["shots"][0]
        first.update(hold="reaction",hold_reason="Leave a beat for the caretaker to spot the wobbling birdhouse.")
        self.assertTrue(cine.validate(env)["review_notes"])
        second=env["director_plan"]["scenes"][1]["shots"][0]
        third=env["director_plan"]["scenes"][2]["shots"][0]
        third["side"]="right_to_left"
        with self.assertRaisesRegex(ValueError,"direction reversed"):
            cine.validate(env)
        second.update(side="reset",size="wide")
        for s in env["director_plan"]["scenes"][3:]:
            s["shots"][0]["side"]="right_to_left"
        self.assertEqual(cine.validate(env)["shots"][2]["side"],"right_to_left")

    def test_shot_plan_cannot_change_review_input_or_forget_timeline(self):
        env=self.shot_envelope()
        env["shot_timing"]["scene_ms"]["s01"]+=10
        with self.assertRaisesRegex(ValueError,"different approved script or timing"):
            cine.validate(env)
        env=self.shot_envelope()
        env["director_plan"]["scenes"][1]["shots"][0]["start_ms"]=50
        with self.assertRaisesRegex(ValueError,"contiguous"):
            cine.validate(env)
        env=self.shot_envelope()
        env["review"]["source"]="fixture"
        with self.assertRaisesRegex(ValueError,"independent human"):
            cine.packet(env)

    def test_measured_timing_is_bound_to_exact_audition_words(self):
        env=self.shot_envelope()
        report=bridge.approved_handoff(env)
        env["shot_timing"]["basis"]="measured"
        env["audition_report"]={"handoff_digest":report["preview_handoff_digest"],"lines":{"en":[
            {"id":row["id"],"start_ms":i*2500,"end_ms":(i+1)*2500,"text_digest":p.digest(row["tts"]["en"])}
            for i,row in enumerate(report["preview_handoff"]["scenes"])]}}
        env["director_plan"]["plan_digest"]=cine.packet(env)["plan_digest"]
        self.assertEqual(cine.validate(env)["timing_basis"],"measured")
        env["audition_report"]["lines"]["en"][0]["text_digest"]="different"
        with self.assertRaisesRegex(ValueError,"approved text"):
            cine.validate(env)

    def test_facts_must_link_to_supplied_sources(self):
        brief={**self.brief,"genre":"mixed","sources":[{"id":"museum","url":"https://museum.example/trial","excerpt":"The gallery describes hand tools."}]}
        draft=copy.deepcopy(self.after)
        beat=draft["scenes"][2]
        beat["kind"]="claim"
        for IDs in ([],["discovered-video"],["museum","museum"]):
            beat["claim_source_ids"]=IDs
            with self.assertRaises(ValueError):p.checked_draft(draft,brief)
        beat["claim_source_ids"]=["museum"]
        self.assertIs(p.checked_draft(draft,brief),draft)

    def test_strict_scene_identity_action_title_and_payoff(self):
        for mutator in (
            lambda d:d.update(promise_id="something-else"),
            lambda d:d["scenes"][0].update(action="Walks down a street"),
            lambda d:d["scenes"][1].update(id="s01"),
            lambda d:d["scenes"][0].update(narration_en="Welcome back to a video about a tree."),
            lambda d:d["scenes"][0].update(narration_hi="Just a transliterated English opening"),
            lambda d:d["scenes"][1].update(narration_hi="[हँसते हुए] मैं फिर रस्सी खींचता हूँ।"),
            lambda d:d["payoff"].update(scene_id="s02"),
        ):
            case=copy.deepcopy(self.after);mutator(case)
            with self.assertRaises(ValueError):p.checked_draft(case,self.brief)

    def test_manual_fallback_and_exact_handoff(self):
        draft=copy.deepcopy(self.after)
        draft["origin"]="manual"
        result=p.finalize(self.brief,draft,self.review(draft))
        self.assertEqual(result["status"],"preview_script_approved")
        self.assertFalse(result["publish_allowed"])
        for before,after in zip(draft["scenes"],result["preview_handoff"]["scenes"]):
            self.assertEqual(before["id"],after["id"])
            self.assertEqual(after["tts"],after["caption_source"])
            self.assertEqual(before["narration_hi"],after["tts"]["hi"])
        model=p.finalize(self.brief,draft,self.review(draft,"model"))
        self.assertEqual(model["status"],"awaiting_human_editor")
        self.assertNotIn("preview_handoff",model)

    def test_reviewer_cannot_approve_missing_ids_failures_or_mutated_copy(self):
        review=self.review(self.after)
        case=copy.deepcopy(self.after)
        case["scenes"][0]["narration_en"]+=" Look out!"
        with self.assertRaisesRegex(ValueError,"different script"):p.finalize(self.brief,case,review)
        broken={**review,"scene_ids":["s01"]}
        with self.assertRaisesRegex(ValueError,"does not cover"):p.finalize(self.brief,self.after,broken)
        broken={**review,"checks":{**review["checks"],"bilingual_meaning":False}}
        with self.assertRaisesRegex(ValueError,"cannot approve"):p.finalize(self.brief,self.after,broken)

    def test_long_path_preserves_five_ordered_acts(self):
        counts=(4,4,4,3,3)
        scene_rows=[]
        en=("one","two","three","four","five","six","seven","eight","nine","ten",
            "eleven","twelve","thirteen","fourteen","fifteen","sixteen","seventeen","eighteen")
        hi=("एक","दो","तीन","चार","पाँच","छह","सात","आठ","नौ","दस","ग्यारह",
            "बारह","तेरह","चौदह","पंद्रह","सोलह","सत्रह","अठारह")
        for act,count in enumerate(counts,1):
            for i in range(count):
                j=len(scene_rows)
                scene_rows.append({**self.after["scenes"][0],"id":f"s{j+1:02d}",
                    "act":act,"narration_en":f"The caretaker checks rope number {en[j]} before he pulls.",
                    "narration_hi":f"खींचने से पहले वह {hi[j]} नंबर की रस्सी देखता है।"})
        self.brief["format"]="long"
        candidate={**self.after,"scenes":scene_rows,"payoff":{"promise_id":self.brief["promise_id"],"scene_id":"s18"}}
        self.assertEqual(p.finalize(self.brief,candidate,self.review(candidate))["status"],"preview_script_approved")
        candidate["scenes"][-1]["act"]=1
        with self.assertRaisesRegex(ValueError,"ordered acts"):p.checked_draft(candidate,self.brief)

    def test_same_model_ab_is_bounded_and_never_claims_actual_model_comparison(self):
        before=self.fixture["variants"]["before"]["draft"]
        call=Mock(side_effect=[{"route":"mock","model":"fixture","value":x}
            for x in (before,self.review(before,"fixture"),self.after,self.review(self.after,"fixture"))])
        result=p.run_same_model_ab(self.brief,call,origin="mock",route="mock",model="fixture")
        self.assertEqual(result["calls"],4)
        self.assertEqual(call.call_count,4)
        self.assertTrue(result["not_a_model_comparison"])
        self.assertFalse(result["publish_allowed"])
        wrong=Mock(return_value={"route":"different", "model":"fixture","value":before})
        with self.assertRaisesRegex(ValueError,"changed"):p.run_same_model_ab(
            self.brief,wrong,origin="mock",route="mock",model="fixture")
        with self.assertRaisesRegex(ValueError,"unverified"):
            p.run_same_model_ab(self.brief,wrong,origin="unverified",route="mock",model="fixture")

    def test_native_shorts_export_preserves_the_exact_strings(self):
        envelope={"brief":self.brief,"draft":self.after,"review":self.review(self.after)}
        result=bridge.export(envelope)
        self.assertFalse(result["publish_allowed"])
        for lang in p.LANGS:
            for source, emitted in zip(self.after["scenes"],result["native_shorts_scripts"][lang]["beats"]):
                self.assertEqual(emitted["narration"],source[f"narration_{lang}"])
                self.assertEqual(emitted["action"],source["action"])
        with self.assertRaisesRegex(ValueError,"independent human"):
            bridge.export({**envelope,"review":self.review(self.after,"model")})
        changed=copy.deepcopy(self.after);changed["scenes"][0]["narration_hi"]+=" संभलकर!"
        with self.assertRaisesRegex(ValueError,"different script"):
            bridge.export({**envelope,"draft":changed})

    @unittest.skipUnless(shutil.which("espeak-ng"),"requires local espeak-ng")
    def test_actual_offline_bilingual_wav_and_captions_use_reviewed_lines(self):
        envelope={"brief":self.brief,"draft":self.after,"review":self.review(self.after)}
        with TemporaryDirectory() as td:
            output=Path(td)/"audition"
            result=bridge.render_audio(envelope,output)
            self.assertFalse(result["publish_allowed"])
            self.assertEqual(result["draft_digest"],p.digest(self.after))
            for lang in p.LANGS:
                cues=(output/f"captions_{lang}.srt").read_text(encoding="utf-8")
                with wave.open(str(output/f"narration_{lang}.wav"),"rb") as voiced:
                    self.assertGreater(voiced.getnframes(),0)
                    measured=round(1000*voiced.getnframes()/voiced.getframerate())
                ends=[line["end_ms"] for line in result["lines"][lang]]
                self.assertEqual(ends[-1],measured)
                self.assertEqual(len(set(ends)),8)
                for beat in self.after["scenes"]:
                    self.assertIn(beat[f"narration_{lang}"],cues)

    def test_feedback_prepare_adds_only_scoped_enum_directions(self):
        rows={"schema_version":1,"feedback":[{
            "id":"test-fixture-approved-owner","language":"en","reference":"roman-tree-style",
            "verdict":"rejected","signals":[{"feature":"actor_action_hook","judgment":"prefer"}],
            "reason":"Sensitive reviewer prose should never be sent to the writer.","source":"owner"
        }]}
        prepared=p.prepare_from_feedback(self.brief,reference="roman-tree-style",ledger=rows)
        prefs=prepared["brief"]["editorial_preferences"]
        self.assertEqual(prefs["hi"],[])
        self.assertEqual(prefs["en"][0]["feature"],"actor_action_hook")
        self.assertNotIn("Sensitive reviewer prose",p.writer_packet(prepared["brief"])["prompt"])
        with self.assertRaises(ValueError):
            p.finalize(prepared["brief"],self.after,self.review(self.after))


class GroundedDramatizationTests(unittest.TestCase):
    def setUp(self):
        self.fixture=json.loads(EXAMPLE.with_name("cato-sacred-grove.json").read_text(encoding="utf-8"))
        self.brief=self.fixture["brief"]
        self.after=self.fixture["variants"]["after"]["draft"]

    review = ScriptPreviewTests.review

    def test_cato_source_and_fiction_are_separate(self):
        self.assertEqual(len(self.after["scenes"]),8)
        self.assertEqual([x["claim_source_ids"] for x in self.after["scenes"]], [[],[],[]]+[["cato-139"]]*5)
        self.assertEqual(self.after["scenes"][0]["narration_en"], "Wait. Where’s the pig?")
        self.assertEqual(self.after["scenes"][0]["narration_hi"], "रुको। सूअर कहाँ है?")
        for lang in p.LANGS:
            self.assertTrue(self.after["scenes"][3][f"narration_{lang}"].startswith(p.DRAMA_TRANSITION[lang]))
        result = demo(self.fixture)["variants"]["after"]
        self.assertEqual(result["status"],"fixture_only")
        self.assertNotIn("preview_handoff",result)
        fact_only={**self.brief,"genre":"factual"}
        with self.assertRaisesRegex(ValueError,"explicit brief opt-in"):
            p.checked_draft(self.after,fact_only)
        for kind in ("fiction","connective"):
            changed=copy.deepcopy(self.after)
            changed["scenes"][1]["kind"]=kind
            with self.assertRaisesRegex(ValueError,"separates staging"):
                p.checked_draft(changed,self.brief)

    def test_rejects_historical_actor_misplaced_sources_missing_label_and_unsourced_payoff(self):
        changes=[
            (1, {"actor":"Cato"}, "generic fictional actor"),
            (1, {"claim_source_ids":["cato-139"]},"must not imply attribution"),
            (3, {"narration_hi":"काटो ने यह हिदायत अपनी किताब में दी थी।"},"spoken staging distinction"),
            (4, {"claim_source_ids":[]},"claims require linked evidence"),
            (7, {"kind":"dramatized","actor":"Fictional helper","claim_source_ids":[]}, "before factual exposition"),
        ]
        for index, update, message in changes:
            with self.subTest(update=update):
                changed=copy.deepcopy(self.after)
                changed["scenes"][index].update(update)
                with self.assertRaisesRegex(ValueError,message):
                    p.checked_draft(changed,self.brief)

    def test_requires_specific_human_review_exact_hash_and_no_unlabeled_export(self):
        review=self.review(self.after)
        envelope={"brief":self.brief,"draft":self.after,"review":review}
        for check in p.DRAMA_CHECKS:
            with self.subTest(check=check):
                failed={**review,"checks":{**review["checks"],check:False}}
                with self.assertRaisesRegex(ValueError,"cannot approve"):
                    p.finalize(self.brief,self.after,failed)
        missing={**review,"checks":dict.fromkeys(p.CHECKS,True)}
        with self.assertRaisesRegex(ValueError,"explicit boolean"):
            p.finalize(self.brief,self.after,missing)
        with self.assertRaisesRegex(ValueError,"independent human"):
            bridge.export({**envelope,"review":self.review(self.after,"model")})
        result=bridge.export(envelope)
        self.assertNotIn("native_shorts_scripts",result)
        self.assertFalse(result["publish_allowed"])
        for row in result["reviewed_scene_manifest"][:3]:
            self.assertEqual(row["required_on_screen_label"],p.DRAMA_LABELS)
            self.assertEqual(row["tts"],row["caption_source"])

    @unittest.skipUnless(shutil.which("espeak-ng"),"requires local espeak-ng")
    def test_audition_emits_timed_bilingual_overlay_separate_from_spoken_srt(self):
        envelope={"brief":self.brief,"draft":self.after,"review":self.review(self.after)}
        with TemporaryDirectory() as td:
            dst=Path(td)/"audition"
            result=bridge.render_audio(envelope,dst)
            for lang in p.LANGS:
                timings=result["required_on_screen_overlays"][lang]
                self.assertEqual([row["id"] for row in timings],["s01","s02","s03"])
                self.assertEqual(timings[0]["start_ms"], 0)
                self.assertEqual(timings[-1]["end_ms"],result["lines"][lang][2]["end_ms"])
                self.assertEqual((dst/f"required_on_screen_labels_{lang}.srt").read_text().count(
                    p.DRAMA_LABELS[lang]),3)
                self.assertNotIn(p.DRAMA_LABELS[lang],(dst/f"captions_{lang}.srt").read_text())


class RecurrenceAdvisoryTests(unittest.TestCase):
    def setUp(self):
        fixture=json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.brief=fixture["brief"]
        self.after=fixture["variants"]["after"]["draft"]

    review = ScriptPreviewTests.review

    def test_mark_preserving_normalization(self):
        self.assertEqual(p.spoken_tokens("क़िला। क्\u200dषेत्र!"), p.spoken_tokens("क़िला, क्षेत्र"))
        self.assertNotEqual(p.spoken_tokens("किला"), p.spoken_tokens("क़िला"))
        self.assertNotEqual(p.spoken_tokens("कल"), p.spoken_tokens("काल"))
        self.assertEqual(p.spoken_tokens("CAFÉ"), p.spoken_tokens("cafe\u0301"))

    def test_empirical_hindi_recurrence_finds_both_scenes_and_clauses(self):
        lines = ("जब तक वह खामिना नहीं बनता, तब तक वह खामिना नहीं बनता।",
                 "जब तक वह खामिना बनता है, तब तक वह खामिना बनता है।")
        for i, line in enumerate(lines, 1):
            self.after["scenes"][i]["narration_hi"] = line
        before=p.digest(self.after)
        packet=p.editor_packet(self.brief,self.after)
        advisory=packet["recurrence_advisory"]
        found = {(f["kind"],tuple(f["scene_ids"])) for f in advisory["findings"]
                 if f["language"]=="hi"}
        self.assertTrue(advisory["advisory_only"])
        self.assertIn(("adjacent_overlap",("s02","s03")),found)
        self.assertIn(("repeated_clause",("s02",)),found)
        self.assertIn(("repeated_clause",("s03",)),found)
        self.assertIn('"recurrence_advisory"',packet["prompt"])
        self.assertIn("ritual prescription is not evidence of a law",packet["prompt"])
        self.assertEqual(before,p.digest(self.after))

    def test_deliberate_callback_is_not_rejected_and_line_text_is_not_changed(self):
        texts=("The little bird is back on the crooked branch.",
               "The little bird is safe on the crooked branch.")
        for i,line in enumerate(texts,5):
            self.after["scenes"][i]["narration_en"]=line
        result=p.finalize(self.brief,self.after,self.review(self.after))
        self.assertEqual(result["status"],"preview_script_approved")
        self.assertTrue(any(f["scene_ids"]==["s06","s07"]
                            for f in result["recurrence_advisory"]["findings"]))
        self.assertEqual(texts[1],result["preview_handoff"]["scenes"][6]["tts"]["en"])
        self.assertFalse(result["publish_allowed"])

    def test_punctuation_free_echo_but_not_short_rhythm_or_distinct_ideas(self):
        self.assertTrue(p._repeated_clauses("Now the cart rolls now the cart rolls",
                                           p.spoken_tokens("Now the cart rolls now the cart rolls")))
        for line in ("Slowly. Slowly. Good.", "बहुत बहुत अच्छा लगा।",
                     "गाड़ी धीरे आगे बढ़ी। एक चिड़िया बाहर झाँकी।"):
            self.assertFalse(p._repeated_clauses(line,p.spoken_tokens(line)))
        self.assertFalse(any(f["kind"]=="adjacent_overlap"
                             for f in p.recurrence_advisory(self.after)["findings"]))
