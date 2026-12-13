from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from characters.models import Character, CharacterStatus
from characters.services import create_character, log_xp
from core.seeding import seed_all
from rules.models import DamageType, Mastery, ShelterType, StatusDefinition
from scenes.forms import SceneForm
from scenes.models import InfectionCheck, LastBreathEvent, Scene, Wound
from scenes.services import (apply_infection, close_scene, create_scene, record_wound, run_rest,
                             stabilise_attempt, treat_wound, wound_infection_chance)
from world.models import Biome, Campaign

User = get_user_model()
PW = "tide-and-silver-42"


class Dice:
    """A d100 that always rolls the same number."""

    def __init__(self, value):
        self.value = value

    def randint(self, low, high):
        return self.value


def status(name):
    return StatusDefinition.objects.get(name=name)


class SceneTestBase(TestCase):
    def setUp(self):
        seed_all()
        self.user = User.objects.create_user("ada", password=PW)
        self.char = create_character(self.user, "Brannoc")
        self.other = create_character(User.objects.create_user("bob", password=PW), "Mara")
        self.swamp = Biome.objects.get(name="Swamp")
        self.pierce = DamageType.objects.get(name="Pierce")
        self.slash = DamageType.objects.get(name="Slash")
        self.crush = DamageType.objects.get(name="Crush")

    def scene(self, scene_type="combat", biome=None, **kw):
        return create_scene("Test scene", scene_type, [self.char, self.other], biome=biome or self.swamp, **kw)

    def active(self, character, name):
        return character.statuses.filter(active=True, definition__name=name)


class WoundTests(SceneTestBase):
    def test_hp_floors_at_zero_and_starts_one_last_breath(self):
        scene = self.scene()
        record_wound(scene, self.char, "body", self.slash, 25)
        self.char.refresh_from_db()
        self.assertEqual((self.char.current_hp, self.char.state), (0, Character.LAST_BREATH))
        self.assertEqual(LastBreathEvent.objects.filter(character=self.char).count(), 1)
        record_wound(scene, self.char, "legs", self.slash, 3)
        self.assertEqual(LastBreathEvent.objects.filter(character=self.char).count(), 1)

    def test_a_wound_never_kills_outright_without_lethal_stakes(self):
        scene = self.scene()
        with self.assertRaises(ValueError):
            record_wound(scene, self.char, "head", self.slash, 30, immediate_death=True)
        self.char.refresh_from_db()
        self.assertNotEqual(self.char.state, Character.DEAD)

    def test_immediate_death_with_lethal_stakes(self):
        scene = self.scene(lethal_stakes=True)
        record_wound(scene, self.char, "head", self.slash, 0, immediate_death=True)
        self.char.refresh_from_db()
        self.assertEqual(self.char.state, Character.DEAD)

    def test_optional_status_is_applied(self):
        record_wound(self.scene(), self.char, "body", self.slash, 2, status_definition=status("Bleeding"))
        self.assertTrue(self.active(self.char, "Bleeding").exists())

    def test_still_exposed_keeps_the_recovery_penalty(self):
        self.char.current_hp = 5
        self.char.save()
        CharacterStatus.apply(self.char, status("Exposed"), 1)
        result = run_rest([self.char], ShelterType.objects.get(name="Exposed"), "poor", 0, 10, rng=Dice(100))
        self.assertEqual(result[0]["score"], -1 - 2)

    def test_scene_needs_a_location_or_biome(self):
        form = SceneForm({"title": "x", "scene_type": "combat", "participants": [self.char.pk], "meal_quality": "poor"})
        self.assertFalse(form.is_valid())


class InfectionTests(SceneTestBase):
    def wound(self, scene, **kw):
        return record_wound(scene, self.char, "legs", self.pierce, 1, flag="poisoned", major=True, **kw)

    def test_chance_matches_the_srd_example(self):
        scene = self.scene()
        wound = self.wound(scene)
        # 40 + 10 + 15 + 25 + 10 = 100, which the 95% cap holds down
        self.assertEqual(wound_infection_chance(wound, scene.infection_rating), 95)
        treat_wound(wound, "first_aid")
        self.assertEqual(wound_infection_chance(wound, scene.infection_rating), 75)

    def test_roll_equal_to_chance_infects(self):
        scene = self.scene()
        wound = self.wound(scene)
        treat_wound(wound, "first_aid")
        close_scene(scene, rng=Dice(75))
        self.assertTrue(self.active(self.char, "Minor Infection").exists())
        check = InfectionCheck.objects.get(wound=wound)
        self.assertEqual((check.roll, check.chance, check.infected), (75, 75, True))
        self.assertIsNone(self.active(self.char, "Minor Infection").first().expires_day)

    def test_roll_above_chance_is_clear(self):
        scene = self.scene()
        wound = self.wound(scene)
        treat_wound(wound, "first_aid")
        close_scene(scene, rng=Dice(76))
        self.assertFalse(self.active(self.char, "Minor Infection").exists())
        self.assertFalse(InfectionCheck.objects.get(wound=wound).infected)

    def test_treatments_stack_and_chance_never_goes_below_zero(self):
        scene = self.scene(biome=Biome.objects.get(name="City"))
        wound = record_wound(scene, self.char, "head", self.crush, 1)
        for kind in ("bandaged", "first_aid", "poultice"):
            treat_wound(wound, kind)
        self.assertEqual(wound_infection_chance(wound, scene.infection_rating), 0)

    def test_one_check_per_wound_and_no_double_infection(self):
        scene = self.scene()
        self.wound(scene)
        record_wound(scene, self.char, "body", self.slash, 1)
        close_scene(scene, rng=Dice(1))
        self.assertEqual(InfectionCheck.objects.count(), 2)
        self.assertEqual(self.active(self.char, "Minor Infection").count(), 1)

    def test_scene_cannot_be_closed_twice(self):
        scene = self.scene()
        close_scene(scene, rng=Dice(100))
        with self.assertRaises(ValueError):
            close_scene(scene)


class SceneCloseTests(SceneTestBase):
    def test_untreated_bleeding_costs_a_hp_and_treated_does_not(self):
        scene = self.scene()
        CharacterStatus.apply(self.char, status("Bleeding"), 1)
        treated = CharacterStatus.apply(self.other, status("Bleeding"), 1)
        treated.treated = True
        treated.save()
        close_scene(scene, rng=Dice(100))
        self.char.refresh_from_db(), self.other.refresh_from_db()
        self.assertEqual((self.char.current_hp, self.other.current_hp), (9, 10))

    def test_bleeding_to_zero_starts_last_breath_but_does_not_kill_in_the_same_close(self):
        self.char.current_hp = 1
        self.char.save()
        scene = self.scene()
        CharacterStatus.apply(self.char, status("Bleeding"), 1)
        close_scene(scene, rng=Dice(100))
        self.char.refresh_from_db()
        self.assertEqual(self.char.state, Character.LAST_BREATH)
        self.assertEqual(self.char.last_breath_events.get().outcome, LastBreathEvent.PENDING)

    def test_winded_lasts_one_scene(self):
        CharacterStatus.apply(self.char, status("Winded"), 1)
        close_scene(self.scene(), rng=Dice(100))
        self.assertFalse(self.active(self.char, "Winded").exists())

    def test_untreated_last_breath_dies_at_scene_end(self):
        scene = self.scene()
        record_wound(scene, self.char, "body", self.slash, 12)
        close_scene(scene, rng=Dice(100))
        self.char.refresh_from_db()
        self.assertEqual(self.char.state, Character.DEAD)
        self.assertEqual(self.char.last_breath_events.get().outcome, LastBreathEvent.DIED)

    def test_mercy_spares_and_leaves_a_major_trauma(self):
        scene = self.scene()
        record_wound(scene, self.char, "body", self.slash, 12)
        close_scene(scene, mercy_ids={self.char.pk}, rng=Dice(100))
        self.char.refresh_from_db()
        self.assertEqual(self.char.state, Character.STABILISED)
        self.assertTrue(self.active(self.char, "Major Trauma").exists())

    def test_stabilising_with_first_aid_survives_the_close(self):
        scene = self.scene()
        record_wound(scene, self.char, "body", self.slash, 12)
        event = self.char.last_breath_events.get()
        stabilise_attempt(event, False)
        self.assertEqual(event.outcome, LastBreathEvent.PENDING)
        stabilise_attempt(event, True, trauma_note="crushed chest")
        self.assertEqual(event.attempts, 2)
        close_scene(scene, rng=Dice(100))
        self.char.refresh_from_db()
        self.assertEqual(self.char.state, Character.STABILISED)
        self.assertTrue(self.active(self.char, "Major Trauma").exists())

    def test_only_participants_are_affected(self):
        outsider = create_character(User.objects.create_user("cy", password=PW), "Sela")
        CharacterStatus.apply(outsider, status("Bleeding"), 1)
        close_scene(self.scene(), rng=Dice(100))
        outsider.refresh_from_db()
        self.assertEqual(outsider.current_hp, 10)


class RestTests(SceneTestBase):
    def rest(self, shelter="Standard", meal="good", biome_rest=0, rating=10, hearty=(), chars=None, rng=None):
        return run_rest(chars or [self.char], ShelterType.objects.get(name=shelter), meal, biome_rest, rating,
                        hearty_ids=set(hearty), rng=rng or Dice(100))

    def test_recovery_score_sets_hp(self):
        self.char.current_hp = 4
        self.char.save()
        result = self.rest("Standard", "good")  # 2 + 0 + 1 = 3
        self.assertEqual((result[0]["score"], result[0]["hp_gained"]), (3, 2))
        self.char.refresh_from_db()
        self.assertEqual(self.char.current_hp, 6)

    def test_bad_swamp_night_recovers_nothing_and_adds_exposed(self):
        self.char.current_hp = 4
        self.char.save()
        result = self.rest("Exposed", "poor", biome_rest=-2)
        self.assertEqual((result[0]["score"], result[0]["hp_gained"]), (-3, 0))
        self.assertTrue(self.active(self.char, "Exposed").exists())

    def test_sheltered_rest_clears_exposed(self):
        CharacterStatus.apply(self.char, status("Exposed"), 1)
        self.rest("Camp", "poor")
        self.assertFalse(self.active(self.char, "Exposed").exists())

    def test_care_and_hearty_portion_each_add_one(self):
        self.char.current_hp = 2
        self.char.save()
        wound = record_wound(self.scene(), self.char, "body", self.slash, 0)
        treat_wound(wound, "bandaged")
        self.char.refresh_from_db()
        result = self.rest("Poor", "poor", hearty={self.char.pk})  # 0 + 0 + 0 + care 1 + hearty 1 = 2
        self.assertEqual(result[0]["score"], 2)

    def test_day_advances_and_xp_is_banked(self):
        melee = Mastery.objects.get(slug="one_handed")
        for _ in range(10):
            log_xp(self.char, melee, "normal", self.user)
        self.rest()
        self.assertEqual(Campaign.get().current_day, 2)
        self.assertEqual(self.char.masteries.get(mastery=melee).tier.name, "Amateur")

    def test_tired_clears_on_a_good_rest_but_not_a_bad_one(self):
        CharacterStatus.apply(self.char, status("Tired"), 1)
        self.rest("Exposed", "poor", biome_rest=-2)
        self.assertTrue(self.active(self.char, "Tired").exists())
        self.rest("Camp", "poor")
        self.assertFalse(self.active(self.char, "Tired").exists())

    def test_stabilised_becomes_recovering_and_stays_so_with_major_trauma(self):
        scene = self.scene()
        record_wound(scene, self.char, "body", self.slash, 12)
        stabilise_attempt(self.char.last_breath_events.get(), True)
        self.rest("Luxury", "excellent")
        self.char.refresh_from_db()
        self.assertGreaterEqual(self.char.current_hp, 1)
        self.assertEqual(self.char.state, Character.RECOVERING)

    def test_recovering_becomes_healthy_without_major_trauma(self):
        self.char.state = Character.RECOVERING
        self.char.current_hp = 3
        self.char.save()
        self.rest("Standard", "good")
        self.char.refresh_from_db()
        self.assertEqual(self.char.state, Character.HEALTHY)

    def test_last_breath_and_dead_cannot_rest(self):
        self.char.state = Character.LAST_BREATH
        self.char.current_hp = 0
        self.char.save()
        result = self.rest()
        self.assertIsNone(result[0]["score"])
        self.char.refresh_from_db()
        self.assertEqual(self.char.current_hp, 0)


class HungerTests(SceneTestBase):
    def rest(self, meal):
        return run_rest([self.char], ShelterType.objects.get(name="Standard"), meal, 0, 10, rng=Dice(100))

    def test_missed_meal_hungry_then_starving_after_two_days(self):
        self.rest("none")
        self.assertTrue(self.active(self.char, "Hungry").exists())
        self.rest("none")
        self.assertTrue(self.active(self.char, "Hungry").exists())
        self.rest("none")
        self.assertTrue(self.active(self.char, "Starving").exists())
        self.assertFalse(self.active(self.char, "Hungry").exists())

    def test_starving_blocks_hp_and_needs_two_meals(self):
        self.char.current_hp = 5
        self.char.save()
        CharacterStatus.apply(self.char, status("Starving"), 1)
        result = self.rest("none")
        self.assertEqual(result[0]["hp_gained"], 0)
        self.rest("good")
        self.assertFalse(self.active(self.char, "Starving").exists())
        self.assertTrue(self.active(self.char, "Hungry").exists())
        self.rest("good")
        self.assertFalse(self.active(self.char, "Hungry").exists())

    def test_fed_characters_stay_fed(self):
        self.rest("poor")
        self.assertFalse(self.active(self.char, "Hungry").exists())


class InfectionProgressionTests(SceneTestBase):
    def rest(self, rng=None):
        return run_rest([self.char], ShelterType.objects.get(name="Standard"), "good", 0, 10, rng=rng or Dice(100))

    def test_untreated_infection_worsens_every_two_days_and_ends_in_death(self):
        apply_infection(self.char, "Minor Infection", Campaign.get().current_day)
        self.rest()
        self.assertTrue(self.active(self.char, "Minor Infection").exists())  # one day is not enough
        self.rest()
        self.assertTrue(self.active(self.char, "Major Infection").exists())
        self.rest(), self.rest()
        self.assertTrue(self.active(self.char, "Sepsis").exists())
        self.rest(), self.rest()
        self.char.refresh_from_db()
        self.assertEqual(self.char.state, Character.DEAD)

    def test_treatment_steps_an_infection_down(self):
        status_row = apply_infection(self.char, "Major Infection", 1)
        status_row.treated = True
        status_row.save()
        self.rest()
        self.assertTrue(self.active(self.char, "Minor Infection").exists())
        self.assertFalse(self.active(self.char, "Major Infection").exists())

    def test_treated_minor_infection_clears(self):
        status_row = apply_infection(self.char, "Minor Infection", 1)
        status_row.treated = True
        status_row.save()
        self.rest()
        self.assertFalse(self.char.statuses.filter(active=True, definition__category="infection").exists())

    def test_infection_penalises_recovery(self):
        apply_infection(self.char, "Major Infection", Campaign.get().current_day)
        self.char.current_hp = 5
        self.char.save()
        result = self.rest()  # standard 2 + good meal 1 - major infection 2 = 1
        self.assertEqual(result[0]["score"], 1)

    def test_rest_rechecks_untreated_wounds_and_infects(self):
        record_wound(self.scene(), self.char, "legs", self.pierce, 1)
        wound = Wound.objects.get()
        wound.infection_checked = True
        wound.save()
        results = self.rest(rng=Dice(1))
        self.assertTrue(self.active(self.char, "Minor Infection").exists())
        self.assertTrue(results[0]["notes"])

    def test_treated_wounds_are_not_rechecked_and_close(self):
        wound = record_wound(self.scene(), self.char, "legs", self.pierce, 1)
        treat_wound(wound, "first_aid")
        self.rest(rng=Dice(1))
        self.assertFalse(self.active(self.char, "Minor Infection").exists())
        wound.refresh_from_db()
        self.assertFalse(wound.open)

    def test_old_wounds_close_after_four_days(self):
        wound = record_wound(self.scene(), self.char, "legs", self.crush, 1)
        for _ in range(4):
            self.rest()
        wound.refresh_from_db()
        self.assertFalse(wound.open)

    def scene(self):
        return create_scene("s", "combat", [self.char], biome=self.swamp)


class SceneViewTests(SceneTestBase):
    def setUp(self):
        super().setUp()
        self.gm = User.objects.create_user("gm", password=PW, is_staff=True)

    def test_gm_only(self):
        scene = self.scene()
        self.client.login(username="ada", password=PW)
        for url in (reverse("scenes:list"), reverse("scenes:new"), reverse("scenes:detail", args=[scene.pk])):
            self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(reverse("scenes:close", args=[scene.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("scenes:add_wound", args=[scene.pk]), {}).status_code, 403)

    def test_full_flow_through_the_views(self):
        self.client.login(username="gm", password=PW)
        response = self.client.post(reverse("scenes:new"), {
            "title": "Ambush at the ford", "scene_type": "combat", "biome": self.swamp.pk,
            "participants": [self.char.pk], "meal_quality": "poor",
        })
        scene = Scene.objects.get()
        self.assertRedirects(response, reverse("scenes:detail", args=[scene.pk]))
        self.client.post(reverse("scenes:add_wound", args=[scene.pk]), {
            "character": self.char.pk, "zone": "legs", "damage_type": self.pierce.pk, "damage": 3, "wound_flag": "foul",
        })
        wound = Wound.objects.get()
        page = self.client.get(reverse("scenes:detail", args=[scene.pk]))
        self.assertContains(page, "Pierce to the legs")
        self.assertContains(page, "75%")  # swamp 40 + legs 10 + pierce 15 + foul 10
        self.client.post(reverse("scenes:wound_treat", args=[wound.pk]), {"kind": "first_aid"})
        self.assertContains(self.client.get(reverse("scenes:detail", args=[scene.pk])), "50%")
        self.client.post(reverse("scenes:close", args=[scene.pk]))
        scene.refresh_from_db()
        self.assertFalse(scene.is_open)
        self.assertEqual(InfectionCheck.objects.count(), 1)
        self.assertIn("Infection d100", scene.report)

    def test_closed_scenes_reject_new_wounds(self):
        scene = self.scene()
        close_scene(scene, rng=Dice(100))
        self.client.login(username="gm", password=PW)
        response = self.client.post(reverse("scenes:add_wound", args=[scene.pk]), {
            "character": self.char.pk, "zone": "body", "damage_type": self.slash.pk, "damage": 1, "wound_flag": "none",
        })
        self.assertEqual(response.status_code, 404)

    def test_lethal_stakes_checkbox_only_appears_when_flagged(self):
        self.client.login(username="gm", password=PW)
        calm = self.scene()
        lethal = self.scene(lethal_stakes=True)
        self.assertNotContains(self.client.get(reverse("scenes:detail", args=[calm.pk])), "Immediate Death")
        self.assertContains(self.client.get(reverse("scenes:detail", args=[lethal.pk])), "Immediate Death")

    def test_rest_scene_close_uses_scene_settings(self):
        self.char.current_hp = 3
        self.char.save()
        scene = self.scene("rest", shelter=ShelterType.objects.get(name="Luxury"), meal_quality="masterwork")
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("scenes:close", args=[scene.pk]))
        self.char.refresh_from_db()
        self.assertEqual(self.char.current_hp, 5)  # luxury 3 + swamp -2 + masterwork 3 = 4 -> 2 HP
        self.assertEqual(Campaign.get().current_day, 2)

    def test_player_sees_their_wounds_on_the_character_sheet(self):
        record_wound(self.scene(), self.char, "body", self.slash, 2)
        self.client.login(username="ada", password=PW)
        page = self.client.get(reverse("characters:detail"))
        self.assertContains(page, "Slash to the body")
        self.assertContains(page, "Untreated")
