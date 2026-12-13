"""NPC generator. Rolls a draft NPC from an occupation template.

NPCs never roll dice in play. The generator only decides their mastery tiers,
and passive DCs come from the tier table. Masteries not stored on an NPC
default to DC 6 (Beginner), as in SRD v1.2."""
import random

from django.db import transaction

from characters.models import Character, CharacterMastery, Occupation
from rules.models import Mastery, Tier

from . import generator_data as data
from .models import NameTable, NPCProfile

DEFAULT_DC = 6


def weighted_choice(rng, options):
    """options: list of (value, weight) or objects with a weight attribute."""
    values = [o[0] for o in options]
    weights = [o[-1] for o in options]
    return rng.choices(values, weights=weights, k=1)[0]


def pick_occupation(rng):
    occupations = list(Occupation.objects.all())
    return rng.choices(occupations, weights=[o.weight for o in occupations], k=1)[0]


def make_name(rng, culture):
    given = list(NameTable.objects.filter(culture=culture, kind=NameTable.GIVEN).values_list("name", flat=True))
    family = list(NameTable.objects.filter(culture=culture, kind=NameTable.FAMILY).values_list("name", flat=True))
    if not given:
        given = data.GIVEN_NAMES
    if not family:
        family = data.FAMILY_NAMES
    for _ in range(30):
        name = f"{rng.choice(given)} {rng.choice(family)}"
        if not Character.objects.filter(name__iexact=name).exists():
            return name
    n = 2
    while Character.objects.filter(name__iexact=f"{name} {n}").exists():
        n += 1
    return f"{name} {n}"


def roll_tiers(rng, occupation, shift, allow_side_skill=True):
    """Template tiers shifted by seniority, clamped to Beginner..Expert. Returns {slug: Tier}."""
    tiers = {t.order: t for t in Tier.objects.all()}
    result = {}
    for om in occupation.masteries.select_related("mastery", "tier"):
        order = max(0, min(data.MAX_NPC_TIER_ORDER, om.tier.order + shift))
        if order > 0:
            result[om.mastery.slug] = tiers[order]
    if allow_side_skill and rng.random() < data.SIDE_SKILL_CHANCE:
        spare = [m for m in Mastery.objects.all() if m.slug not in result and m.slug not in
                 {om.mastery.slug for om in occupation.masteries.select_related("mastery")}]
        if spare:
            result[rng.choice(spare).slug] = tiers[1]
    return result


@transaction.atomic
def generate_npc(occupation=None, location=None, culture="Common", rng=None):
    """Create one draft NPC (Character kind=NPC plus NPCProfile)."""
    rng = rng or random.Random()
    occupation = occupation or pick_occupation(rng)
    seniority, shift, _ = weighted_choice(rng, [((s, sh, w), w) for s, sh, w in data.SENIORITY])
    tiers = roll_tiers(rng, occupation, shift)

    masteries = {m.slug: m for m in Mastery.objects.all()}
    best = max(tiers.values(), key=lambda t: t.order, default=None)
    top_slugs = [slug for slug, t in tiers.items() if best and t.order == best.order]
    speciality = rng.choice(data.SPECIALITIES[rng.choice(top_slugs)]) if top_slugs else ""
    quirk = rng.choice(data.QUIRKS)
    disposition = weighted_choice(rng, data.DISPOSITIONS)
    name = make_name(rng, culture)
    where = f" in {location.title}" if location else ""
    description = (
        f"{name} is a {seniority.lower()} {occupation.name.lower()}{where}"
        + (f", known for {speciality}." if speciality else ".")
        + f" {quirk}"
    )

    character = Character.objects.create(
        name=name, kind=Character.NPC, description=description, occupation=occupation, location=location
    )
    CharacterMastery.objects.bulk_create(
        CharacterMastery(character=character, mastery=masteries[slug], tier=tier,
                         current_xp=tier.xp_threshold, lifetime_xp=tier.xp_threshold)
        for slug, tier in tiers.items()
    )
    NPCProfile.objects.create(
        character=character, role=occupation.name, disposition=disposition, speciality=speciality,
        quirk=quirk, seniority=seniority, home_location=location,
    )
    return character


def generate_many(count, **kwargs):
    return [generate_npc(**kwargs) for _ in range(count)]


def passive_defences(character):
    """Every mastery with its passive DC. Unlisted masteries default to DC 6."""
    owned = {cm.mastery_id: cm for cm in character.masteries.select_related("mastery", "tier")}
    rows = []
    for mastery in Mastery.objects.all():
        cm = owned.get(mastery.pk)
        rows.append({
            "mastery": mastery,
            "tier": cm.tier if cm else None,
            "dc": cm.tier.passive_dc if cm else DEFAULT_DC,
        })
    return rows
