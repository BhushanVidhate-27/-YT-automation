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
if __name__=="__main__":unittest.main()
