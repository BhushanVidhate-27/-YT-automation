import unittest
from visual_prompting import provider_prompt, repair_prompt

class VisualPromptTests(unittest.TestCase):
    def test_subject_first_style_once(self):
        style="Locked ink style."
        self.assertEqual(provider_prompt(style+" A potter shapes clay.",style),"A potter shapes clay. Locked ink style.")
    def test_repair_uses_actual_feedback(self):
        calls=[]
        def ask(text):
            calls.append(text)
            return {"prompt":"A potter shapes a clay bowl on a wheel, with both hands and the bowl clearly visible."}
        result=repair_prompt({"subject":"potter","single_action":"shapes clay","narration":"A potter makes a bowl"},["Bowl is missing"],ask)
        self.assertIn("Bowl is missing",calls[0])
        self.assertIn("potter",calls[0])
        self.assertIn("bowl",result)
    def test_invalid_repair_fails_before_image_generation(self):
        with self.assertRaises(ValueError):
            repair_prompt({},[],lambda _:{"prompt":"bad"})
