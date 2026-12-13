"""Pure rules logic from SRD v1.2. No database access except where noted, so
every function can be tested against the worked examples in the SRD."""
from django.conf import settings

MAX_CREATION_TIER_ORDER = 4  # Expert. Master is earned, never bought.

# Infection (SRD section 9)
ZONE_INFECTION = {"head": 0, "body": 5, "legs": 10}
WEAPON_INFECTION = {"slash": 10, "pierce": 15, "burn": 10, "crush": 5, "frost": 0}
FLAG_INFECTION = {"foul": 10, "poisoned": 25}
MAJOR_WOUND_INFECTION = 10
TREATMENT_REDUCTION = {"bandaged": 15, "first_aid": 25, "poultice": 20}
INFECTION_MIN, INFECTION_MAX = 0, 95

# Rest and recovery (SRD section 10)
SHELTER_MODIFIER = {"luxury": 3, "standard": 2, "camp": 1, "poor": 0, "exposed": -1}
MEAL_MODIFIER = {"poor": 0, "good": 1, "excellent": 2, "masterwork": 3}


def infection_chance(environment, zone, damage_type, flags=(), major_wound=False, treatments=()):
    """Percent chance (0-95) that a wound becomes infected. Roll d100, equal or lower infects."""
    chance = environment
    chance += ZONE_INFECTION[zone.lower()]
    chance += WEAPON_INFECTION[damage_type.lower()]
    chance += sum(FLAG_INFECTION[f] for f in flags)
    if major_wound:
        chance += MAJOR_WOUND_INFECTION
    chance -= sum(TREATMENT_REDUCTION[t] for t in treatments)
    return max(INFECTION_MIN, min(INFECTION_MAX, chance))


def recovery_score(shelter, biome_rest, meal="poor", care=False, penalties=0):
    """Recovery Score = Shelter + Biome rest modifier + Meal + Care - status penalties."""
    return SHELTER_MODIFIER[shelter.lower()] + biome_rest + MEAL_MODIFIER[meal.lower()] + (1 if care else 0) - penalties


def hp_regained(score):
    """Below 0 = 0 HP, 0 to 2 = 1 HP, 3 or more = 2 HP."""
    if score < 0:
        return 0
    return 1 if score <= 2 else 2


# Combat (SRD section 6)
def player_attack_damage(attack_total, guard, damage_modifier):
    """Margin = attack total - guard. A miss (negative margin) does nothing."""
    margin = attack_total - guard
    return 0 if margin < 0 else margin + damage_modifier


def monster_attack_value(attack_base, tier_static_bonus):
    return attack_base + tier_static_bonus


def monster_damage(attack_value, defence_total, damage_modifier, armour_bonus=0):
    """The attack hits only if the Attack Value beats the player's defence total.
    Damage = margin + damage modifier - armour bonus, never below 0."""
    margin = attack_value - defence_total
    if margin <= 0:
        return 0
    return max(0, margin + damage_modifier - armour_bonus)


def hp_after_damage(current_hp, damage):
    """HP floors at 0. Reaching 0 means Last Breath, never an automatic death."""
    return max(0, current_hp - damage)


# Character creation (SRD section 4)
def point_cost(tiers):
    """`tiers` is an iterable of Tier objects, one per mastery."""
    return sum(tier.creation_cost for tier in tiers)


def validate_point_buy(tiers, budget=None):
    budget = settings.POINT_BUY_BUDGET if budget is None else budget
    tiers = list(tiers)
    errors = []
    if any(t.order > MAX_CREATION_TIER_ORDER for t in tiers):
        errors.append("Master cannot be chosen at character creation. It is earned through play.")
    cost = point_cost(tiers)
    if cost > budget:
        errors.append(f"You have spent {cost} points but only have {budget}.")
    return errors


def tier_for_xp(xp, tiers):
    """Highest tier whose cumulative XP threshold has been reached."""
    reached = [t for t in tiers if t.xp_threshold <= xp]
    return max(reached, key=lambda t: t.order) if reached else min(tiers, key=lambda t: t.order)
