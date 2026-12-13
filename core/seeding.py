"""Idempotent loader for rules, biomes and occupation suggestions."""
from bestiary.models import MonsterSpawn, MonsterType
from characters.models import Occupation, OccupationMastery
from npcs import generator_data
from npcs.models import NameTable
from rules import seed_data as data
from rules.models import DamageType, Mastery, ShelterType, StatusDefinition, Tier
from world.models import Biome, Campaign


def seed_all():
    for order, (slug, name, category, physical, description) in enumerate(data.MASTERIES):
        Mastery.objects.update_or_create(
            slug=slug,
            defaults=dict(name=name, category=category, is_physical=physical, description=description, order=order),
        )
    for name, order, count, sides, cost, passive, bonus, xp in data.TIERS:
        Tier.objects.update_or_create(
            name=name,
            defaults=dict(order=order, dice_count=count, dice_sides=sides, creation_cost=cost,
                          passive_dc=passive, static_bonus=bonus, xp_threshold=xp),
        )
    for name, effects, infection in data.DAMAGE_TYPES:
        DamageType.objects.update_or_create(name=name, defaults=dict(effects=effects, infection_modifier=infection))
    for name, modifier, examples, order in data.SHELTERS:
        ShelterType.objects.update_or_create(
            name=name, defaults=dict(recovery_modifier=modifier, examples=examples, order=order)
        )
    for name, category, severity, low, high, effect, dc, penalty, scope in data.STATUSES:
        StatusDefinition.objects.update_or_create(
            name=name,
            defaults=dict(category=category, severity=severity, duration_min_days=low, duration_max_days=high,
                          effect=effect, treatment_dc=dc, tier_penalty=penalty, penalty_scope=scope),
        )
    for name, infection, rest, travel, danger in data.BIOMES:
        Biome.objects.update_or_create(
            name=name,
            defaults=dict(infection_rating=infection, rest_modifier=rest, travel_difficulty=travel, danger_rating=danger),
        )
    for name, description, spread in data.OCCUPATIONS:
        occupation, _ = Occupation.objects.update_or_create(name=name, defaults=dict(description=description))
        occupation.masteries.all().delete()
        for slug, tier_name in spread.items():
            OccupationMastery.objects.create(
                occupation=occupation, mastery=Mastery.objects.get(slug=slug), tier=Tier.objects.get(name=tier_name)
            )
    Campaign.get()
    seed_names()
    seed_monsters()


def seed_names():
    for name in generator_data.GIVEN_NAMES:
        NameTable.objects.get_or_create(culture="Common", kind=NameTable.GIVEN, name=name)
    for name in generator_data.FAMILY_NAMES:
        NameTable.objects.get_or_create(culture="Common", kind=NameTable.FAMILY, name=name)


# Starter creatures. Created once and never overwritten, so your edits in the admin are safe.
# title, teaser, attack base, tier, damage mod, damage type, hp, guards (head, body, legs), flag, danger, weakness
STARTER_MONSTERS = [
    ("Giant Rat", "Vermin the size of a dog, found wherever people leave rubbish.", 4, "Beginner", 0, "Pierce", 3, (2, 3, 3), "foul", 1, "Flees when its nest is threatened."),
    ("Carrion Crows", "A flock that follows the wounded.", 5, "Amateur", 0, "Slash", 4, (2, 3, 3), "none", 1, "Scatter at loud noise or fire."),
    ("Wolf", "Lean pack hunters that test a group for weakness.", 7, "Amateur", 1, "Pierce", 7, (2, 3, 3), "none", 2, "Will not press a fight against fire."),
    ("Dire Boar", "A bristling tusker with a short temper.", 8, "Practiced", 3, "Pierce", 12, (3, 5, 4), "none", 3, "Slow to turn once it has charged."),
    ("Bog Lurker", "Something patient and cold that waits under black water.", 8, "Practiced", 2, "Pierce", 9, (2, 3, 3), "foul", 3, "Pulls back from bright light."),
    ("Cave Bear", "A heavy bear defending its den.", 9, "Skilled", 4, "Crush", 16, (3, 5, 4), "none", 4, "Avoids sustained fire and loud noise."),
]
STARTER_SPAWNS = {
    "Forest": [("Wolf", 10, 1, 4), ("Dire Boar", 4, 1, 2), ("Cave Bear", 2, 1, 1)],
    "Mountain": [("Wolf", 5, 1, 3), ("Cave Bear", 6, 1, 1)],
    "Swamp": [("Bog Lurker", 10, 1, 2), ("Giant Rat", 4, 2, 6), ("Carrion Crows", 4, 3, 8)],
    "Sewer": [("Giant Rat", 12, 2, 8), ("Bog Lurker", 3, 1, 1)],
    "Ruins": [("Giant Rat", 6, 2, 6), ("Carrion Crows", 6, 3, 8), ("Wolf", 3, 1, 3)],
    "Dungeon": [("Giant Rat", 6, 2, 6), ("Bog Lurker", 2, 1, 1)],
    "Road": [("Wolf", 3, 1, 3), ("Carrion Crows", 3, 3, 8)],
    "Corrupted Land": [("Bog Lurker", 6, 1, 3)],
}


def seed_monsters():
    for (title, teaser, base, tier, mod, dtype, hp, guards, flag, danger, weakness) in STARTER_MONSTERS:
        if MonsterType.objects.filter(title=title).exists():
            continue
        MonsterType.objects.create(
            title=title, teaser=teaser, attack_base=base, attack_tier=Tier.objects.get(name=tier),
            damage_modifier=mod, damage_type=DamageType.objects.get(name=dtype), hp=hp,
            guard_head=guards[0], guard_body=guards[1], guard_legs=guards[2], wound_flag=flag,
            danger_rating=danger, weakness=weakness,
        )
    for biome_name, spawns in STARTER_SPAWNS.items():
        biome = Biome.objects.get(name=biome_name)
        for title, weight, low, high in spawns:
            monster = MonsterType.objects.get(title=title)
            MonsterSpawn.objects.get_or_create(
                biome=biome, monster=monster, defaults=dict(weight=weight, group_min=low, group_max=high)
            )
