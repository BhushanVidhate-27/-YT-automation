import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch

import audio_engine
import script_narration as spoken


class SpokenAndAudioTests(unittest.TestCase):
    def test_broadcast_prompt_has_grounded_abt_and_no_generic_open(self):
        prompt=spoken.draft_section_prompt("History of aqueducts",1,"")
        self.assertIn("ABT",prompt)
        self.assertIn("ORIGINAL",prompt)
        self.assertIn("immediate concrete grounded hook",prompt)

    def test_banned_slop_detected(self):
        report=spoken.audit("Welcome back. Today we delve into a tapestry of tales.",opening=True)
        self.assertIn("delve",report["banned_phrases"])
        self.assertTrue(report["generic_opening"])

    def test_polish_requires_exact_numeric_facts(self):
        original=("The city built 40 stone arches. " * 25).strip()
        def changed(_):return {"narration":original.replace("40","50")}
        with self.assertRaisesRegex(ValueError,"numerical"):
            spoken.polish_section(original,"Aqueducts",2,changed)

    def test_polish_rejects_generic_filler(self):
        original=("The water reached Rome through stone channels. "*28).strip()
        def changed(_):return {"narration":original+" A rich tapestry appears."}
        with self.assertRaisesRegex(ValueError,"forbidden"):
            spoken.polish_section(original,"Aqueducts",2,changed)

    def test_number_normalization_preserves_display_text(self):
        original="A 100km road carried 3.5% of the goods and cost $45.67."
        with tempfile.TemporaryDirectory() as temp:
            rows=spoken.narration_manifest([original],Path(temp)/"spoken.json")
            self.assertEqual(rows[0]["display_text"],original)
            normalized=rows[0]["spoken_text"]
            self.assertIn("one hundred kilometers",normalized)
            self.assertIn("three point five percent",normalized)
            self.assertIn("forty-five dollars",normalized)
            self.assertNotIn("100km",normalized)

    def test_ordinal_year_and_title_normalization(self):
        spoken_text=spoken.normalize_spoken(
            "Dr. Rao examined the 2nd canal in 2005 and again in 2026.")
        self.assertIn("Doctor Rao",spoken_text)
        self.assertIn("second canal",spoken_text)
        self.assertIn("two thousand five",spoken_text)
        self.assertIn("twenty twenty-six",spoken_text)

    def test_hindi_normalization_is_identity(self):
        phrase="वर्ष 1857 में परिवर्तन हुआ।"
        self.assertEqual(spoken.normalize_spoken(phrase,lang="hi"),phrase)

    def test_editorial_report_does_not_claim_fact_verification(self):
        with tempfile.TemporaryDirectory() as temp:
            file=Path(temp)/"audit.json"
            report=spoken.finalize_script(["People traveled along the canal. "
                    "It moved water during a dry season."],file)
            self.assertFalse(report["historical_claims_verified"])
            self.assertTrue(file.exists())

    def test_hash_cache_invalidates_changed_voice_and_text(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"sample.wav"
            path.write_bytes(b"0"*1500)
            key=audio_engine.fingerprint("Hello","Kokoro","af_heart",{"speed":1})
            audio_engine.mark_cached(path,key,"Kokoro","af_heart")
            self.assertTrue(audio_engine.cached_audio(path,key))
            self.assertFalse(audio_engine.cached_audio(path,
                 audio_engine.fingerprint("New text","Kokoro","af_heart",{"speed":1})))
            self.assertFalse(audio_engine.cached_audio(path,
                 audio_engine.fingerprint("Hello","Kokoro","other",{"speed":1})))

    def test_mastering_voice_only_uses_loudnorm_and_keeps_video(self):
        args=audio_engine.mastering_command(Path("movie.mp4"),None,Path("out.mp4"))
        self.assertIn("loudnorm=I=-14:TP=-1.5:LRA=11"," ".join(args))
        self.assertIn("copy",args)
        self.assertNotIn("-filter_complex",args)

    def test_music_must_be_explicitly_licensed(self):
        with patch.dict("os.environ",{"LICENSED_MUSIC_FILE":"/tmp/dummy.mp3",
                     "MUSIC_LICENSE_CONFIRMED":"false"}):
            with self.assertRaisesRegex(ValueError,"MUSIC_LICENSE_CONFIRMED"):
                audio_engine._music_file()

    def test_music_ducking_uses_split_voice_and_release(self):
        args=audio_engine.mastering_command(
            Path("movie.mp4"),Path("licensed.wav"),Path("final.mp4"))
        filt=args[args.index("-filter_complex")+1]
        self.assertIn("asplit=2",filt)
        self.assertIn("sidechaincompress",filt)
        self.assertIn("release=800",filt)
        self.assertIn("loudnorm",filt)


if __name__=="__main__":
    unittest.main()
