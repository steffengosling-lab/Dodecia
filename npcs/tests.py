import random

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from characters.models import Character, Discovery, Occupation, Party
from characters.services import create_character
from core.seeding import seed_all
from npcs.generator import DEFAULT_DC, generate_npc, passive_defences
from npcs.models import NPCProfile
from rules.models import Mastery
from wiki.models import Entry
from world.models import Biome, Location

User = get_user_model()
PW = "tide-and-silver-42"


class GeneratorTests(TestCase):
    def setUp(self):
        seed_all()

    def test_generates_an_npc_character_with_a_profile(self):
        npc = generate_npc(Occupation.objects.get(name="Blacksmith"), rng=random.Random(1))
        self.assertEqual(npc.kind, Character.NPC)
        self.assertEqual(npc.max_hp, 10)
        self.assertEqual(npc.npc.role, "Blacksmith")
        self.assertFalse(npc.npc.approved)
        self.assertTrue(npc.description)

    def test_tiers_never_exceed_expert_over_many_rolls(self):
        for seed in range(150):
            npc = generate_npc(rng=random.Random(seed))
            for cm in npc.masteries.select_related("tier"):
                self.assertLessEqual(cm.tier.order, 4, npc.name)
                self.assertGreater(cm.tier.order, 0)

    def test_unlisted_masteries_default_to_dc_6(self):
        npc = generate_npc(Occupation.objects.get(name="Blacksmith"), rng=random.Random(3))
        rows = passive_defences(npc)
        self.assertEqual(len(rows), Mastery.objects.count())
        for row in rows:
            if row["tier"] is None:
                self.assertEqual(row["dc"], DEFAULT_DC)
            else:
                self.assertEqual(row["dc"], row["tier"].passive_dc)

    def test_seniority_shifts_the_template(self):
        veteran = apprentice = None
        for seed in range(200):
            npc = generate_npc(Occupation.objects.get(name="Healer"), rng=random.Random(seed))
            level = npc.npc.seniority
            fa = npc.masteries.filter(mastery__slug="first_aid").first()
            if level == "Veteran":
                veteran = fa
            if level == "Apprentice":
                apprentice = fa
        self.assertEqual(veteran.tier.name, "Expert")       # Expert capped, no Master
        self.assertEqual(apprentice.tier.name, "Practiced")  # Expert shifted down two

    def test_veteran_cap_is_expert_even_for_expert_templates(self):
        for seed in range(100):
            npc = generate_npc(Occupation.objects.get(name="Captain"), rng=random.Random(seed))
            self.assertFalse(npc.masteries.filter(tier__name="Master").exists())

    def test_names_are_unique(self):
        names = {generate_npc(rng=random.Random(i)).name for i in range(60)}
        self.assertEqual(len(names), 60)
        self.assertEqual(Character.objects.count(), 60)

    def test_location_is_recorded(self):
        place = Location.objects.create(title="Test Town", biome=Biome.objects.get(name="Village"))
        npc = generate_npc(location=place, rng=random.Random(5))
        self.assertEqual(npc.location, place)
        self.assertIn("Test Town", npc.description)

    def test_same_seed_rolls_the_same_tiers(self):
        occupation = Occupation.objects.get(name="Scout")
        a = generate_npc(occupation, rng=random.Random(42))
        tiers_a = {cm.mastery.slug: cm.tier.name for cm in a.masteries.select_related("mastery", "tier")}
        seniority_a = a.npc.seniority
        a.delete()
        b = generate_npc(occupation, rng=random.Random(42))
        tiers_b = {cm.mastery.slug: cm.tier.name for cm in b.masteries.select_related("mastery", "tier")}
        self.assertEqual((tiers_a, seniority_a), (tiers_b, b.npc.seniority))


class NPCViewTests(TestCase):
    def setUp(self):
        seed_all()
        self.gm = User.objects.create_user("gm", password=PW, is_staff=True)
        self.player = User.objects.create_user("ada", password=PW)
        self.pc = create_character(self.player, "Brannoc")

    def test_players_cannot_reach_npc_pages(self):
        self.client.login(username="ada", password=PW)
        for name in ("npcs:list", "npcs:generate"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)

    def test_generate_via_form(self):
        self.client.login(username="gm", password=PW)
        smith = Occupation.objects.get(name="Blacksmith")
        response = self.client.post(reverse("npcs:generate"), {"occupation": smith.pk, "count": 3, "culture": "Common"})
        self.assertRedirects(response, reverse("npcs:list"))
        self.assertEqual(NPCProfile.objects.filter(role="Blacksmith").count(), 3)
        self.assertContains(self.client.get(reverse("npcs:list")), "Blacksmith")

    def test_generated_npcs_do_not_leak_into_party_or_discovery_lists(self):
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("npcs:generate"), {"count": 2, "culture": "Common"})
        self.client.get(reverse("npcs:list"))  # consumes the one-time "Generated ..." message
        self.assertNotContains(self.client.get(reverse("gm:dashboard")), NPCProfile.objects.first().character.name)
        self.assertNotContains(self.client.get(reverse("gm:discoveries")), NPCProfile.objects.first().character.name)
        self.assertEqual(Character.objects.filter(kind=Character.PC).count(), 1)

    def test_approve_creates_a_hidden_wiki_entry(self):
        npc = generate_npc(Occupation.objects.get(name="Cook"), rng=random.Random(9))
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("npcs:approve", args=[npc.npc.pk]))
        npc.npc.refresh_from_db()
        self.assertTrue(npc.npc.approved)
        entry = npc.npc.entry
        self.assertEqual(entry.kind, Entry.NPC)
        self.assertIn("DC 6", entry.gm_notes)
        # hidden from players until granted
        self.client.logout()
        self.client.login(username="ada", password=PW)
        self.assertEqual(self.client.get(reverse("wiki:detail", args=[entry.slug])).status_code, 404)
        Discovery.objects.create(entry=entry, party=Party.default(), level=2)
        page = self.client.get(reverse("wiki:detail", args=[entry.slug]))
        self.assertContains(page, npc.name)
        self.assertNotContains(page, "DC 6")  # GM notes stay private

    def test_approving_twice_makes_one_entry(self):
        npc = generate_npc(rng=random.Random(2))
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("npcs:approve", args=[npc.npc.pk]))
        self.client.post(reverse("npcs:approve", args=[npc.npc.pk]))
        self.assertEqual(Entry.objects.filter(kind=Entry.NPC).count(), 1)

    def test_edit_and_duplicate_name_check(self):
        a = generate_npc(rng=random.Random(1))
        b = generate_npc(rng=random.Random(2))
        self.client.login(username="gm", password=PW)
        data = {"name": "Old Marrow", "description": "Edited.", "role": "Cook", "faction": "Guild", "disposition": "wary",
                "speciality": "stews", "quirk": "None.", "seniority": "Veteran", "home_location": ""}
        self.client.post(reverse("npcs:detail", args=[a.npc.pk]), data)
        a.refresh_from_db()
        self.assertEqual((a.name, a.npc.faction, a.npc.disposition), ("Old Marrow", "Guild", "wary"))
        data["name"] = b.name
        response = self.client.post(reverse("npcs:detail", args=[a.npc.pk]), data)
        self.assertEqual(response.status_code, 200)
        a.refresh_from_db()
        self.assertEqual(a.name, "Old Marrow")

    def test_discard_removes_npc_and_entry(self):
        npc = generate_npc(rng=random.Random(4))
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("npcs:approve", args=[npc.npc.pk]))
        self.client.post(reverse("npcs:discard", args=[npc.npc.pk]))
        self.assertFalse(Character.objects.filter(pk=npc.pk).exists())
        self.assertFalse(Entry.objects.filter(kind=Entry.NPC).exists())
