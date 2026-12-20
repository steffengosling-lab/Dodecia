import random

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from bestiary.models import MonsterSpawn, MonsterType
from characters.models import CharacterStatus, Discovery, Item, Party
from characters.services import create_character
from core.seeding import seed_all
from rules.models import DamageType, Mastery, StatusDefinition, Tier
from wiki.models import Entry
from world.models import Biome, Location

User = get_user_model()
PW = "tide-and-silver-42"


class TableTests(TestCase):
    def setUp(self):
        seed_all()
        self.gm = User.objects.create_user("gm", password=PW, is_staff=True)
        self.player = User.objects.create_user("ada", password=PW)
        self.character = create_character(self.player, "Brannoc")
        self.biome = Biome.objects.get(name="River")
        self.place = Location.objects.create(slug="ford", title="The Ford", biome=self.biome)
        self.character.location = self.place
        self.character.save()

    def test_staff_only(self):
        self.client.login(username="ada", password=PW)
        self.assertEqual(self.client.get(reverse("gm:table")).status_code, 403)
        self.assertEqual(self.client.post(reverse("gm:give_item", args=[self.character.pk]), {"name": "x"}).status_code, 403)

    def test_shows_location_biome_and_figures(self):
        self.client.login(username="gm", password=PW)
        page = self.client.get(reverse("gm:table"))
        self.assertContains(page, "The Ford")
        self.assertContains(page, f"{self.biome.infection_rating}%")
        self.assertContains(page, "Brannoc")

    def test_location_override_shows_in_figures(self):
        self.place.infection_override = 77
        self.place.save()
        self.client.login(username="gm", password=PW)
        self.assertContains(self.client.get(reverse("gm:table")), "77%")

    def test_gm_gives_item_unequipped_and_returns_to_table(self):
        self.client.login(username="gm", password=PW)
        mastery = Mastery.objects.first()
        reply = self.client.post(reverse("gm:give_item", args=[self.character.pk]), {
            "name": "Dagger", "kind": "weapon", "mastery": mastery.pk, "damage_modifier": 0, "refinement": 1,
            "guard_bonus": 0, "back": "/gm/table/?entry=x",
        })
        self.assertRedirects(reply, "/gm/table/?entry=x", fetch_redirect_response=False)
        item = Item.objects.get(character=self.character)
        self.assertFalse(item.equipped)
        self.assertEqual(item.display_name, "Dagger +1")

    def test_invalid_item_is_refused(self):
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("gm:give_item", args=[self.character.pk]), {"name": "Cap", "kind": "armour", "guard_bonus": 1})
        self.assertFalse(Item.objects.exists())  # armour needs a zone

    def test_back_never_leaves_the_gm_pages(self):
        self.client.login(username="gm", password=PW)
        definition = StatusDefinition.objects.first()
        reply = self.client.post(reverse("gm:add_status", args=[self.character.pk]), {"definition": definition.pk, "back": "https://evil.example/"})
        self.assertRedirects(reply, reverse("gm:dashboard"), fetch_redirect_response=False)
        self.assertTrue(CharacterStatus.objects.filter(character=self.character).exists())

    def test_encounter_roll_uses_the_biome_spawns(self):
        monster = MonsterType.objects.create(
            slug="eel", title="Giant Eel", attack_tier=Tier.objects.first(), damage_type=DamageType.objects.first())
        MonsterSpawn.objects.create(biome=self.biome, monster=monster, group_min=2, group_max=2)
        self.client.login(username="gm", password=PW)
        page = self.client.post(reverse("gm:table"), {"max_danger": ""})
        self.assertContains(page, "2 × Giant Eel")

    def test_empty_spawn_table_says_so(self):
        self.client.login(username="gm", password=PW)
        self.assertContains(self.client.post(reverse("gm:table"), {}), "Nothing spawns")

    def test_hidden_entries_are_marked_hidden_and_reveal_returns_to_table(self):
        Entry.objects.create(slug="cave", title="Secret Cave", kind="location")
        self.client.login(username="gm", password=PW)
        page = self.client.get(reverse("gm:table") + "?entry=cave")
        self.assertContains(page, "<strong>hidden</strong>")
        entry = Entry.objects.get(slug="cave")
        reply = self.client.post(reverse("gm:reveal", args=[entry.pk]), {"level": "2", "back": "/gm/table/?entry=cave"})
        self.assertRedirects(reply, "/gm/table/?entry=cave", fetch_redirect_response=False)
        self.assertTrue(Discovery.objects.filter(entry=entry, party=Party.default()).exists())
