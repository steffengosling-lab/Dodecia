"""Seed data for SRD v1.2. Run `python manage.py seed` to load or refresh it."""

MASTERIES = [
    # slug, name, category, physical, description
    ("one_handed", "1-Handed", "combat", True, "Daggers, swords and other one-handed weapons."),
    ("two_handed", "2-Handed", "combat", True, "Hafted and two-handed weapons."),
    ("ranged", "Ranged", "combat", True, "Bows, slings, thrown weapons."),
    ("unarmed", "Unarmed", "combat", True, "Fists, grapples, brawling."),
    ("traversal", "Traversal", "exploration", True, "Running, climbing, swimming, balance, long travel."),
    ("observation", "Observation", "exploration", False, "Noticing details, searching, reading a scene."),
    ("bushcraft", "Bushcraft", "exploration", False, "Survival, tracking, foraging, making camp."),
    ("stealth", "Stealth", "exploration", True, "Moving unseen and unheard. Group checks use the lowest roll."),
    ("speechcraft", "Speechcraft", "social", False, "Persuasion, deception, conversation."),
    ("leadership", "Leadership", "social", False, "Commanding, inspiring, organising people."),
    ("commerce", "Commerce", "social", False, "Haggling, appraisal, trade."),
    ("first_aid", "First Aid", "crafts", False, "Treats statuses. Never restores HP directly."),
    ("cooking", "Cooking", "crafts", False, "Meals that improve recovery."),
    ("fabrication", "Fabrication", "crafts", False, "Making and repairing gear."),
    ("alchemy", "Alchemy", "crafts", False, "Potions, poultices, tinctures. Full system to come."),
    ("lore", "Lore", "crafts", False, "History, legends, languages, scholarship."),
    ("beastcraft", "Beastcraft", "crafts", False, "Animal handling, riding, creature knowledge."),
]

TIERS = [
    # name, order, dice_count, dice_sides, cost, passive DC, static bonus, cumulative XP
    ("Beginner", 0, 0, 0, 0, 6, 0, 0),
    ("Amateur", 1, 1, 4, 1, 7, 1, 10),
    ("Practiced", 2, 1, 6, 3, 8, 2, 30),
    ("Skilled", 3, 2, 4, 6, 10, 4, 100),
    ("Expert", 4, 2, 6, 10, 13, 7, 200),
    ("Master", 5, 3, 4, 15, 16, 10, 400),
]

DAMAGE_TYPES = [
    ("Slash", "Bleeding, Scarring", 10),
    ("Pierce", "Internal Injury, Infection", 15),
    ("Crush", "Concussion, Broken Bone, Winded", 5),
    ("Burn", "Burned, Scarring", 10),
    ("Frost", "Exposed, Numbness", 0),
]

SHELTERS = [
    ("Luxury", 3, "Manor, high-end inn", 0),
    ("Standard", 2, "House, inn, barracks", 1),
    ("Camp", 1, "Tent, prepared campsite", 2),
    ("Poor", 0, "Ruin, lean-to, cave", 3),
    ("Exposed", -1, "Rain, snow, open ground", 4),
]

# name, category, severity, min days, max days, effect, treatment DC, tier penalty, scope
STATUSES = [
    ("Tired", "condition", "minor", None, None, "-1 tier on physical masteries until the next Rest.", 6, 1, "physical"),
    ("Exhausted", "condition", "moderate", 2, 2, "-1 tier on all masteries. Clears after two good Rests.", 8, 1, "all"),
    ("Hungry", "condition", "minor", None, None, "Cannot benefit from a Good-or-better meal bonus until fed.", 6, 0, "none"),
    ("Starving", "condition", "moderate", 2, 2, "-1 tier on all masteries and no HP recovery until fed twice.", 8, 1, "all"),
    ("Exposed", "condition", "minor", None, None, "Recovery Score -2 until sheltered.", 6, 0, "none"),
    ("Winded", "physical", "minor", 0, 0, "-1 tier on the next roll. Lasts one scene.", 6, 1, "physical"),
    ("Bleeding", "physical", "minor", 3, 4, "Lose 1 HP per scene until treated.", 6, 0, "none"),
    ("Concussed", "physical", "moderate", 7, 14, "-1 tier on Observation and Lore.", 8, 0, "none"),
    ("Broken Rib", "physical", "major", 21, 28, "-1 tier on Traversal and combat masteries.", 10, 1, "physical"),
    ("Broken Limb", "physical", "major", 42, 56, "Limb unusable. A leg stops running, an arm stops 2-Handed use.", 10, 1, "physical"),
    ("Burned", "physical", "moderate", 14, 21, "Affected zone is impaired. +15% infection chance.", 8, 0, "none"),
    ("Poisoned", "physical", "moderate", 1, 3, "Lose 1 HP per scene until cured.", 8, 0, "none"),
    ("Minor Infection", "infection", "minor", 2, 2, "Recovery Score -1. Advances after 2 untreated days.", 8, 0, "none"),
    ("Major Infection", "infection", "major", 2, 2, "-1 tier on all masteries, Recovery Score -2. Advances after 2 untreated days.", 10, 1, "all"),
    ("Sepsis", "infection", "major", 2, 2, "Life-threatening. Death in 2 days without treatment.", 14, 1, "all"),
    ("Major Trauma", "physical", "major", 28, None, "Specific to the injury. The GM sets the lasting effect.", 10, 0, "none"),
]

# name, infection rating %, rest modifier, travel difficulty, danger 1-5
BIOMES = [
    ("City", 5, 1, "Trivial", 1),
    ("Village", 10, 1, "Trivial", 1),
    ("Road", 10, 0, "Trivial", 2),
    ("River", 20, 0, "Standard", 2),
    ("Coastal", 10, 0, "Standard", 2),
    ("Forest", 15, 0, "Standard", 2),
    ("Mountain", 10, -1, "Challenging", 3),
    ("Desert", 10, -1, "Challenging", 3),
    ("Ruins", 25, 0, "Standard", 3),
    ("Jungle", 25, -1, "Challenging", 3),
    ("Dungeon", 30, -1, "Standard", 4),
    ("Swamp", 40, -2, "Difficult", 4),
    ("Sewer", 50, -2, "Standard", 4),
    ("Corrupted Land", 75, -3, "Severe", 5),
]

# Occupation suggestions: name, description, {mastery slug: tier name}
OCCUPATIONS = [
    ("Hunter", "Tracks and takes game, and knows the wild.",
     {"ranged": "Skilled", "bushcraft": "Skilled", "stealth": "Practiced", "observation": "Practiced",
      "beastcraft": "Amateur", "traversal": "Amateur", "cooking": "Amateur"}),
    ("Soldier", "Trained to fight in formation and survive a campaign.",
     {"one_handed": "Skilled", "unarmed": "Practiced", "traversal": "Practiced", "leadership": "Amateur",
      "first_aid": "Amateur", "observation": "Amateur", "two_handed": "Amateur"}),
    ("Blacksmith", "Makes and mends metal and knows what it costs.",
     {"fabrication": "Expert", "two_handed": "Practiced", "commerce": "Practiced", "lore": "Amateur",
      "traversal": "Amateur"}),
    ("Healer", "Binds wounds and keeps the sick alive.",
     {"first_aid": "Expert", "alchemy": "Practiced", "lore": "Practiced", "bushcraft": "Amateur",
      "speechcraft": "Amateur", "cooking": "Amateur"}),
    ("Cook", "Feeds people well, which is half of staying alive.",
     {"cooking": "Expert", "commerce": "Practiced", "bushcraft": "Amateur", "first_aid": "Amateur",
      "speechcraft": "Amateur"}),
    ("Thief", "Lives by quiet hands and quick exits.",
     {"stealth": "Skilled", "one_handed": "Practiced", "observation": "Practiced", "speechcraft": "Practiced",
      "traversal": "Practiced"}),
    ("Scholar", "Reads, records and remembers.",
     {"lore": "Expert", "alchemy": "Practiced", "speechcraft": "Practiced", "observation": "Amateur"}),
    ("Merchant", "Moves goods and knows what people will pay.",
     {"commerce": "Expert", "speechcraft": "Practiced", "lore": "Amateur", "observation": "Amateur"}),
    ("Alchemist", "Brews remedies and poisons from what grows nearby.",
     {"alchemy": "Expert", "bushcraft": "Practiced", "first_aid": "Practiced", "lore": "Amateur",
      "fabrication": "Amateur"}),
    ("Scout", "Finds the way and sees trouble first.",
     {"traversal": "Skilled", "observation": "Skilled", "bushcraft": "Practiced", "stealth": "Practiced",
      "ranged": "Amateur"}),
    ("Beastmaster", "Works with animals and reads their moods.",
     {"beastcraft": "Expert", "bushcraft": "Practiced", "ranged": "Amateur", "unarmed": "Amateur",
      "observation": "Amateur"}),
    ("Captain", "Leads others and carries the weight of it.",
     {"leadership": "Expert", "one_handed": "Practiced", "speechcraft": "Practiced", "commerce": "Amateur"}),
]
