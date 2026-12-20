"""Character creation, XP logging and consolidation, effective tiers."""
from collections import defaultdict

from django.db import transaction
from django.utils import timezone

from rules.models import Mastery, Tier
from rules.services import tier_for_xp, validate_point_buy

from .models import Character, CharacterMastery, Party, PlayerProfile, XPEvent


class PointBuyError(ValueError):
    pass


@transaction.atomic
def create_character(owner, name, description="", occupation=None, tiers_by_slug=None):
    """Create a player character with all masteries. `tiers_by_slug` maps a mastery
    slug to a Tier; anything missing starts at Beginner. Validates the 25-point buy."""
    tiers = list(Tier.objects.all())
    beginner = min(tiers, key=lambda t: t.order)
    masteries = list(Mastery.objects.all())
    chosen = {m.slug: (tiers_by_slug or {}).get(m.slug, beginner) for m in masteries}
    errors = validate_point_buy(chosen.values())
    if errors:
        raise PointBuyError(" ".join(errors))

    character = Character.objects.create(
        name=name, description=description, occupation=occupation, party=Party.default()
    )
    PlayerProfile.objects.create(character=character, owner=owner)
    CharacterMastery.objects.bulk_create(
        CharacterMastery(
            character=character, mastery=m, tier=chosen[m.slug],
            current_xp=chosen[m.slug].xp_threshold, lifetime_xp=chosen[m.slug].xp_threshold,
        )
        for m in masteries
    )
    return character


def log_xp(character, mastery, outcome, user, note=""):
    return XPEvent.objects.create(
        character=character, mastery=mastery, outcome=outcome,
        amount=XPEvent.amount_for(outcome), logged_by=user, note=note,
    )


def pending_xp(character):
    """{mastery_id: pending XP} for events not yet consolidated or voided."""
    pending = defaultdict(int)
    for event in character.xp_events.filter(consolidated_at__isnull=True, voided=False):
        pending[event.mastery_id] += event.amount
    return dict(pending)


@transaction.atomic
def consolidate_xp(character):
    """Called at Rest. Adds pending XP to each mastery and promotes tiers that cross a
    threshold. Tiers never go down. Returns a list of (mastery, old tier, new tier)."""
    tiers = list(Tier.objects.all())
    promotions = []
    pending = pending_xp(character)
    for cm in character.masteries.select_related("mastery", "tier"):
        gained = pending.get(cm.mastery_id, 0)
        if not gained:
            continue
        cm.current_xp += gained
        cm.lifetime_xp += gained
        new_tier = tier_for_xp(cm.current_xp, tiers)
        if new_tier.order > cm.tier.order:
            promotions.append((cm.mastery, cm.tier, new_tier))
            cm.tier = new_tier
        cm.save()
    character.xp_events.filter(consolidated_at__isnull=True, voided=False).update(consolidated_at=timezone.now())
    return promotions


def effective_tier_order(character_mastery, active_statuses):
    """Tier order after status penalties. Stored XP and tier are never changed."""
    penalty = 0
    for status in active_statuses:
        scope = status.definition.penalty_scope
        if scope == "all" or (scope == "physical" and character_mastery.mastery.is_physical):
            penalty += status.tier_penalty
    return max(0, character_mastery.tier.order - penalty)


def grant_discovery(entry, level, party=None, character=None, source="GM grant"):
    """Reveal an entry to a party or to one character. Never lowers an existing level."""
    if (party is None) == (character is None):
        raise ValueError("Give exactly one of party or character.")
    from characters.models import Discovery

    lookup = {"entry": entry, "party": party} if party else {"entry": entry, "character": character}
    lookup["character" if party else "party"] = None
    existing = Discovery.objects.filter(**lookup).first()
    if existing:
        if level > existing.level:
            existing.level = level
            existing.save()
        return existing
    return Discovery.objects.create(**lookup, level=level, source=source[:120])


# Base Guard per body zone, before armour (SRD: head 2, torso 4, legs 4).
BASE_GUARD = {"head": 2, "body": 4, "legs": 4}


def guard_for(character):
    """Guard per zone: the base plus the best equipped armour piece in that zone."""
    best = {}
    for item in character.items.filter(kind="armour", equipped=True):
        if item.zone and item.guard_bonus >= best.get(item.zone, (0, None))[0]:
            best[item.zone] = (item.guard_bonus, item)
    rows = []
    for zone, base in BASE_GUARD.items():
        bonus, item = best.get(zone, (0, None))
        rows.append({"zone": zone, "base": base, "bonus": bonus, "item": item, "total": base + bonus})
    return rows


def armour_bonus_for(character, zone):
    """Damage taken in a zone is reduced by the best equipped armour piece there
    (the same number that raises that zone's Guard)."""
    return next((g["bonus"] for g in guard_for(character) if g["zone"] == zone), 0)


def equipped_weapon(character):
    return character.items.filter(kind="weapon", equipped=True).select_related("mastery", "damage_type").first()


def toggle_equipped(item):
    """Equip or unequip an item. Equipping a weapon puts away any other weapon."""
    item.equipped = not item.equipped
    if item.equipped and item.kind == "weapon":
        item.character.items.filter(kind="weapon", equipped=True).exclude(pk=item.pk).update(equipped=False)
    item.save()
    return item
