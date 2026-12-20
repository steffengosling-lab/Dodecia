import json
import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from characters.models import Discovery, Party
from characters.services import create_character
from core.seeding import seed_all
from wiki.models import Entry, EntrySection, Quest, QuestNote

User = get_user_model()
PW = "tide-and-silver-42"


class QuestBoardTests(TestCase):
    def setUp(self):
        seed_all()
        self.party = Party.default()
        self.user = User.objects.create_user("ada", password=PW)
        self.character = create_character(self.user, "Brannoc")
        self.barkeeper = Entry.objects.create(title="Dave the Barkeeper", kind="npc")
        self.quest = Quest.objects.create(
            title="Rats in the Cellar", quest_type="bounty", aim="Clear the cellar.", reward="20 silver",
            provider=self.barkeeper, teaser="Dave has a problem.",
        )
        EntrySection.objects.create(entry=self.quest, tier=2, heading="Details", body="Seven rats, maybe more.")
        self.client.login(username="ada", password=PW)

    def reveal(self, entry, level):
        Discovery.objects.create(entry=entry, level=level, party=self.party)

    def test_unrevealed_quest_is_hidden_everywhere(self):
        self.assertNotContains(self.client.get(reverse("quests:board")), "Rats in the Cellar")
        self.assertEqual(self.client.get(reverse("quests:detail", args=[self.quest.slug])).status_code, 404)

    def test_quest_is_kind_quest_and_rumour_shows_title_and_teaser_only(self):
        self.assertEqual(self.quest.kind, Entry.QUEST)
        self.reveal(self.quest, 1)
        board = self.client.get(reverse("quests:board"))
        self.assertContains(board, "Rats in the Cellar")
        self.assertContains(board, "Dave has a problem.")
        for secret in ("Clear the cellar.", "20 silver"):
            self.assertNotContains(board, secret)
            self.assertNotContains(self.client.get(reverse("quests:detail", args=[self.quest.slug])), secret)

    def test_known_quest_shows_details_but_hides_an_undiscovered_provider(self):
        self.reveal(self.quest, 2)
        page = self.client.get(reverse("quests:detail", args=[self.quest.slug]))
        self.assertContains(page, "Clear the cellar.")
        self.assertContains(page, "20 silver")
        self.assertContains(page, "Seven rats")
        self.assertNotContains(page, "Dave the Barkeeper")
        self.reveal(self.barkeeper, 2)
        self.assertContains(self.client.get(reverse("quests:detail", args=[self.quest.slug])), "Dave the Barkeeper")

    def test_notes_are_private_to_the_character(self):
        self.reveal(self.quest, 2)
        self.client.post(reverse("quests:note", args=[self.quest.slug]), {"text": "Ask about the cat."})
        self.assertEqual(QuestNote.objects.get().text, "Ask about the cat.")
        other = User.objects.create_user("bo", password=PW)
        create_character(other, "Other")
        self.client.login(username="bo", password=PW)
        page = self.client.get(reverse("quests:detail", args=[self.quest.slug]))
        self.assertNotContains(page, "Ask about the cat.")

    def test_board_groups_by_status(self):
        self.reveal(self.quest, 2)
        self.quest.status = Quest.ACTIVE
        self.quest.save()
        self.assertContains(self.client.get(reverse("quests:board")), "<h2>Active</h2>")

    def test_a_patch_can_create_a_quest_linked_to_its_provider(self):
        path = Path(tempfile.mkdtemp()) / "0001_q.json"
        path.write_text(json.dumps({"wiki.Quest": [{
            "slug": "wolf-hunt", "title": "Wolf Hunt", "quest_type": "bounty", "provider": "dave-the-barkeeper",
            "aim": "Kill the wolf.", "sections": [{"heading": "Where", "body": "North road."}],
        }]}))
        call_command("import_content", str(path), stdout=StringIO())
        wolf = Quest.objects.get(slug="wolf-hunt")
        self.assertEqual((wolf.provider, wolf.kind, wolf.sections.count()), (self.barkeeper, "quest", 1))
        self.assertEqual(Discovery.objects.count(), 0)
