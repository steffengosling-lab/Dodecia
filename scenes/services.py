"""Scene, wound, infection, Last Breath and Rest logic (SRD v1.2 sections 7 to 11).

Dice are injectable: pass any object with `randint(a, b)` as `rng` so tests are
deterministic."""
import random

from django.db import transaction

from characters.models import Character, CharacterStatus
from characters.services import consolidate_xp
from rules.models import ShelterType, StatusDefinition
from rules.services import MEAL_MODIFIER, hp_regained, infection_chance, recovery_score
from world.models import Campaign

from .models import InfectionCheck, LastBreathEvent, Scene, Wound

INFECTION_ORDER = ["Minor Infection", "Major Infection", "Sepsis"]
INFECTION_PROGRESS_DAYS = 2
WOUND_HEAL_DAYS = 4
DEFAULT_INFECTION_RATING = 10  # used for quick rests with no scene
# Recovery Score penalties from statuses
STATUS_RECOVERY_PENALTY = {"Exposed": 2, "Minor Infection": 1, "Major Infection": 2, "Sepsis": 2}


def _definition(name):
    return StatusDefinition.objects.get(name=name)


def apply_infection(character, stage, day):
    """Infection statuses advance by the clock, so they never auto-expire."""
    status = CharacterStatus.apply(character, _definition(stage), day, cause="Infected wound")
    status.expires_day = None
    status.save(update_fields=["expires_day"])
    return status


def has_active_infection(character):
    return character.statuses.filter(active=True, definition__category="infection").exists()


# ---------------------------------------------------------------- wounds

def wound_infection_chance(wound, rating):
    return infection_chance(
        rating, wound.zone, wound.damage_type.name, flags=wound.flags, major_wound=wound.major,
        treatments=[t for t in wound.treatments],
    )


@transaction.atomic
def record_wound(scene, character, zone, damage_type, damage, flag="none", major=False,
                 status_definition=None, immediate_death=False, cause=""):
    """Record a wound, take the HP, and start Last Breath at 0 HP. HP never goes below 0."""
    if immediate_death and not scene.lethal_stakes:
        raise ValueError("Immediate Death needs Lethal Stakes, agreed with the players beforehand.")
    day = Campaign.get().current_day
    wound = Wound.objects.create(
        character=character, scene=scene, zone=zone, damage_type=damage_type, damage=damage,
        wound_flag=flag, major=major, day=day,
    )
    if immediate_death:
        character.current_hp = 0
        character.state = Character.DEAD
        character.save(update_fields=["current_hp", "state"])
        return wound
    if damage and character.state != Character.DEAD:
        character.apply_hp_delta(-damage)
    if character.state == Character.LAST_BREATH and not character.last_breath_events.filter(
        outcome=LastBreathEvent.PENDING
    ).exists():
        LastBreathEvent.objects.create(
            character=character, scene=scene, cause=cause or f"{damage_type.name} to the {zone}",
            location=scene.location, day=day,
        )
    if status_definition:
        CharacterStatus.apply(character, status_definition, day, cause=f"{damage_type.name} to the {zone}")
    return wound


def treat_wound(wound, kind):
    """kind is bandaged, first_aid or poultice. Each lowers infection chance when the scene closes."""
    if kind not in ("bandaged", "first_aid", "poultice"):
        raise ValueError(kind)
    setattr(wound, kind, True)
    wound.treated_day = Campaign.get().current_day
    wound.save()


def roll_infection(wound, scene, rating, rng):
    """One d100 check. Equal or lower infects. Skips characters who are already infected."""
    chance = wound_infection_chance(wound, rating)
    roll = rng.randint(1, 100)
    infected = roll <= chance and not has_active_infection(wound.character) and not wound.infected
    day = Campaign.get().current_day
    check = InfectionCheck.objects.create(wound=wound, scene=scene, day=day, chance=chance, roll=roll, infected=infected)
    if infected:
        wound.infected = True
        apply_infection(wound.character, "Minor Infection", day)
    return check


# ---------------------------------------------------------------- last breath

@transaction.atomic
def stabilise_attempt(event, success, trauma_note=""):
    """First Aid DC 12. Survivors gain a Major Trauma status."""
    event.attempts += 1
    if success and event.outcome == LastBreathEvent.PENDING:
        event.outcome = LastBreathEvent.STABILISED
        event.trauma_note = trauma_note or event.trauma_note
        character = event.character
        character.state = Character.STABILISED
        character.save(update_fields=["state"])
        CharacterStatus.apply(character, _definition("Major Trauma"), Campaign.get().current_day,
                              cause=event.trauma_note or event.cause)
    event.save()
    return event


# ---------------------------------------------------------------- scenes

@transaction.atomic
def create_scene(title, scene_type, participants, location=None, biome=None, lethal_stakes=False,
                 shelter=None, meal_quality="poor", cook=None, hearty=(), notes=""):
    scene = Scene.objects.create(
        title=title, scene_type=scene_type, location=location, biome=biome, lethal_stakes=lethal_stakes,
        shelter=shelter, meal_quality=meal_quality, cook=cook, notes=notes, day=Campaign.get().current_day,
    )
    scene.participants.set(participants)
    scene.hearty.set(hearty)
    if location:
        Character.objects.filter(pk__in=[c.pk for c in participants]).update(location=location)
    return scene


@transaction.atomic
def close_scene(scene, mercy_ids=(), rng=None):
    """Run the scene-close pipeline and return the report lines."""
    if not scene.is_open:
        raise ValueError("This scene is already closed.")
    rng = rng or random.Random()
    report = []
    participants = list(scene.participants.all())
    pending_ids = list(
        LastBreathEvent.objects.filter(outcome=LastBreathEvent.PENDING, character__in=participants)
        .values_list("id", flat=True)
    )

    # 1. Infection checks for wounds taken in this scene
    for wound in scene.wounds.filter(infection_checked=False).select_related("character", "damage_type"):
        check = roll_infection(wound, scene, scene.infection_rating, rng)
        wound.infection_checked = True
        wound.save(update_fields=["infection_checked", "infected"])
        outcome = "INFECTED" if check.infected else "clear"
        report.append(f"{wound.character.name}: {wound.damage_type.name} to the {wound.zone}. "
                      f"Infection d100 {check.roll} vs {check.chance}%: {outcome}.")

    # 2. Bleeding and poison tick (treated ones have stopped)
    for character in participants:
        character.refresh_from_db()
        if character.state == Character.DEAD or character.current_hp == 0:
            continue
        for status in character.statuses.filter(active=True, definition__name__in=["Bleeding", "Poisoned"]):
            if status.treated:
                continue
            character.apply_hp_delta(-1)
            report.append(f"{character.name} loses 1 HP to {status.definition.name.lower()}.")
            if character.state == Character.LAST_BREATH and not character.last_breath_events.filter(
                outcome=LastBreathEvent.PENDING
            ).exists():
                LastBreathEvent.objects.create(
                    character=character, scene=scene, cause=status.definition.name, location=scene.location,
                    day=Campaign.get().current_day,
                )
                report.append(f"{character.name} is in Last Breath.")
            if character.current_hp == 0:
                break

    # 3. Winded lasts one scene
    CharacterStatus.objects.filter(character__in=participants, active=True, definition__name="Winded").update(active=False)

    # 4. Unresolved Last Breath: death, or Mercy if the GM chose it
    for event in LastBreathEvent.objects.filter(id__in=pending_ids).select_related("character"):
        character = event.character
        if character.pk in mercy_ids:
            event.outcome = LastBreathEvent.MERCY
            character.state = Character.STABILISED
            CharacterStatus.apply(character, _definition("Major Trauma"), Campaign.get().current_day,
                                  cause=event.trauma_note or "Mercy: survived at a cost")
            report.append(f"{character.name} was spared by Mercy, and carries a Major Trauma.")
        else:
            event.outcome = LastBreathEvent.DIED
            character.state = Character.DEAD
            report.append(f"{character.name} died. Last Breath was not treated before the scene ended.")
        character.save(update_fields=["state"])
        event.save()

    # 5. Rest scenes also run recovery
    if scene.scene_type == Scene.REST:
        shelter = scene.shelter or ShelterType.objects.get(name="Poor")
        results = run_rest(
            [c for c in participants], shelter, scene.meal_quality, scene.rest_modifier, scene.infection_rating,
            hearty_ids={c.pk for c in scene.hearty.all()}, rng=rng, scene=scene,
        )
        report.extend(rest_report(results))

    from django.utils import timezone

    scene.closed_at = timezone.now()
    scene.report = "\n".join(report)
    scene.save(update_fields=["closed_at", "report"])
    return report


# ---------------------------------------------------------------- rest

def _score_penalty(statuses, sheltered):
    """Exposed only hurts recovery while the character is still sleeping rough."""
    return sum(
        STATUS_RECOVERY_PENALTY.get(s.definition.name, 0)
        for s in statuses
        if not (sheltered and s.definition.name == "Exposed")
    )


@transaction.atomic
def run_rest(characters, shelter, meal_quality, biome_rest, infection_rating, hearty_ids=(), rng=None, scene=None):
    """One Rest: infection rechecks and progression, hunger, Recovery Score and HP, XP consolidation,
    then the campaign day advances. Returns a list of per-character result dicts."""
    rng = rng or random.Random()
    campaign = Campaign.get()
    today, new_day = campaign.current_day, campaign.current_day + 1
    fed = meal_quality != "none"
    meal_key = meal_quality if fed else "poor"
    assert meal_key in MEAL_MODIFIER
    results = []

    for character in characters:
        character.refresh_from_db()
        result = {"character": character, "score": None, "hp_gained": 0, "notes": [], "promotions": []}
        results.append(result)
        if character.state in (Character.DEAD, Character.LAST_BREATH):
            result["notes"].append("Cannot rest. Not stable enough to recover.")
            continue
        notes = result["notes"]
        statuses = list(character.statuses.filter(active=True).select_related("definition"))
        by_name = {s.definition.name: s for s in statuses}

        # Infection rechecks on open, untreated wounds
        for wound in character.wounds.filter(open=True, infected=False).select_related("damage_type"):
            if wound.is_treated:
                continue
            check = roll_infection(wound, scene, infection_rating, rng)
            if check.infected:
                notes.append(f"{wound.damage_type.name} wound to the {wound.zone} became infected (d100 {check.roll} vs {check.chance}%).")
        # Wounds close once treated or old enough
        for wound in character.wounds.filter(open=True):
            if wound.is_treated or new_day - wound.day >= WOUND_HEAL_DAYS:
                wound.open = False
                wound.save(update_fields=["open"])

        # Infection progression: treatment steps it down, neglect steps it up
        for status in statuses:
            name = status.definition.name
            if name not in INFECTION_ORDER or not status.active:
                continue
            idx = INFECTION_ORDER.index(name)
            if status.treated:
                status.active = False
                status.save(update_fields=["active"])
                if idx:
                    apply_infection(character, INFECTION_ORDER[idx - 1], new_day)
                    notes.append(f"Treatment lowered {name} to {INFECTION_ORDER[idx - 1]}.")
                else:
                    notes.append("The infection cleared.")
            elif new_day - status.applied_day >= INFECTION_PROGRESS_DAYS:
                status.active = False
                status.save(update_fields=["active"])
                if idx == 2:
                    character.state = Character.DEAD
                    character.save(update_fields=["state"])
                    notes.append("Died of sepsis.")
                else:
                    apply_infection(character, INFECTION_ORDER[idx + 1], new_day)
                    notes.append(f"{name} worsened to {INFECTION_ORDER[idx + 1]}.")
        if character.state == Character.DEAD:
            continue

        # Hunger
        starving = "Starving" in by_name
        if fed:
            if "Hungry" in by_name:
                by_name["Hungry"].active = False
                by_name["Hungry"].save(update_fields=["active"])
            if starving:
                by_name["Starving"].active = False
                by_name["Starving"].save(update_fields=["active"])
                CharacterStatus.apply(character, _definition("Hungry"), new_day, cause="Half-fed")
                notes.append("Starving eased to Hungry. Another meal is needed.")
        elif starving:
            notes.append("Still starving.")
        elif "Hungry" in by_name:
            if new_day - by_name["Hungry"].applied_day >= 2:
                by_name["Hungry"].active = False
                by_name["Hungry"].save(update_fields=["active"])
                CharacterStatus.apply(character, _definition("Starving"), new_day, cause="Went without food")
                notes.append("Hunger became Starving.")
        else:
            CharacterStatus.apply(character, _definition("Hungry"), new_day, cause="Missed a meal")
            notes.append("Missed a meal and is now Hungry.")

        # Shelter and exposure
        if shelter.name == "Exposed":
            if "Exposed" not in by_name:
                CharacterStatus.apply(character, _definition("Exposed"), new_day, cause="Slept without shelter")
        elif "Exposed" in by_name:
            by_name["Exposed"].active = False
            by_name["Exposed"].save(update_fields=["active"])

        # Recovery Score and HP
        care = (
            character.wounds.filter(treated_day=today).exists()
            or character.statuses.filter(treated_day=today).exists()
        )
        score = recovery_score(shelter.name, biome_rest, meal_key, care=care, penalties=_score_penalty(statuses, sheltered=shelter.name != "Exposed"))
        if character.pk in hearty_ids:
            score += 1
            notes.append("Hearty portion: +1.")
        result["score"] = score
        gained = 0 if starving else hp_regained(score)
        if character.current_hp >= character.max_hp:
            gained = 0
        if gained:
            before = character.current_hp
            character.apply_hp_delta(gained)
            result["hp_gained"] = character.current_hp - before
        elif starving:
            notes.append("Too hungry to recover HP.")

        # A good rest clears Tired
        if score >= 0 and "Tired" in by_name:
            by_name["Tired"].active = False
            by_name["Tired"].save(update_fields=["active"])
            notes.append("No longer Tired.")

        # State: Stabilised becomes Recovering, then Healthy once Major Trauma has passed
        if character.state == Character.STABILISED and character.current_hp >= 1:
            character.state = Character.RECOVERING
        if character.state == Character.RECOVERING and character.current_hp >= 1:
            trauma = character.statuses.filter(active=True, definition__name="Major Trauma").exists()
            if not trauma:
                character.state = Character.HEALTHY
        character.save(update_fields=["state"])

        if character.kind == Character.PC:
            result["promotions"] = consolidate_xp(character)

    # The day passes
    campaign.current_day = new_day
    campaign.save()
    CharacterStatus.objects.filter(active=True, expires_day__isnull=False, expires_day__lte=new_day).exclude(
        definition__category="infection"
    ).update(active=False)
    return results


def rest_report(results):
    lines = []
    for r in results:
        c = r["character"]
        if r["score"] is None:
            lines.append(f"{c.name}: {' '.join(r['notes'])}")
            continue
        head = f"{c.name}: Recovery Score {r['score']}, +{r['hp_gained']} HP."
        lines.append(" ".join([head] + r["notes"]))
        for mastery, old, new in r["promotions"]:
            lines.append(f"{c.name}: {mastery.name} promoted from {old.name} to {new.name}.")
    return lines
