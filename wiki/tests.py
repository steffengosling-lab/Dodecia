from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from characters.models import Discovery, Party
from characters.services import create_character
from core.seeding import seed_all
from wiki.models import Entry, EntrySection

User = get_user_model()
PW = "tide-and-silver-42"


class DiscoveryVisibilityTests(TestCase):
    def setUp(self):
        seed_all()
        self.party = Party.default()
        self.user = User.objects.create_user("ada", password=PW)
        self.character = create_character(self.user, "Brannoc")
        self.entry = Entry.objects.create(title="Hollow Keep", kind="lore", teaser="An old ruin.")
        EntrySection.objects.create(entry=self.entry, tier=2, heading="Known", body="Seen from the road.")
        EntrySection.objects.create(entry=self.entry, tier=3, heading="Studied", body="Secret cellar under the chapel.")
        self.client.login(username="ada", password=PW)

    def grant(self, level, **who):
        return Discovery.objects.create(entry=self.entry, level=level, **who)

    def test_undiscovered_entry_is_a_404_and_absent_everywhere(self):
        self.assertEqual(self.client.get(reverse("wiki:detail", args=[self.entry.slug])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("wiki:list")), "Hollow Keep")
        self.assertNotContains(self.client.get(reverse("wiki:list") + "?q=Hollow"), "Hollow Keep")

    def test_rumour_shows_teaser_only(self):
        self.grant(1, party=self.party)
        page = self.client.get(reverse("wiki:detail", args=[self.entry.slug]))
        self.assertContains(page, "An old ruin.")
        self.assertNotContains(page, "Seen from the road.")
        self.assertNotContains(page, "Secret cellar")

    def test_known_hides_studied_sections(self):
        self.grant(2, party=self.party)
        page = self.client.get(reverse("wiki:detail", args=[self.entry.slug]))
        self.assertContains(page, "Seen from the road.")
        self.assertNotContains(page, "Secret cellar")
        self.assertContains(page, "redaction-bar")

    def test_studied_shows_everything_but_gm_notes(self):
        self.entry.gm_notes = "GM ONLY SECRET"
        self.entry.save()
        self.grant(3, party=self.party)
        page = self.client.get(reverse("wiki:detail", args=[self.entry.slug]))
        self.assertContains(page, "Secret cellar")
        self.assertNotContains(page, "GM ONLY SECRET")

    def test_search_cannot_probe_hidden_section_text(self):
        self.grant(2, party=self.party)
        response = self.client.get(reverse("wiki:list") + "?q=cellar")
        self.assertNotContains(response, "Hollow Keep")

    def test_party_knowledge_is_shared_with_a_stand_in(self):
        self.grant(2, party=self.party)
        stand_in_user = User.objects.create_user("bob", password=PW)
        create_character(stand_in_user, "Mara")
        self.client.logout()
        self.client.login(username="bob", password=PW)
        self.assertEqual(self.client.get(reverse("wiki:detail", args=[self.entry.slug])).status_code, 200)

    def test_bespoke_knowledge_is_private_to_one_character(self):
        self.grant(3, character=self.character)
        self.assertEqual(self.client.get(reverse("wiki:detail", args=[self.entry.slug])).status_code, 200)
        other = User.objects.create_user("bob", password=PW)
        create_character(other, "Mara")
        self.client.logout()
        self.client.login(username="bob", password=PW)
        self.assertEqual(self.client.get(reverse("wiki:detail", args=[self.entry.slug])).status_code, 404)

    def test_visibility_is_the_highest_of_party_and_personal_levels(self):
        self.grant(1, party=self.party)
        self.grant(3, character=self.character)
        page = self.client.get(reverse("wiki:detail", args=[self.entry.slug]))
        self.assertContains(page, "Secret cellar")

    def test_links_to_undiscovered_entries_are_redacted(self):
        other = Entry.objects.create(title="Hidden Vault", kind="lore")
        EntrySection.objects.create(entry=self.entry, tier=2, body=f"Beware the [[{other.slug}]] nearby.")
        self.grant(2, party=self.party)
        page = self.client.get(reverse("wiki:detail", args=[self.entry.slug]))
        self.assertNotContains(page, "Hidden Vault")
        self.assertNotContains(page, other.slug)
        self.assertContains(page, "redacted")

    def test_people_page_lists_only_discovered_npcs(self):
        dave = Entry.objects.create(title="Dave the Barkeeper", kind="npc", teaser="Runs the Gilded Pint.")
        Entry.objects.create(title="Hidden Spy", kind="npc", teaser="Nobody knows him.")
        Discovery.objects.create(entry=dave, level=2, party=self.party, source="Met at the inn")
        self.grant(2, party=self.party)  # a non-NPC entry must not appear as a person
        page = self.client.get(reverse("people:index"))
        self.assertContains(page, "Dave the Barkeeper")
        self.assertContains(page, "Runs the Gilded Pint.")
        self.assertContains(page, "Met at the inn")
        self.assertNotContains(page, "Hidden Spy")
        self.assertNotContains(page, 'href="/wiki/hollow-keep/"><strong>')

    def test_people_page_keeps_a_short_recent_recap(self):
        self.grant(2, party=self.party)
        self.assertContains(self.client.get(reverse("people:index")), "Recently learned")

    def test_anonymous_users_are_sent_to_login(self):
        self.client.logout()
        response = self.client.get(reverse("wiki:list"))
        self.assertEqual(response.status_code, 302)
