import unittest
from PIL import Image,ImageDraw
import shorts_doodle_hooks as h
import shorts_doodle_mesh as m
import shorts_doodle_v2 as v
class HookMeshTests(unittest.TestCase):
    def test_hook_tournament(self):
        source={"text":"Water droplets refract and reflect sunlight within a raindrop."}
        row={"en":"A single raindrop can split sunlight into many different colors","hi":"एक बूंद सूरज की रोशनी को कई रंगों में बाँटती है","visual":"Large droplet in sunlight with a visible spectrum","action":"Light bends through the moving droplet","evidence":source["text"]}
        hooks=[dict(row,kind=k,en=s) for k,s in zip(h.TYPES,["A single raindrop can split sunlight into many different colors","White sunlight hides the colors you see inside a rainbow","Tiny droplets can transform ordinary sunlight into a colorful arc","Imagine shining sunlight through one drop to reveal hidden colors"])]
        reviews=[{"kind":k,"accuracy":True,"payoff":True,"translation":True,"specificity":5 if i==0 else 3,"curiosity":5 if i==0 else 3,"visual":5 if i==0 else 3,"clarity":5 if i==0 else 3} for i,k in enumerate(h.TYPES)]
        responses=iter([{"hooks":hooks},{"reviews":reviews}])
        raw=h.select_hook(lambda _:next(responses),{"beats":[dict(row) for _ in range(8)]},source)
        self.assertEqual(raw["hook_review"]["selected"],h.TYPES[0])
        with self.assertRaises(ValueError):h.validate_hook(dict(hooks[0],en="Did you know that the sunlight can split into colors"),source)
    def test_real_mesh_and_cold_open(self):
        obj={"kind":"ellipsoid","center":[0,0,0],"scale":[.35,.19,.22],"color":"orange","spin":[1,.4],"move":[.1,0,0]}
        m.validate([obj])
        for kind in m.KINDS:
            vertices,faces=m.mesh(kind)
            self.assertTrue(vertices and faces)
        scene=v.sample();scene["objects3d"]=[obj];scene["cold_open"]=True;v.validate(scene)
        a=v.frame(scene,0,4,"en");b=v.frame(scene,1,4,"en")
        self.assertNotEqual(a.tobytes(),b.tobytes())
        from PIL import ImageChops
        self.assertIsNotNone(ImageChops.difference(a.crop((100,300,620,800)),Image.new("RGB",(520,500),"#faf5e8")).getbbox())
        with self.assertRaises(ValueError):m.validate([dict(obj,scale=[0,1,1])])
if __name__=="__main__":unittest.main()
