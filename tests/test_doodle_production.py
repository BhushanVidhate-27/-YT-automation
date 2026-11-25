import unittest
from unittest.mock import patch
import shorts_doodle_discovery as d
class DiscoveryTests(unittest.TestCase):
    def test_allowlist_and_canonical(self):
        self.assertEqual(d.canonical("https://spaceplace.nasa.gov/comets/en/?x=1"),"https://spaceplace.nasa.gov/comets/en/")
        self.assertEqual(d.sid("https://spaceplace.nasa.gov/comets/en"),d.sid("https://spaceplace.nasa.gov/comets/en/"))
        for url in ("http://spaceplace.nasa.gov/comets/en/","https://spaceplace.nasa.gov.evil.test/a","https://evil.test/a","https://x@spaceplace.nasa.gov/a"):
            with self.assertRaises(ValueError):d.canonical(url)
    def test_source_parser(self):
        p=d.Page();p.feed("<title>Science</title><main><p>"+("A useful science fact. "*100)+"</p><script>ignore me</script></main>")
        self.assertIn("A useful science fact",p.content());self.assertNotIn("ignore me",p.content())
    def test_plan_source_lock(self):
        source={"text":"Light travels faster than sound. The two signals arrive at different times."}
        row={"en":"Light travels faster than sound across the same distance","hi":"प्रकाश समान दूरी पर ध्वनि से तेज चलता है","visual":"Two arrows moving along parallel paths","action":"Light arrow moves ahead of sound arrow","evidence":"Light travels faster than sound."}
        raw={"topic":"Why does light arrive first?","title_en":"Why does light arrive first?","title_hi":"प्रकाश पहले क्यों पहुँचता है?","visual_bible":"Consistent simple ink doodle style","beats":[dict(row) for _ in range(8)]}
        topic,scripts=d.validate_plan(raw,source)
        self.assertEqual(len(scripts["en"]["beats"]),8)
        raw["beats"][0]["evidence"]="A statement absent from the original source."
        with self.assertRaises(ValueError):d.validate_plan(raw,source)
if __name__=="__main__":unittest.main()
