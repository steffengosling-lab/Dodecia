"""Tables that drive the NPC generator. Edit freely."""

# label, tier shift applied to the occupation template, weight
SENIORITY = [
    ("Apprentice", -2, 25),
    ("Journeyman", -1, 40),
    ("Seasoned", 0, 25),
    ("Veteran", 1, 10),
]
MAX_NPC_TIER_ORDER = 4  # Expert. Master NPCs are placed by the GM, never rolled.
SIDE_SKILL_CHANCE = 0.5

DISPOSITIONS = [("friendly", 20), ("neutral", 45), ("wary", 25), ("hostile", 10)]

SPECIALITIES = {
    "one_handed": ["duelling", "city watch drills", "close-quarters work"],
    "two_handed": ["heavy weapons", "axe work", "bracing a line"],
    "ranged": ["bowcraft", "slingshot accuracy", "hunting at distance"],
    "unarmed": ["wrestling", "tavern brawling", "breaking holds"],
    "traversal": ["mountain paths", "long marches", "river crossings"],
    "observation": ["reading a room", "spotting tracks", "noticing what is missing"],
    "bushcraft": ["finding water", "tracking", "making camp in bad weather"],
    "stealth": ["quiet entries", "shadowing people", "moving through crowds"],
    "speechcraft": ["calming a crowd", "negotiation", "telling a convincing lie"],
    "leadership": ["rallying tired people", "organising watches", "giving orders that stick"],
    "commerce": ["appraising goods", "haggling", "knowing who is buying"],
    "first_aid": ["bandaging", "setting bones", "treating fever"],
    "cooking": ["camp stews", "preserving food", "feeding a crowd cheaply"],
    "fabrication": ["tools and hinges", "armour repair", "making things from scrap"],
    "alchemy": ["poultices", "tinctures", "identifying plants"],
    "lore": ["local history", "old songs", "reading old hands"],
    "beastcraft": ["horses", "hounds", "calming frightened animals"],
}

QUIRKS = [
    "Talks to their tools.", "Never sits with their back to a door.", "Counts everything twice.",
    "Hums when nervous.", "Collects odd buttons.", "Swears by an unlikely folk remedy.",
    "Remembers every debt, owed or owing.", "Distrusts anyone who smiles too easily.",
    "Tells the same story to every stranger.", "Keeps a tiny notebook of grudges.",
    "Will not eat before sunset.", "Is unusually fond of a three-legged dog.",
    "Walks with a slight limp they refuse to explain.", "Quotes a dead mentor at every opportunity.",
    "Cannot resist a wager.", "Wears far too many layers.", "Laughs at the wrong moments.",
    "Polishes something whenever idle.", "Names every animal they meet.", "Whistles to keep the dark away.",
]

GIVEN_NAMES = [
    "Aldric", "Bryn", "Cael", "Dara", "Edda", "Fenn", "Garrick", "Hale", "Isolde", "Joren", "Kestrel",
    "Lyra", "Maren", "Nell", "Osric", "Perrin", "Quill", "Rowan", "Sela", "Tobin", "Una", "Vance",
    "Wren", "Yara", "Zane", "Brannoc", "Mara", "Tamsin", "Corin", "Elowen",
]
FAMILY_NAMES = [
    "Ashby", "Brook", "Cray", "Dunmore", "Everly", "Fisk", "Garrow", "Hollis", "Ives", "Kell", "Lorne",
    "Marsh", "Nash", "Orme", "Pike", "Rook", "Stannard", "Thorne", "Vale", "Wick",
]
