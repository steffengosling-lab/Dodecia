"""Worked examples from SRD v1.2."""
from django.test import SimpleTestCase, TestCase

from core.seeding import seed_all
from rules import services
from rules.models import Tier


class InfectionTests(SimpleTestCase):
    def test_swamp_poisoned_pierce_to_legs_with_first_aid(self):
        # Swamp 40 + Legs 10 + Pierce 15 + poisoned 25 + major wound 10 - First Aid 25
        chance = services.infection_chance(40, "legs", "pierce", flags=["poisoned"], major_wound=True, treatments=["first_aid"])
        self.assertEqual(chance, 75)

    def test_clamped_to_95_and_never_negative(self):
        self.assertEqual(services.infection_chance(75, "legs", "pierce", flags=["poisoned"], major_wound=True), 95)
        self.assertEqual(services.infection_chance(5, "head", "frost", treatments=["first_aid", "poultice"]), 0)


class RecoveryTests(SimpleTestCase):
    def test_score_and_hp(self):
        self.assertEqual(services.recovery_score("standard", 1, "good", care=True), 5)
        self.assertEqual(services.hp_regained(5), 2)
        self.assertEqual(services.hp_regained(2), 1)
        self.assertEqual(services.hp_regained(0), 1)
        self.assertEqual(services.hp_regained(-1), 0)

    def test_exposed_swamp_is_a_bad_night(self):
        score = services.recovery_score("exposed", -2)
        self.assertEqual(score, -3)
        self.assertEqual(services.hp_regained(score), 0)


class CombatTests(SimpleTestCase):
    def test_player_damage_is_margin_plus_modifier(self):
        self.assertEqual(services.player_attack_damage(11, 4, 3), 10)
        self.assertEqual(services.player_attack_damage(3, 4, 3), 0)

    def test_monster_damage_and_armour(self):
        self.assertEqual(services.monster_damage(14, 9, 2), 7)
        self.assertEqual(services.monster_damage(14, 9, 2, armour_bonus=3), 4)
        self.assertEqual(services.monster_damage(9, 9, 2), 0)

    def test_hp_floors_at_zero(self):
        self.assertEqual(services.hp_after_damage(3, 12), 0)


class PointBuyTests(TestCase):
    def setUp(self):
        seed_all()
        self.t = {t.name: t for t in Tier.objects.all()}

    def test_within_budget(self):
        self.assertEqual(services.validate_point_buy([self.t["Expert"], self.t["Expert"], self.t["Practiced"]]), [])

    def test_over_budget_and_master_rejected(self):
        errors = services.validate_point_buy([self.t["Expert"]] * 3)
        self.assertEqual(len(errors), 1)
        self.assertTrue(any("Master" in e for e in services.validate_point_buy([self.t["Master"]])))

    def test_every_occupation_suggestion_is_legal(self):
        from characters.models import Occupation

        for occupation in Occupation.objects.all():
            tiers = [m.tier for m in occupation.masteries.select_related("tier")]
            self.assertEqual(services.validate_point_buy(tiers), [], occupation.name)


class WorkedCombatExamples(TestCase):
    def test_player_attack_beats_guard_and_monster_attack_misses_a_guarded_defence(self):
        # d12 + mastery + Spice totals 13 against Guard 10: 3 damage.
        self.assertEqual(services.player_attack_damage(13, 10, 0), 3)
        # Attack Value 8 against a defence of 9 (roll plus torso Guard 4): no damage.
        self.assertEqual(services.monster_damage(8, 9, 0), 0)
        # A defence of 5 loses by 3.
        self.assertEqual(services.monster_damage(8, 5, 0), 3)
