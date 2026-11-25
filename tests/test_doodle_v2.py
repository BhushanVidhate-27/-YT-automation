import unittest
from PIL import Image, ImageDraw
import shorts_doodle_rig as rig
import shorts_doodle_v2 as v2
class RigTests(unittest.TestCase):
    def test_all_poses_and_expressions(self):
        for pose in rig.POSES:
            for expression in ("neutral","happy","curious","surprised"):
                c={"side":"left","pose":pose,"end_pose":"point_right","expression":expression}
                a=Image.new("RGB",(720,1280),"white");b=a.copy()
                rig.draw(ImageDraw.Draw(a),c,0,4)
                rig.draw(ImageDraw.Draw(b),c,1.7,4)
                self.assertNotEqual(a.tobytes(),b.tobytes())
    def test_invalid_rig_rejected(self):
        scene=v2.sample()
        scene["character"]["pose"]="invalid"
        with self.assertRaises(ValueError):v2.validate(scene)
    def test_character_integrated(self):
        scene=v2.sample()
        a=v2.frame(scene,1,4,"en")
        scene.pop("character")
        b=v2.frame(scene,1,4,"en")
        self.assertNotEqual(a.tobytes(),b.tobytes())
class ClaudeTests(unittest.TestCase):
    def test_decode_wrapped_object(self):
        self.assertEqual(v2.decode_object('Here is JSON:\n```json\n{"ok":true}\n```'),{"ok":True})
        with self.assertRaises(ValueError):v2.decode_object('{"ok":')
    def test_compact_scene(self):
        raw={"groups":[{"move":[10,0],"shapes":[["l",0,[20,20+i*5,40,20+i*5]] for i in range(4)]},{"move":[-10,0],"shapes":[["e",1,[45,20+i*10,55,28+i*10]] for i in range(3)]},{"move":[0,0],"shapes":[["p",0,[60,20+i*10,70,20+i*10,65,28+i*10]] for i in range(3)]}]}
        scene=v2.expand(raw,{"narration":"Objects move along the path"},{"narration":"वस्तुएँ रास्ते पर चलती हैं"})
        self.assertEqual(len(scene["paths"]),10)
        raw["groups"][1]["move"]=[10,0]
        with self.assertRaises(ValueError):v2.expand(raw,{"narration":"Objects move along the path"},{"narration":"वस्तुएँ रास्ते पर चलती हैं"})
if __name__=="__main__":unittest.main()
