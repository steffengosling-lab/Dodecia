import json
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from characters.models import Discovery, Party
from characters.services import create_character, grant_discovery
from core.content import PatchError, apply_patch_data
from core.seeding import seed_all
from wiki.models import Entry
from world.graph import build_graph
from world.models import Biome, Location, LocationLink

User = get_user_model()
PW = "tide-and-silver-42"


def place(slug, title, biome, **kw):
    return Location.objects.create(slug=slug, title=title, biome=biome, **kw)


class GraphBase(TestCase):
    def setUp(self):
        seed_all()
        self.biome = Biome.objects.get(name="River")
        self.ford = place("ford", "The Ford", self.biome, map_x_cm=0, map_y_cm=0)
        self.mill = place("mill", "Old Mill", self.biome, map_x_cm=3, map_y_cm=4)
        self.cave = place("cave", "Secret Cave", self.biome)
        self.user = User.objects.create_user("ada", password=PW)
        self.character = create_character(self.user, "Brannoc")
        self.party = Party.default()

    def known(self, entry, level=Entry.KNOWN):
        grant_discovery(entry, level, party=self.party)


class LinkModelTests(GraphBase):
    def test_pair_is_stored_lower_id_first_and_only_once(self):
        link = LocationLink.objects.create(a=self.mill, b=self.ford)
        self.assertLess(link.a_id, link.b_id)
        dup = LocationLink(a=self.mill, b=self.ford)
        with self.assertRaises(ValidationError):
            dup.full_clean()

    def test_no_self_link(self):
        with self.assertRaises(ValidationError):
            LocationLink(a=self.ford, b=self.ford).full_clean()

    def test_distance_override_beats_the_map(self):
        link = LocationLink.objects.create(a=self.ford, b=self.mill)
        self.assertEqual(link.miles, self.ford.miles_to(self.mill))
        link.distance_miles = 12
        self.assertEqual(link.miles, 12.0)
        self.assertIsNone(LocationLink.objects.create(a=self.ford, b=self.cave).miles)


class PlayerGraphTests(GraphBase):
    def setUp(self):
        super().setUp()
        LocationLink.objects.create(a=self.ford, b=self.mill, label="north road")
        LocationLink.objects.create(a=self.ford, b=self.cave)
        self.client.login(username="ada", password=PW)

    def test_nothing_known_means_nothing_shown(self):
        page = self.client.get(reverse("map:index"))
        self.assertEqual(page.context["graph"]["nodes"], [])
        self.assertNotContains(page, "Secret Cave")

    def test_link_needs_both_ends_known(self):
        self.known(self.ford)
        graph = self.client.get(reverse("map:index")).context["graph"]
        self.assertEqual([n["slug"] for n in graph["nodes"]], ["ford"])
        self.assertEqual(graph["edges"], [])
        self.known(self.mill)
        graph = self.client.get(reverse("map:index")).context["graph"]
        self.assertEqual(len(graph["edges"]), 1)
        self.assertEqual(graph["edges"][0]["text"], f"north road · {self.ford.miles_to(self.mill):g} mi")

    def test_rumour_does_not_count_and_hidden_names_never_reach_the_page(self):
        self.known(self.ford)
        self.known(self.cave, Entry.RUMOUR)
        page = self.client.get(reverse("map:index"))
        self.assertEqual([n["slug"] for n in page.context["graph"]["nodes"]], ["ford"])
        self.assertNotContains(page, "Secret Cave")
        self.assertNotContains(page, "cave")

    def test_other_party_discoveries_do_not_show(self):
        other = Party.objects.create(name="Others")
        grant_discovery(self.ford, Entry.KNOWN, party=other)
        self.assertEqual(self.client.get(reverse("map:index")).context["graph"]["nodes"], [])

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("map:index")).status_code, 302)


class GmGraphTests(GraphBase):
    def setUp(self):
        super().setUp()
        User.objects.create_user("gm", password=PW, is_staff=True)
        LocationLink.objects.create(a=self.ford, b=self.cave)

    def test_staff_only(self):
        self.client.login(username="ada", password=PW)
        self.assertEqual(self.client.get(reverse("gm:map")).status_code, 403)

    def test_gm_sees_everything_with_hidden_marked(self):
        self.known(self.ford)
        self.client.login(username="gm", password=PW)
        graph = self.client.get(reverse("gm:map")).context["graph"]
        levels = {n["slug"]: n["level"] for n in graph["nodes"]}
        self.assertEqual(levels, {"ford": 2, "mill": 0, "cave": 0})
        self.assertTrue(graph["edges"][0]["hidden"])

    def test_move_party_can_return_to_the_map(self):
        self.client.login(username="gm", password=PW)
        reply = self.client.post(reverse("gm:move_party"), {"location": self.ford.pk, "back": reverse("gm:map")})
        self.assertRedirects(reply, reverse("gm:map"), fetch_redirect_response=False)
        self.character.refresh_from_db()
        self.assertEqual(self.character.location, self.ford)


class LinkPatchTests(GraphBase):
    def test_patch_creates_then_updates_a_link_in_either_order(self):
        apply_patch_data({"world.LocationLink": [{"a": "mill", "b": "ford", "label": "road", "distance_miles": "12"}]})
        link = LocationLink.objects.get()
        self.assertEqual((link.label, float(link.distance_miles)), ("road", 12.0))
        apply_patch_data({"world.LocationLink": [{"a": "ford", "b": "mill", "label": "ferry"}]})
        self.assertEqual(LocationLink.objects.count(), 1)
        self.assertEqual(LocationLink.objects.get().label, "ferry")
        self.assertEqual(float(LocationLink.objects.get().distance_miles), 12.0)  # left alone

    def test_patch_never_creates_a_discovery(self):
        apply_patch_data({"world.LocationLink": [{"a": "ford", "b": "mill"}]})
        self.assertFalse(Discovery.objects.exists())

    def test_patch_errors_are_clear(self):
        with self.assertRaises(PatchError):
            apply_patch_data({"world.LocationLink": [{"a": "ford", "b": "nowhere"}]})
        with self.assertRaises(PatchError):
            apply_patch_data({"world.LocationLink": [{"a": "ford", "b": "ford"}]})
