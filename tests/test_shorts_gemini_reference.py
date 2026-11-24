import json
import unittest
from unittest.mock import Mock
from shorts_gemini_reference import analyze,parse_analysis,GeminiReferenceError,generate_json

GOOD={"accessible":True,"hook":"question","style":"3D","segments":[{"start":0,"end":3,"narration_summary":"question","visual_action":"cup rotates"},{"start":3,"end":8,"narration_summary":"explanation","visual_action":"water flows"}]}
class GeminiTests(unittest.TestCase):
    def test_video_input(self):
        client=Mock()
        client.interactions.create.return_value.output_text=json.dumps(GOOD)
        result=analyze("abcdefghijk",8,client=client)
        self.assertEqual(result["timing"],"approximate")
        self.assertEqual(client.interactions.create.call_args.kwargs["input"][1]["uri"],"https://www.youtube.com/watch?v=abcdefghijk")
    def test_inaccessible(self):
        with self.assertRaises(GeminiReferenceError):
            parse_analysis('{"accessible":false}',8)
    def test_invalid_time(self):
        data=json.loads(json.dumps(GOOD))
        data["segments"][0]["end"]=100
        with self.assertRaises(ValueError):
            parse_analysis(json.dumps(data),8)
    def test_invalid_id(self):
        with self.assertRaises(ValueError):
            analyze("not a video",8,client=Mock())

    def test_text_generation(self):
        client=Mock()
        client.interactions.create.return_value.output_text='{"title":"Original story"}'
        self.assertEqual(generate_json("Write a story",client=client),{"title":"Original story"})
        self.assertEqual(client.interactions.create.call_args.kwargs["input"][0]["type"],"text")
    def test_text_rejects_non_object(self):
        client=Mock()
        client.interactions.create.return_value.output_text='[]'
        with self.assertRaises(ValueError):
            generate_json("Write a story",client=client)
