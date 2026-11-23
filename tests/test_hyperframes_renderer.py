import tempfile
import unittest
from pathlib import Path
from PIL import Image
import hyperframes_renderer as h


class HyperframesTests(unittest.TestCase):
    def test_composition_uses_real_hyperframes_timeline(self):
        source=[Path("one.jpg"),Path("two.jpg")]
        markup=h.composition_html(source,[2.5,3.5],[
            {"camera":"push_in","overlay_text":"Ancient <Rome>"},
            {"camera":"pan_right","overlay_text":"The aqueducts"},
        ])
        self.assertIn("data-duration='6.000'",markup)
        self.assertIn("data-start='2.500'",markup)
        self.assertIn("Ancient &lt;Rome&gt;",markup)
        self.assertIn("animation:pan_right",markup)
        self.assertIn("data-composition-id='documentary'",markup)
        self.assertIn("window.__timelines.documentary",markup)
        self.assertIn("id='scene-001'",markup)

    def test_rejects_misaligned_scene_lengths(self):
        with self.assertRaises(ValueError):
            h.composition_html(["image.jpg"],[],[])

    def test_does_not_allow_model_supplied_css_execution(self):
        markup=h.composition_html(["image.jpg"],[3.0],[
            {"camera":"url(javascript:alert(1))","overlay_text":"Safe"},
        ])
        self.assertNotIn("javascript:",markup)

    def test_writes_project_assets(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            original=root/"original.png"
            Image.new("RGB",(512,288),"#193347").save(original)
            project=h.build_project([original],[2.0],[{"camera":"hold"}],root/"render","Demo")
            self.assertTrue((project/"index.html").exists())
            self.assertTrue((project/"assets"/"scene_000.jpg").exists())


if __name__ == "__main__":
    unittest.main()
