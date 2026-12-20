from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from characters.models import Character, CharacterStatus, XPEvent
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
