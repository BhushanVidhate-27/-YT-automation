"""An opt-in curiosity documentary profile; no third-party scripts or media."""
PROFILE = "vekso-inspired"
TOPIC = "How Polynesian Wayfinders Found Land Before They Could See It"
SOURCES = [
    "https://www.manoa.hawaii.edu/exploringourfluidearth/physical/navigation-and-transportation/wayfinding-and-navigation",
]
BEATS = (
    "Open at sea with a concrete puzzle: the horizon is empty, but you need to know which way to sail. Ask the central question quickly. Do not introduce the channel.",
    "Explain a baseline using the horizon and the rising or setting positions of known stars; separate keeping a heading from finding land. No invented named navigator or dialogue.",
    "Make the ocean itself the clue: persistent swells help keep direction, and some islands change nearby patterns. Show the difference with a concrete example without giving a universal rule.",
    "Bring in seabirds returning toward land and localized clouds as possible evidence. Note that behavior varies by bird and conditions. No exact distances, supernatural effects, or guaranteed signs.",
    "Resolve the opening: observations support one another, and experience matters more than any single clue. Mention modern practice and close with a concrete payoff, not a generic recap.",
)

def get_profile(name):
    if name in ("", "standard"):
        return None
    if name != PROFILE:
        raise ValueError("Unknown documentary narrative profile")
    return PROFILE

def act_brief(number, topic):
    if not 1 <= number <= 5:
        raise ValueError("The curiosity profile has exactly five acts")
    details = {
        "reference": "General curiosity-documentary format only; never copy a creator's lines, phrasing, title, sequence of particular examples, voice, or assets.",
        "must_follow_this_act": BEATS[number-1] if topic == TOPIC else (
            "Open in an imagined concrete situation and ask the central survival or everyday-life question.",
            "Show what makes the initial problem hard with a single visible example.",
            "Explain an overlooked mechanism through a specific scene, not a lecture.",
            "Test the mechanism against a complication. Distinguish evidence from inference.",
            "Answer the opening question with a specific payoff and no invented evidence.",
        )[number-1],
        "narration": "Conversational English, one visual action or idea per beat, explain causal links, scene first, no imitation, no filler or invented facts.",
        "source_urls_for_reference": SOURCES if topic == TOPIC else [],
    }
    if topic == TOPIC:
        details["verified_fact_notes"] = [
            "Traditional Pacific wayfinders use sun, stars, swells, and other observations to keep orientation.",
            "Land can interrupt swell patterns. Returning seabirds or a localized cloud can suggest land, but no single cue guarantees it.",
            "Hōkūleʻa demonstrates the continuing practice of traditional wayfinding; avoid implying it represents all Polynesian practices."
        ]
    return details
