from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from characters.models import Character, CharacterStatus, Discovery, XPEvent
from characters.services import create_character, log_xp
from core.seeding import seed_all
from rules.models import Mastery, StatusDefinition
from wiki.models import Entry
from world.models import Campaign

User = get_user_model()
PW = "tide-and-silver-42"


class GMTests(TestCase):
    def setUp(self):
        seed_all()
        self.gm = User.objects.create_user("gm", password=PW, is_staff=True)
        self.player = User.objects.create_user("ada", password=PW)
        self.character = create_character(self.player, "Brannoc")

    def test_players_get_403_and_anonymous_are_redirected(self):
        urls = [reverse(n) for n in ("gm:dashboard", "gm:biomes", "gm:discoveries")]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 302)
        self.client.login(username="ada", password=PW)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(reverse("gm:rest")).status_code, 403)

    def test_gm_sees_dashboard_and_biomes(self):
        self.client.login(username="gm", password=PW)
        self.assertContains(self.client.get(reverse("gm:dashboard")), "Brannoc")
        biomes = self.client.get(reverse("gm:biomes"))
        self.assertContains(biomes, "Corrupted Land")
        self.assertContains(biomes, "75%")

    def test_rest_consolidates_xp_and_advances_the_day(self):
        melee = Mastery.objects.get(slug="one_handed")
        for _ in range(10):
            log_xp(self.character, melee, XPEvent.NORMAL, self.player)
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("gm:rest"))
        self.assertEqual(Campaign.get().current_day, 2)
        self.assertEqual(self.character.masteries.get(mastery=melee).tier.name, "Amateur")

    def test_rest_expires_finished_statuses(self):
        status = CharacterStatus.objects.create(
            character=self.character, definition=StatusDefinition.objects.get(name="Winded"), applied_day=1, expires_day=2
        )
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("gm:rest"))
        status.refresh_from_db()
        self.assertFalse(status.active)

    def test_gm_grants_party_and_bespoke_discoveries_without_lowering_levels(self):
        entry = Entry.objects.create(title="Hollow Keep", kind="lore")
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("gm:discoveries"), {"entry": entry.pk, "level": 3, "target": "party"})
        self.client.post(reverse("gm:discoveries"), {"entry": entry.pk, "level": 1, "target": "party"})
        self.assertEqual(Discovery.objects.get(entry=entry, party__isnull=False).level, 3)
        self.client.post(reverse("gm:discoveries"), {"entry": entry.pk, "level": 2, "target": str(self.character.pk)})
        self.assertEqual(Discovery.objects.get(entry=entry, character=self.character).level, 2)

    def test_gm_can_void_xp_and_adjust_hp(self):
        melee = Mastery.objects.get(slug="one_handed")
        event = log_xp(self.character, melee, XPEvent.NORMAL, self.player)
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("gm:void_xp", args=[event.pk]))
        event.refresh_from_db()
        self.assertTrue(event.voided)
        self.client.post(reverse("gm:adjust_hp", args=[self.character.pk]), {"delta": "-10"})
        self.character.refresh_from_db()
        self.assertEqual((self.character.current_hp, self.character.state), (0, Character.LAST_BREATH))
