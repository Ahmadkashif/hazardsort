"""The hazard groups, and which of the investigators' event codes fall in each."""

HAZARDS = {
    "power": ("Engine or power loss", "140 340 341 342 343"),
    "fuel": ("Fuel supply", "190 191 192 193 194"),
    "ground": ("Loss of control on the ground", "093 096 097 230 231 232 300"),
    "landing": ("Hard or misjudged landing", "090 091 092 284 370 380"),
    "gear": ("Landing gear", "094 095"),
    "flight": ("Loss of control in flight", "240 241 242 244 245 270 271 500"),
    "terrain": ("Hitting terrain or an obstacle", "120 220 470 490"),
    "systems": ("Aircraft systems or structure", "330 331 332 333 334 335 336 337 338"),
    "traffic": ("Other aircraft in the air", "100 250 260 283 361"),
    "ramp": ("Ramp, taxi and runway conflicts", "080 081 082 200 320"),
    "weather": ("Weather", "210 360 362 390 400 401 402"),
    "fire": ("Fire or smoke", "150 160 170"),
    "wildlife": ("Birds and animals", "310 901"),
    "people": ("Cabin and medical", "110 460 850"),
}
NAMES = {k: v[0] for k, v in HAZARDS.items()}
BY_CODE = {code: k for k, (_, codes) in HAZARDS.items() for code in codes.split()}

SEVERITY = ("Minimal", "Minor", "Major", "Severe", "Critical")
LIKELIHOOD = ("Very rare", "Rare", "Occasional", "Regular", "Frequent")
SEVERITY_CUTS = (0.05, 0.15, 0.30, 0.50)  # share of past reports with a death or serious injury
LIKELIHOOD_CUTS = (0.3, 1, 2, 5)  # past Part 135 reports a year, all operators together


def band(value, cuts):
    """1 to 5."""
    return 1 + sum(bool(value >= c) for c in cuts)


def level(severity, likelihood):
    score = severity * likelihood
    return "high" if score >= 12 else "medium" if score >= 6 else "low"
