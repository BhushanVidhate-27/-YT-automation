"""One owner-requested narration edit for the original Dec 11 English Short."""
from copy import deepcopy
import json

RUN_ID = "48699071580"
CATALOG_ID = "pdf-ancient-topic-08"
BEFORE = json.loads("{\"hi\":[\"कल्पना कीजिए इतिहास के सबसे पहले विशाल शहरी केंद्र में रहने की।\",\"दक्षिणी मेसोपोटामिया के प्राचीन शहरों ने मानव सभ्यता को हमेशा के लिए बदल दिया।\",\"अचानक हजारों लोग एक ही जगह पर बेहद करीब इकट्ठा हो गए।\",\"विशेषज्ञ शिल्प सामने आए जब लोगों ने पूरी तरह खेती करना बंद कर दिया।\",\"प्रशासनिक प्रणालियों ने रोजमर्रा के अनाज और सामान का हिसाब रखना शुरू किया।\",\"विशाल स्मारक इमारतें आसपास के सपाट मैदानों से ऊपर उठ गईं।\",\"इतने पास रहने से बिल्कुल नई सामाजिक चुनौतियां और भीड़भाड़ पैदा हुई।\",\"शहरी जीवन ने आधुनिक दुनिया की भारी-भरकम नींव रख दी थी।\"],\"en\":[\"Imagine living inside history's very first massive urban center.\",\"Southern Mesopotamia's ancient cities changed human civilization forever.\",\"Suddenly thousands of people gathered closely together in one place.\",\"Specialist crafts emerged as people stopped farming full time.\",\"Administrative systems began keeping track of daily grain and goods.\",\"Enormous monumental buildings rose high above the surrounding flat plains.\",\"Living so close brought entirely new social challenges and crowding.\",\"Urban life laid the heavy foundations for the modern world.\"]}")
AFTER = json.loads("{\"hi\":[\"सोचिए, दुनिया के पहले बड़े शहरों में से एक।\",\"दक्षिणी मेसोपोटामिया में शहरों ने ज़िंदगी बदल दी।\",\"हज़ारों लोग एक ही जगह बसने लगे।\",\"कुछ खेती करते रहे, तो कुछ कारीगर बने।\",\"अनाज और सामान का हिसाब रखा जाने लगा।\",\"मैदानों के ऊपर ऊँची इमारतें उभरीं।\",\"इतने लोग पास रहे, तो भीड़ भी बढ़ी।\",\"यहीं से शहरों में रहने का नया दौर शुरू हुआ।\"],\"en\":[\"Imagine living in one of history's first big cities.\",\"Southern Mesopotamia's ancient cities changed human civilization forever.\",\"Thousands of people lived close together in one place.\",\"Some people specialized in crafts while others kept farming.\",\"Administrative systems began keeping track of daily grain and goods.\",\"Enormous monumental buildings rose high above the surrounding flat plains.\",\"Living so close brought entirely new social challenges and crowding.\",\"Urban life laid the heavy foundations for the modern world.\"]}")


def revise(plan, run_id, enabled):
    if not enabled:
        return plan
    if (run_id != RUN_ID or str(plan.get("run_id")) != RUN_ID
            or plan["brief"].get("catalog_id") != CATALOG_ID):
        raise ValueError("Narration revision not authorized for this episode")
    draft = deepcopy(plan)
    for lang in ("hi", "en"):
        beats = draft["scripts"][lang]["beats"]
        if [beat["narration"] for beat in beats] != BEFORE[lang]:
            raise ValueError("Original narration mismatch: " + lang)
        for beat, text in zip(beats, AFTER[lang], strict=True):
            if not text.strip() or len(text.split()) > 14:
                raise ValueError("Revised beat exceeds the source script limit")
            beat["narration"] = text
    return draft


def self_test():
    p = {"run_id": RUN_ID, "brief": {"catalog_id": CATALOG_ID},
         "scripts": {lang: {"beats": [{"narration": n, "image_prompt": "fixed", "action": "fixed"}
                                      for n in BEFORE[lang]]} for lang in BEFORE}}
    assert revise(p, "unrelated", False) == p
    result = revise(p, RUN_ID, True)
    assert result["brief"] == p["brief"]
    for lang in BEFORE:
        assert [b["narration"] for b in p["scripts"][lang]["beats"]] == BEFORE[lang]
        assert [b["narration"] for b in result["scripts"][lang]["beats"]] == AFTER[lang]
        assert all(b["image_prompt"] == b["action"] == "fixed" for b in result["scripts"][lang]["beats"])
    for bad, rid in ((result, RUN_ID), (p, "unrelated")):
        try:
            revise(bad, rid, True)
        except ValueError:
            continue
        raise AssertionError("Wrong plan accepted")
    print("Uruk revision source lock and preservation tests passed")


if __name__ == "__main__":
    self_test()
