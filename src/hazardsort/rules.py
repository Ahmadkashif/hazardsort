"""The simple method the model has to beat: count hand-picked words for each hazard group."""

import re

WORDS = {
    "power": "loss of engine power|engine lost power|engine failure|engine quit|lost power|partial power|power loss|engine stopped",
    "fuel": "fuel exhaustion|fuel starvation|out of fuel|no fuel|empty fuel|fuel selector|water in the fuel|fuel contamination",
    "ground": "directional control|ground loop|veered|runway excursion|departed the runway|nosed over|rolled over|dynamic rollover",
    "landing": "hard landing|landed hard|bounced|porpoise|tail strike|tailstrike|overran|undershot|landed short|wrong runway",
    "gear": "landing gear collapsed|gear collapse|gear up|gear-up|extend the landing gear|gear warning|retracted",
    "flight": "stall|spin|loss of control|lost control|uncontrolled|tail rotor effectiveness|settling with power|vortex ring",
    "terrain": "struck trees|struck a tree|power line|powerline|wire|mountain|rising terrain|impacted terrain|collided with",
    "systems": "malfunction|electrical failure|flight control|pressurization|hydraulic|separated from the airplane|crack|structural failure",
    "traffic": "midair|mid-air|near miss|other airplane|resolution advisory|tcas|separation|wake turbulence",
    "ramp": "taxi|ramp|parked|tug|pushback|marshaller|propeller struck|runway incursion|hangar",
    "weather": "turbulence|icing|ice accumulation|thunderstorm|windshear|instrument meteorological|fog|whiteout|low visibility",
    "fire": "fire|smoke|flames|explosion|burning",
    "wildlife": "bird|birds|goose|geese|deer|coyote|vulture|wildlife",
    "people": "flight attendant|cabin|medical|heart attack|incapacitat|passenger fell|evacuation|slide",
}  # fmt: skip
PATTERNS = {k: re.compile(rf"\b(?:{v})", re.I) for k, v in WORDS.items()}


def classify(text, usual):
    """Hazard groups by number of matches. `usual` lists the groups from most to least common, to settle ties."""
    n = {k: len(p.findall(text)) for k, p in PATTERNS.items()}
    return sorted(PATTERNS, key=lambda k: (-n[k], usual.index(k)))
