import unittest
from PIL import Image
from scene_rig import KINDS, contact, world_contact, draw_prop, progress, emphasis_for, draw_emphasis


class SceneRigTests(unittest.TestCase):
    def test_each_physical_rig_changes_pixels_and_contact(self):
        for kind in KINDS[1:]:
            a=Image.new("RGBA",(640,360))
            b=a.copy()
            draw_prop(a,kind,0)
            draw_prop(b,kind,1)
            self.assertNotEqual(a.tobytes(),b.tobytes(),kind)
            self.assertNotEqual(contact(kind,0),contact(kind,1),kind)
            x,y=world_contact(kind,.5)
            self.assertGreaterEqual(b.getpixel((x,y))[3],0)
        self.assertEqual(progress(0,12),0)
        self.assertEqual(progress(11,12),1)
        self.assertEqual(progress(0,12,1),1)

    def test_emphasis_requires_actual_narration_and_first_cut(self):
        shot={"language":"en","beat":0,"caption_emphasis":"The door moved",
              "narration":"I heard it. The door moved."}
        text=emphasis_for(shot)
        self.assertEqual(text,"The door moved")
        self.assertEqual(emphasis_for({**shot,"language":"hi"}),"")
        self.assertEqual(emphasis_for({**shot,"beat":1}),"")
        self.assertEqual(emphasis_for({**shot,"caption_emphasis":"Buy now"}),"")
        a=Image.new("RGBA",(640,360))
        self.assertNotEqual(a.tobytes(),draw_emphasis(a.copy(),text,0).tobytes())
