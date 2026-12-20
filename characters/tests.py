from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from characters.models import Character, CharacterStatus, Item, XPEvent
from characters.services import consolidate_xp, create_character, effective_tier_order, log_xp, pending_xp
from core.seeding import seed_all
from rules.models import Mastery, StatusDefinition, Tier

User = get_user_model()
PW = "tide-and-silver-42"


class XPTests(TestCase):
    def setUp(self):
        seed_all()
        self.user = User.objects.create_user("ada", password=PW)
        self.character = create_character(self.user, "Brannoc")
        self.melee = Mastery.objects.get(slug="one_handed")

    def test_one_xp_per_roll_and_double_for_either_crit(self):
        self.assertEqual(log_xp(self.character, self.melee, XPEvent.NORMAL, self.user).amount, 1)
        self.assertEqual(log_xp(self.character, self.melee, XPEvent.CRIT_SUCCESS, self.user).amount, 2)
        self.assertEqual(log_xp(self.character, self.melee, XPEvent.CRIT_FAIL, self.user).amount, 2)

    def test_xp_is_pending_until_rest(self):
        log_xp(self.character, self.melee, XPEvent.NORMAL, self.user)
        cm = self.character.masteries.get(mastery=self.melee)
        self.assertEqual(cm.current_xp, 0)
        self.assertEqual(pending_xp(self.character), {self.melee.pk: 1})

    def test_consolidation_promotes_at_threshold_and_never_demotes(self):
        for _ in range(10):
            log_xp(self.character, self.melee, XPEvent.NORMAL, self.user)
        promotions = consolidate_xp(self.character)
        cm = self.character.masteries.get(mastery=self.melee)
        self.assertEqual(cm.tier.name, "Amateur")
        self.assertEqual(cm.current_xp, 10)
        self.assertEqual(len(promotions), 1)
        self.assertEqual(pending_xp(self.character), {})
        self.assertEqual(consolidate_xp(self.character), [])

    def test_voided_events_do_not_count(self):
        event = log_xp(self.character, self.melee, XPEvent.CRIT_SUCCESS, self.user)
        event.voided = True
        event.save()
        self.assertEqual(pending_xp(self.character), {})

    def test_starting_tier_sets_baseline_xp(self):
        expert = Tier.objects.get(name="Expert")
        char = create_character(self.user, "Sela", tiers_by_slug={"lore": expert})
        cm = char.masteries.get(mastery__slug="lore")
        self.assertEqual(cm.current_xp, expert.xp_threshold)

    def test_player_can_log_xp_from_character_page(self):
        self.client.login(username="ada", password=PW)
        self.client.post(reverse("characters:add_xp"), {"mastery": self.melee.pk, "outcome": "crit_success"})
        self.assertEqual(pending_xp(self.character), {self.melee.pk: 2})

    def test_invalid_outcome_falls_back_to_normal(self):
        self.client.login(username="ada", password=PW)
        self.client.post(reverse("characters:add_xp"), {"mastery": self.melee.pk, "outcome": "cheat"})
        self.assertEqual(pending_xp(self.character), {self.melee.pk: 1})


class StatusAndHPTests(TestCase):
    def setUp(self):
        seed_all()
        self.user = User.objects.create_user("ada", password=PW)
        self.expert = Tier.objects.get(name="Expert")
        self.character = create_character(self.user, "Brannoc", tiers_by_slug={"traversal": self.expert, "lore": self.expert})

    def test_hp_floors_at_zero_and_starts_last_breath(self):
        self.character.apply_hp_delta(-25)
        self.character.refresh_from_db()
        self.assertEqual(self.character.current_hp, 0)
        self.assertEqual(self.character.state, Character.LAST_BREATH)

    def test_hp_never_exceeds_max(self):
        self.character.apply_hp_delta(+5)
        self.assertEqual(self.character.current_hp, 10)

    def test_tired_lowers_physical_masteries_only(self):
        tired = StatusDefinition.objects.get(name="Tired")
        status = CharacterStatus.apply(self.character, tired, day=1)
        traversal = self.character.masteries.get(mastery__slug="traversal")
        lore = self.character.masteries.get(mastery__slug="lore")
        self.assertEqual(effective_tier_order(traversal, [status]), 3)
        self.assertEqual(effective_tier_order(lore, [status]), 4)

    def test_treating_a_status_reduces_its_impact(self):
        tired = StatusDefinition.objects.get(name="Tired")
        status = CharacterStatus.apply(self.character, tired, day=1)
        status.treated = True
        traversal = self.character.masteries.get(mastery__slug="traversal")
        self.assertEqual(effective_tier_order(traversal, [status]), 4)

    def test_bleeding_lasts_three_to_four_days(self):
        bleeding = StatusDefinition.objects.get(name="Bleeding")
        for _ in range(20):
            status = CharacterStatus.apply(self.character, bleeding, day=10)
            self.assertIn(status.expires_day, (13, 14))

    def test_character_page_shows_reduced_tier(self):
        CharacterStatus.apply(self.character, StatusDefinition.objects.get(name="Tired"), day=1)
        self.client.login(username="ada", password=PW)
        self.assertContains(self.client.get(reverse("characters:detail")), "acts as Skilled")


class RollButtonTests(TestCase):
    def setUp(self):
        seed_all()
        self.user = User.objects.create_user("ada", password=PW)
        self.character = create_character(self.user, "Brannoc")
        self.client.login(username="ada", password=PW)

    def test_each_mastery_row_has_a_roll_and_a_crit_button(self):
        page = self.client.get(reverse("characters:detail")).content.decode()
        rows = self.character.masteries.count()
        self.assertEqual(page.count('class="button roll-btn"'), rows)
        self.assertEqual(page.count("roll-crit"), rows)
        self.assertNotIn('id="xp-mastery"', page)

    def test_roll_button_logs_one_xp_and_crit_button_two(self):
        mastery = self.character.masteries.first().mastery
        for outcome in ("normal", "crit_success"):
            self.client.post(reverse("characters:add_xp"), {"mastery": mastery.pk, "outcome": outcome})
        self.assertEqual(sorted(e.amount for e in self.character.xp_events.all()), [1, 2])


class GearTests(TestCase):
    def setUp(self):
        from characters.models import Item
        from rules.models import DamageType

        self.Item = Item
        seed_all()
        self.user = User.objects.create_user("ada", password=PW)
        self.character = create_character(self.user, "Brannoc")
        self.melee = Mastery.objects.get(slug="one_handed")
        self.slash = DamageType.objects.first()
        self.client.login(username="ada", password=PW)

    def armour(self, name, zone, bonus, equipped=True):
        return self.Item.objects.create(character=self.character, name=name, kind="armour", zone=zone,
                                        guard_bonus=bonus, equipped=equipped)

    def test_guard_is_base_plus_best_equipped_piece_per_zone(self):
        from characters.services import guard_for

        self.armour("Helmet", "head", 3)
        self.armour("Gambeson", "body", 2)
        self.armour("Plate", "body", 4, equipped=False)  # not worn, so it does not count
        totals = {g["zone"]: g["total"] for g in guard_for(self.character)}
        self.assertEqual(totals, {"head": 5, "body": 6, "legs": 4})
        self.armour("Mail", "body", 3)
        self.assertEqual({g["zone"]: g["total"] for g in guard_for(self.character)}["body"], 7)

    def test_a_plus_one_weapon_adds_to_damage_and_only_one_weapon_is_equipped(self):
        from characters.services import equipped_weapon, toggle_equipped

        sword = self.Item.objects.create(character=self.character, name="Sword", kind="weapon", mastery=self.melee,
                                         damage_type=self.slash, damage_modifier=2, refinement=1)
        axe = self.Item.objects.create(character=self.character, name="Axe", kind="weapon", mastery=self.melee,
                                       damage_type=self.slash)
        toggle_equipped(sword)
        toggle_equipped(axe)
        self.assertEqual(equipped_weapon(self.character), axe)
        sword.refresh_from_db()
        self.assertFalse(sword.equipped)
        self.assertEqual((sword.total_damage_modifier, sword.display_name), (3, "Sword +1"))

    def test_character_page_shows_guard_weapon_and_attack_button(self):
        self.armour("Helmet", "head", 3)
        sword = self.Item.objects.create(character=self.character, name="Sword", kind="weapon", mastery=self.melee,
                                         damage_type=self.slash, refinement=1, equipped=True)
        page = self.client.get(reverse("characters:detail")).content.decode()
        self.assertIn("Helmet", page)
        self.assertIn("Sword +1", page)
        self.assertIn(">Attack<", page)

    def test_players_can_equip_only_their_own_items(self):
        mine = self.armour("Helmet", "head", 3, equipped=False)
        other = create_character(User.objects.create_user("bo", password=PW), "Other")
        theirs = self.Item.objects.create(character=other, name="Hat", kind="armour", zone="head", guard_bonus=1)
        self.client.post(reverse("characters:equip", args=[mine.pk]))
        self.assertEqual(self.client.post(reverse("characters:equip", args=[theirs.pk])).status_code, 404)
        mine.refresh_from_db()
        theirs.refresh_from_db()
        self.assertTrue(mine.equipped)
        self.assertFalse(theirs.equipped)

    def test_armour_needs_a_zone_and_a_weapon_needs_a_mastery(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            self.Item(character=self.character, name="Hat", kind="armour").full_clean()
        with self.assertRaises(ValidationError):
            self.Item(character=self.character, name="Stick", kind="weapon").full_clean()


class ArmourBonusTests(TestCase):
    def test_armour_bonus_is_the_best_equipped_piece_in_the_zone_and_reduces_damage(self):
        from characters.models import Item
        from characters.services import armour_bonus_for
        from rules import services

        seed_all()
        character = create_character(User.objects.create_user("ada", password=PW), "Brannoc")
        Item.objects.create(character=character, name="Helmet", kind="armour", zone="head", guard_bonus=3, equipped=True)
        Item.objects.create(character=character, name="Plate", kind="armour", zone="body", guard_bonus=4)  # not worn
        self.assertEqual(armour_bonus_for(character, "head"), 3)
        self.assertEqual(armour_bonus_for(character, "body"), 0)
        # Attack Value 14 against a defence of 9 (roll plus Guard), monster modifier +2: 7, less the helmet's 3.
        self.assertEqual(services.monster_damage(14, 9, 2, armour_bonus=armour_bonus_for(character, "head")), 4)


class SheetInventoryTests(TestCase):
    def setUp(self):
        seed_all()
        self.user = User.objects.create_user("inv", password="tide-and-silver-42")
        self.character = create_character(self.user, "Carrier")
        self.client.login(username="inv", password="tide-and-silver-42")
        Item.objects.create(character=self.character, name="Iron Cap", kind="armour", zone="head", guard_bonus=2, equipped=True)
        Item.objects.create(character=self.character, name="Rope", kind="other")

    def test_inventory_groups_equipped_and_carried(self):
        page = self.client.get(reverse("characters:detail"))
        self.assertEqual([i.name for i in page.context["equipped_items"]], ["Iron Cap"])
        self.assertEqual([i.name for i in page.context["carried_items"]], ["Rope"])
        self.assertContains(page, 'id="tab-inventory"')

    def test_equip_returns_to_the_inventory_tab(self):
        rope = Item.objects.get(name="Rope")
        reply = self.client.post(reverse("characters:equip", args=[rope.pk]))
        self.assertEqual(reply.status_code, 302)
        self.assertTrue(reply["Location"].endswith("#tab-inventory"))
