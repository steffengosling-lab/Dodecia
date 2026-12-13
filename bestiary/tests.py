import random

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from bestiary.models import MonsterSpawn, MonsterType
from bestiary.services import infection_by_zone, roll_encounter
from characters.models import Discovery, Party
from characters.services import create_character
from core.seeding import seed_all
from rules import services
from world.models import Biome

User = get_user_model()
PW = "tide-and-silver-42"


class MonsterTests(TestCase):
    def setUp(self):
        seed_all()

    def test_attack_value_is_base_plus_tier_bonus(self):
        wolf = MonsterType.objects.get(title="Wolf")
        self.assertEqual(wolf.attack_value, 7 + 1)
        bear = MonsterType.objects.get(title="Cave Bear")
        self.assertEqual(bear.attack_value, 9 + 4)

    def test_monster_damage_uses_the_player_defence_roll(self):
        bear = MonsterType.objects.get(title="Cave Bear")
        self.assertEqual(services.monster_damage(bear.attack_value, 9, bear.damage_modifier), 8)
        self.assertEqual(services.monster_damage(bear.attack_value, 9, bear.damage_modifier, armour_bonus=3), 5)

    def test_infection_by_zone_matches_the_srd_formula(self):
        swamp = Biome.objects.get(name="Swamp")
        lurker = MonsterType.objects.get(title="Bog Lurker")  # Pierce 15, foul +10
        chances = infection_by_zone(lurker, swamp)
        self.assertEqual(chances["legs"], 40 + 10 + 15 + 10)
        self.assertEqual(chances["head"], 40 + 0 + 15 + 10)

    def test_monsters_are_entries_and_seeding_is_idempotent(self):
        count = MonsterType.objects.count()
        seed_all()
        self.assertEqual(MonsterType.objects.count(), count)
        self.assertTrue(all(m.kind == "monster" for m in MonsterType.objects.all()))

    def test_seeding_does_not_overwrite_gm_edits(self):
        wolf = MonsterType.objects.get(title="Wolf")
        wolf.hp = 99
        wolf.save()
        seed_all()
        self.assertEqual(MonsterType.objects.get(title="Wolf").hp, 99)


class EncounterTests(TestCase):
    def setUp(self):
        seed_all()

    def test_roll_comes_from_the_biomes_spawn_table(self):
        swamp = Biome.objects.get(name="Swamp")
        allowed = set(MonsterSpawn.objects.filter(biome=swamp).values_list("monster__title", flat=True))
        for seed in range(50):
            result = roll_encounter(swamp, rng=random.Random(seed))
            self.assertIn(result.monster.title, allowed)

    def test_group_size_stays_within_range(self):
        swamp = Biome.objects.get(name="Swamp")
        for seed in range(80):
            result = roll_encounter(swamp, rng=random.Random(seed))
            spawn = MonsterSpawn.objects.get(biome=swamp, monster=result.monster)
            self.assertTrue(spawn.group_min <= result.count <= spawn.group_max)

    def test_max_danger_filters_the_table(self):
        forest = Biome.objects.get(name="Forest")
        for seed in range(80):
            result = roll_encounter(forest, max_danger=2, rng=random.Random(seed))
            self.assertLessEqual(result.monster.danger_rating, 2)

    def test_weights_shape_the_results(self):
        forest = Biome.objects.get(name="Forest")
        titles = [roll_encounter(forest, rng=random.Random(i)).monster.title for i in range(400)]
        self.assertGreater(titles.count("Wolf"), titles.count("Cave Bear") * 2)

    def test_biome_without_spawns_returns_none(self):
        self.assertIsNone(roll_encounter(Biome.objects.get(name="City")))
        self.assertIsNone(roll_encounter(Biome.objects.get(name="Forest"), max_danger=1))


class BestiaryViewTests(TestCase):
    def setUp(self):
        seed_all()
        self.gm = User.objects.create_user("gm", password=PW, is_staff=True)
        self.player = User.objects.create_user("ada", password=PW)
        create_character(self.player, "Brannoc")

    def test_gm_only(self):
        self.client.login(username="ada", password=PW)
        self.assertEqual(self.client.get(reverse("bestiary:list")).status_code, 403)
        self.assertEqual(self.client.post(reverse("bestiary:encounter"), {"biome": 1}).status_code, 403)

    def test_gm_rolls_an_encounter_and_sees_infection_risk(self):
        swamp = Biome.objects.get(name="Swamp")
        self.client.login(username="gm", password=PW)
        page = self.client.post(reverse("bestiary:encounter"), {"biome": swamp.pk, "max_danger": ""})
        self.assertContains(page, "Attack Value")
        self.assertContains(page, "Infection chance")
        self.assertContains(self.client.get(reverse("bestiary:list")), "Cave Bear")

    def test_empty_biome_message(self):
        city = Biome.objects.get(name="City")
        self.client.login(username="gm", password=PW)
        self.assertContains(self.client.post(reverse("bestiary:encounter"), {"biome": city.pk, "max_danger": ""}), "Nothing spawns")

    def test_biome_page_lists_creatures(self):
        self.client.login(username="gm", password=PW)
        self.assertContains(self.client.get(reverse("gm:biomes")), "Bog Lurker")

    def test_player_wiki_gates_monster_stats_by_discovery_level(self):
        bear = MonsterType.objects.get(title="Cave Bear")
        party = Party.default()
        self.client.login(username="ada", password=PW)
        self.assertEqual(self.client.get(reverse("wiki:detail", args=[bear.slug])).status_code, 404)
        disc = Discovery.objects.create(entry=bear, party=party, level=1)
        page = self.client.get(reverse("wiki:detail", args=[bear.slug]))
        self.assertNotContains(page, "Danger")
        self.assertNotContains(page, "Attack Value")
        disc.level = 2
        disc.save()
        page = self.client.get(reverse("wiki:detail", args=[bear.slug]))
        self.assertContains(page, "Danger")
        self.assertContains(page, "Mountain")
        self.assertNotContains(page, "Attack Value")
        self.assertNotContains(page, bear.weakness)
        disc.level = 3
        disc.save()
        page = self.client.get(reverse("wiki:detail", args=[bear.slug]))
        self.assertContains(page, "Attack Value")
        self.assertContains(page, bear.weakness)
