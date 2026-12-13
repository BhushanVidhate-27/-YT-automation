"""Ancient everyday-life angles, based solely on verified ANI STICKLY themes."""
import hashlib
import os

MODE="ANCIENT_HUMAN_LIFE_TOPIC_MODE"
GENRE="ancient-human-life"
REFERENCE_CHANNEL_ID="UCMDCibBh8HcZIkSuSFGcubA"
REFERENCE_CHANNEL_URL="https://www.youtube.com/@ani_stickly"

# These YouTube IDs indicate idea provenance only. The independent links ground the facts.
# Assignments stay disjoint even if one variant exhausts its approved choices.
TOPICS=(
 ("clothing","What a bone needle tells us about clothes before heating",
  "f1S3vH8cJCc",
  "Hide preparation and sewing are ancient clothing technologies. Smithsonian bone and ivory needles show how fitted clothing could be sewn. Fabrics and hides rarely survive. Do not claim one first garment, universal material, or an exact date for the origin of clothes.",
  ("https://humanorigins.si.edu/evidence/behavior/making-clothing","https://humanorigins.si.edu/evidence/behavior/making-clothing/bone-and-ivory-needles")),
 ("sleep","Why did people at Border Cave put grass on ash?",
  "SZdmpB4nSqM",
  "At South Africa's Border Cave, grass bedding was placed on ash layers at least 200,000 years ago. Some ash was likely produced by burning old bedding. Pest deterrence is a proposed explanation, not proof of mosquito control; no universal Stone Age bedtime routine.",
  ("https://pubmed.ncbi.nlm.nih.gov/32792402/","https://www.wits.ac.za/news/latest-news/research-news/2020/2020-08/200-000-years-ago-humans-preferred-to-kip-cozy.html")),
 ("food","What burnt crumbs tell us about bread before farming",
  "ahXokfyHstY",
  "Charred remains at Shubayqa 1 in Jordan indicate wild plants were processed into flat bread-like foods about 14,400 years ago by hunter-gatherers. This is evidence of a particular place and time, not proof of the first baker or why farming began.",
  ("https://pubmed.ncbi.nlm.nih.gov/30012614/","https://humanities.ku.dk/news/2018/archaeologists-discover-bread-that-predates-agriculture-by-4000-years")),
 ("leisure","How an Ice Age flute hints at life beyond survival",
  "VmmhaV_0WQs",
  "Researchers found a five-hole bird-bone flute at Hohle Fels in southwestern Germany. It provides evidence of Ice Age instrument-making and music. The precise sounds, songs, audiences and uses are not known; do not invent a first song.",
  ("https://www.nature.com/articles/nature08169",)),
 ("food","What a shell fishhook reveals about meals by the sea",
  "1tI_412GzR4",
  "Jerimalai in Timor-Leste contains remains of fish, including open-water species, dating back about 42,000 years, and later evidence of shell fishhooks. Keep the dates of the fish remains and hooks separate, and do not assume exactly how the earliest fish were caught.",
  ("https://pubmed.ncbi.nlm.nih.gov/22116883/","https://pubmed.ncbi.nlm.nih.gov/27886810/")),
 ("body","What ancient jaws can and cannot tell us about eating",
  "veFWmi5LflY",
  "A published comparison found average differences in jaw shape between studied hunter-gatherer and agricultural groups. Chewing and food preparation are possible contributors. It does not show every ancient person had straight teeth, or that diet alone determines dental alignment.",
  ("https://pubmed.ncbi.nlm.nih.gov/22106280/",)),
 ("warmth","What the remains of a hearth tell us about evenings long ago",
  "Cw5TdMuKFHs",
  "At Gesher Benot-Ya'aqov, burned material clustered in ways researchers interpret as controlled hearths. Hearths could support cooking, warmth and gathering. Do not claim a universal evening schedule or invent a first fire.",
  ("https://humanorigins.si.edu/evidence/behavior/hearths-shelters","https://humanorigins.si.edu/human-characteristics/social-life")),
 ("leisure","Why did someone save tiny shells at Blombos Cave?",
  "VmmhaV_0WQs",
  "Perforated shells at Blombos Cave in South Africa include a cluster likely associated with a piece of beadwork. Use-wear and context support use as personal ornaments. The owner's identity, meaning and exact use are not known.",
  ("https://pubmed.ncbi.nlm.nih.gov/23498114/",)),
 ("food","What old pottery can tell us about cooking fish",
  "1tI_412GzR4",
  "A study of Incipient Jomon pottery from Japan found residues of aquatic foods, showing one use of early pottery among hunter-gatherers. Do not claim all pots were for fish, a particular recipe, or that this is the first pottery anywhere.",
  ("https://www.nature.com/articles/nature12109",)),
 ("clothing","What a twist of ancient bark fibre can tell us",
  "f1S3vH8cJCc",
  "Researchers identified a three-ply fragment made with inner bark fibres on a stone flake at Abri du Maras in France, in a Neanderthal context. It is evidence of making cord, not direct proof that this specific fragment came from clothing, a bag or a fishing net.",
  ("https://www.nature.com/articles/s41598-020-61839-w","https://www.nature.com/articles/s41598-024-69380-w")),
 ("sleep","Why did people notch and join two logs at Kalambo Falls?",
  "SZdmpB4nSqM",
  "At Kalambo Falls in Zambia, waterlogged deposits preserved two long timbers joined across an intentionally cut notch, dated to around 476,000 years ago. The finding shows structural woodworking; the exact purpose and makers are not established. Never call it a proven bed, house or bridge.",
  ("https://www.nature.com/articles/s41586-023-06557-9",)),
 ("food","Why did people raise the floor of ancient grain stores?",
  "ahXokfyHstY",
  "At Dhra near the Dead Sea in Jordan, excavators interpreted buildings dating to roughly 11,300–11,175 years ago as granaries in a predomestication context. The proposed raised floors could aid ventilation and limit rodents. Cultivation of wild cereals is possible; do not generalize to all places or claim farming was absent.",
  ("https://pmc.ncbi.nlm.nih.gov/articles/PMC2700141/",)),
 ("sea","The shipwreck full of marble columns",
  "1tI_412GzR4",
  "In 1907, Greek sponge divers discovered the wreck near Mahdia, Tunisia in about 40 metres of water. The French Ministry of Culture dates the sinking to roughly 80 to 70 BCE and describes the cargo as several dozen marble columns, sculptures and furnishings. The depth helped make early excavation difficult; no exact intended destination, owner, storm or dialogue is established here. Underwater scenes are reconstructions.",
  ("https://archeologie.culture.gouv.fr/archeo-sous-marine/en/heavy-gear-and-mahdia-shipwreck",)),
)

def enabled():
    return os.getenv(MODE,"false").lower()=="true"

def allows_legacy_pdf_resume(run_id=None):
    existing=os.getenv("SHORTS_RESUME_RUN_ID","")
    return bool(existing and existing.isascii() and existing.isdigit() and (run_id is None or run_id==existing))

def premises(variant):
    if variant not in ("v1","v2"):
        raise ValueError("Invalid Shorts variant")
    for i,(lane,title,reference,notes,urls) in enumerate(TOPICS,1):
        if (i%2==1)!=(variant=="v1"):
            continue
        yield {"id":f"ancient-human-life-{i:02d}","topic":title,"title":title,"genre":GENRE,
               "lane":lane,"reference_video_id":reference,"reference_channel_id":REFERENCE_CHANNEL_ID,
               "text":notes,"source_urls":list(urls)}

RULES="""Create a factual short about ancient humans' everyday lives. Follow only the
assigned angle, curated archaeological evidence and editorial constraints. The
ANI STICKLY reference is an idea signal only: no pasted title, narration,
thumbnail, assets, character design, plot sequence, or unverified claims.
Open with one recognizable everyday problem and an original, visual question.
Then show a historically plausible attempt, concrete archaeological evidence,
and a clear payoff about what people could do without today's convenience.
Distinguish sites, species, times, hypotheses and facts; never generalize one
site to everyone or present dramatization as a documented event. Skip wars,
rulers, famous monuments, generic history, and out-of-scope modern science.
Use one original, expressive 2D stick-figure cast, a consistent setting and
one clear physical action per scene. Humour can clarify, not replace evidence.
Exactly eight beats, natural English and conversational Hindi in Devanagari,
8–12 words per beat. No written text in the art. JSON keys: title_en, title_hi,
visual_bible, beats. Each beat: en, hi, visual, action. Visual 40–160 characters;
action 25–130; visual_bible 40–500. Return one complete JSON object only."""


def documentary_seed(run_id):
    """Stable, source-locked auto topic for a requested private long preview."""
    if not run_id or not str(run_id).isascii() or not str(run_id).isdigit():
        raise ValueError("A stable workflow run ID is required for automatic discovery")
    bank=sorted([*premises("v1"),*premises("v2")],key=lambda row:row["id"])
    chosen=bank[int(hashlib.sha256(str(run_id).encode()).hexdigest()[:8],16)%len(bank)]
    return {
        "source":{"video_id":chosen["reference_video_id"],"channel_id":REFERENCE_CHANNEL_ID,
                  "role":"idea_only"},
        "research":{"topic":chosen["topic"],"original_angle":chosen["title"],
                    "research_questions":["What did archaeologists find?","What does the find not prove?"],
                    "curated_facts_and_uncertainty":chosen["text"],"source_urls":chosen["source_urls"],
                    "genre":GENRE},
        "editorial_status":"UNREVIEWED",
    }
