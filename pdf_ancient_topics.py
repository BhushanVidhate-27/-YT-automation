"""Only topics from page 6 of Ancient Stick Figure All Materials.pdf.

The titles are the owner's requested whitelist. Source notes are separately
grounded in museum/archaeology material; example scripts are style only.
"""
PDF_TOPICS=(
 ("The Incredible Story of How Humans Discovered Fire",
  "Early humans eventually controlled fire, gaining warmth, protection and cooking. Archaeological hearths record use, not the identity of the first discoverer. Do not invent a single discovery event or exact date.",
  ["https://humanorigins.si.edu/evidence/behavior/hearths-shelters","https://humanorigins.si.edu/research/age-humans-evolutionary-perspectives-anthropocene"]),
 ("Why Did Humans Start Wearing Clothes? The Real Story",
  "Clothing helped people withstand cold. Hide-working tools and later bone and ivory needles are evidence of clothing technology. The first garment and its precise date are unknown.",
  ["https://humanorigins.si.edu/evidence/behavior/making-clothing","https://humanorigins.si.edu/evidence/behavior/making-clothing/bone-and-ivory-needles"]),
 ("What Was the First Language Ever Spoken on Earth?",
  "Spoken language leaves no direct fossils. Symbol use and human evolution provide indirect evidence for communication, but the first spoken language, vocabulary and date are unknown.",
  ["https://humanorigins.si.edu/human-characteristics/language-symbols","https://humanorigins.si.edu/research/climate-and-human-evolution/climate-effects-human-evolution"]),
 ("How Did Humans Cross Oceans Before Boats Existed?",
  "Ancient journeys to Sahul required water crossings. Early watercraft may have been simple rafts; exact routes, technology and events remain debated. Clarify that before modern ships does not mean before all watercraft.",
  ["https://australian.museum/blog/amri-news/this-month-in-australian-archaeology/"]),
 ("Who Built the First House in Human History?",
  "Early humans used shelters for protection and social life. Archaeological shelter evidence exists, but the first house or builder cannot be identified with certainty.",
  ["https://humanorigins.si.edu/evidence/behavior/hearths-shelters","https://humanorigins.si.edu/human-characteristics/social-life"]),
 ("The First Wheel Ever Made Changed Everything",
  "Wheels were used for pottery and transport. The British Museum describes the emergence of potters' wheels in Mesopotamia. Do not claim a particular person invented the first wheel or that its exact place of origin is established.",
  ["https://www.britishmuseum.org/sites/default/files/2019-09/Visit_Mesopotamia_KS2b.pdf","https://www.si.edu/object/wheel-inventions-reinventions-richard-w-bulliet%3Asiris_sil_1061450"]),
 ("How Humans Discovered Farming and Changed the World Forever",
  "People transitioned from gathering food to producing it. Cultivation and domestication developed gradually in multiple regions. Agriculture changed settlement and food production; no single farmer invented it overnight.",
  ["https://humanorigins.si.edu/human-characteristics","https://www.britishmuseum.org/sites/default/files/2020-11/Visitor_Journey_large_print_guide_British_Museum.pdf"]),
 ("Inside the World's First City: What Life Was Really Like",
  "Uruk in southern Mesopotamia was among the earliest large urban centers. Cities brought specialist crafts, administrative systems and monumental buildings. Avoid claiming every person lived the same way or an uncontested first city.",
  ["https://www.metmuseum.org/essays/uruk-the-first-city","https://www.metmuseum.org/essays/art-of-the-first-cities-in-the-third-millennium-b-c"]),
 ("How Humans Invented Writing for the Very First Time",
  "Early Mesopotamian writing used marks on clay tablets, including administrative records. Pictographic systems developed into cuneiform. Writing emerged in other societies too; do not invent a first writer.",
  ["https://www.metmuseum.org/art/collection/search/321992","https://www.britishmuseum.org/sites/default/files/2019-11/Origins-of-writing-support-notes-for-teachers_final.pdf"]),
 ("The Surprising Origin of Money: How Currency Began",
  "Money and accounting preceded coins. Lydia and neighboring regions were early coinage centers. Coins could be counted instead of weighing metal for each transaction. Avoid a universal invented barter origin story.",
  ["https://resources.metmuseum.org/resources/metpublications/pdf/Greek_Art_From_Prehistoric_to_Classical.pdf","https://www.britishmuseum.org/sites/default/files/2021-05/Money_Gallery_LPG_2020_Room_68.pdf"]),
)

def premises(variant):
    # Disjoint assignment: V1 odd-numbered PDF topics, V2 even-numbered.
    if variant not in ("v1","v2"):raise ValueError("Invalid Shorts variant")
    # One owner-authorized replacement for the Dec 11 Hindi episode only.
    import os
    if (os.getenv("DEC11_HINDI_SUNDIAL") == "1" and
            os.getenv("MIGRATION_LANGUAGE") == "hi"):
        if variant == "v1":
            title = "How Jaipur's Giant Sundial Tells the Time"
            yield {"id": "history-jaipur-samrat-yantra", "topic": title, "title": title,
                   "text": "The Brihat Samrat Yantra at Jaipur's Jantar Mantar is a large stone sundial. Its inclined edge casts a shadow onto graduated curved scales. As the sun appears to move, the shadow sweeps the scale and indicates local solar time, which is not automatically the time on a modern Indian clock. Demonstrate sunlight, the diagonal stone edge, the moving shadow and the curved scale. No magic, no invented dialogue presented as fact, no dimensions or precision claims. Use short Hindi sentences designed to fit the existing five-second audio shots.",
                   "source_urls": ["https://whc.unesco.org/en/list/1338/",
                                   "https://whc.unesco.org/uploads/nominations/1338.pdf",
                                   "https://www.tourism.rajasthan.gov.in/jantar-mantar.html"],
                   "oneoff_topic_ref": "dec11-jaipur-samrat-yantra",
                   "genre": "pdf-ancient-history"}
        return
    for i,(title,notes,urls) in enumerate(PDF_TOPICS,1):
        if (i%2==1)!=(variant=="v1"):continue
        yield {"id":f"pdf-ancient-topic-{i:02d}","topic":title,"title":title,
               "text":notes,"source_urls":urls,"pdf_topic_number":i,
               "genre":"pdf-ancient-history"}

RULES="""Strictly follow the one assigned title from the owner's PDF. This is an
entertaining factual ancient-human-history stick-figure explainer, not a fictional
fantasy story. Start with an immediate curiosity hook; contrast modern convenience
with ancient life; illustrate real problems and evidence; finish with a revealing
payoff. Light visual humor and hypothetical dramatization are welcome but never
present invented characters/events as historical evidence. Use only the provided
verified source notes, and communicate uncertainty. No invented dates, names,
statistics, dialogue as fact, or copied PDF narration. Keep the story focused on
the exact topic; no modern fantasy, unrelated physics, or unrelated history.
Exactly 8 beats, natural spoken English and Hindi (Devanagari), 8-12 words per beat.
JSON keys: title_en,title_hi,visual_bible,beats. Each beat: en,hi,visual,action.
Visual 40-160 characters; action 25-130 characters; visual_bible 40-500 characters.
Use historically appropriate stick-figure scenes, same original protagonist,
earthy palette, expressive face, clear action. No written text inside images.
Before drafting, silently compare three distinct visual hooks for the assigned
topic, then choose the clearest truthful opening that reads without audio.
Plan the final answer first and make every intermediate beat advance toward it.
Show concrete causes, discoveries and consequences rather than a list of facts.
Do not repeat the hook, delay the answer artificially, or pad the ending.
Write native English and conversational Hindi independently, not literal
translations; match both to the same visible event in each beat.
Use one readable focal subject per portrait scene; preserve character identity,
prop continuity and spatial orientation. Plan anticipation, action and reaction
where feasible; do not substitute arbitrary zooms for story events.
Keep dramatization visibly hypothetical and avoid adding facts beyond the notes.
Return JSON only."""
