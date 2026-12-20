from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from characters.models import Discovery, Party
from characters.services import create_character
from core.seeding import seed_all
from wiki.models import Entry, EntrySection

User = get_user_model()
PW = "tide-and-silver-42"


class RevealTests(TestCase):
    def setUp(self):
        seed_all()
        self.gm = User.objects.create_user("gm", password=PW, is_staff=True)
        self.player = User.objects.create_user("ada", password=PW)
        self.character = create_character(self.player, "Brannoc")
        self.town = Entry.objects.create(slug="town", title="Town", kind="location")
        EntrySection.objects.create(entry=self.town, heading="Streets", body="A pub called [[pub]].")
        self.pub = Entry.objects.create(slug="pub", title="The Pub", kind="location", gm_notes="secret")

    def test_gm_page_lists_links_and_players_cannot_open_it(self):
        self.client.login(username="ada", password=PW)
        self.assertEqual(self.client.get(reverse("gm:wiki_entry", args=["town"])).status_code, 403)
        self.client.login(username="gm", password=PW)
        page = self.client.get(reverse("gm:wiki_entry", args=["town"]))
        self.assertContains(page, "The Pub")

    def test_reveal_makes_a_linked_entry_known_and_visible_to_players(self):
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("gm:reveal", args=[self.pub.pk]), {"level": "2", "back": "/gm/wiki/town/"})
        d = Discovery.objects.get(entry=self.pub)
        self.assertEqual((d.level, d.party), (Entry.KNOWN, Party.default()))
        self.client.login(username="ada", password=PW)
        self.assertEqual(self.client.get("/wiki/pub/").status_code, 200)
        self.assertNotContains(self.client.get("/wiki/pub/"), "secret")

    def test_rumour_is_separate_and_reveal_never_lowers_a_level(self):
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("gm:reveal", args=[self.pub.pk]), {"level": "1"})
        self.assertEqual(Discovery.objects.get(entry=self.pub).level, Entry.RUMOUR)
        self.client.post(reverse("gm:reveal", args=[self.pub.pk]), {"level": "2"})
        self.client.post(reverse("gm:reveal", args=[self.pub.pk]), {"level": "1"})
        self.assertEqual(Discovery.objects.get(entry=self.pub).level, Entry.KNOWN)

    def test_players_cannot_reveal_and_unrevealed_stays_hidden(self):
        self.client.login(username="ada", password=PW)
        self.assertEqual(self.client.post(reverse("gm:reveal", args=[self.pub.pk]), {"level": "2"}).status_code, 403)
        self.assertEqual(Discovery.objects.count(), 0)
        self.assertEqual(self.client.get("/wiki/pub/").status_code, 404)

    def test_gm_wiki_index_lists_entries_with_party_level(self):
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("gm:reveal", args=[self.pub.pk]), {"level": "2"})
        page = self.client.get(reverse("gm:wiki_index"))
        self.assertContains(page, "The Pub")
        self.assertContains(page, "Known")
