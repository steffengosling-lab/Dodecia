import json
from io import StringIO
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from characters.models import Discovery
from core.models import PatchLog
from core.seeding import seed_all
from wiki.models import Entry, EntrySection
from world.models import Biome, Location


class ImportContentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_all()

    def patch(self, data, name="0001_test.json"):
        folder = Path(tempfile.mkdtemp())
        path = folder / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def run_cmd(self, *args):
        call_command("import_content", *map(str, args), verbosity=0, stdout=StringIO())

    def test_creates_entry_with_sections_hidden(self):
        path = self.patch({"wiki.Entry": [{
            "slug": "apothecarium", "title": "The Apothecarium", "kind": "location",
            "sections": [{"heading": "Shelves", "tier": 2, "body": "Jars."}],
        }]})
        self.run_cmd(path)
        entry = Entry.objects.get(slug="apothecarium")
        self.assertEqual(entry.sections.get().heading, "Shelves")
        self.assertEqual(Discovery.objects.count(), 0)

    def test_overwrites_but_leaves_omitted_fields(self):
        Entry.objects.create(slug="a", title="Old", teaser="Keep me", gm_notes="secret")
        self.run_cmd(self.patch({"wiki.Entry": [{"slug": "a", "title": "New"}]}))
        entry = Entry.objects.get(slug="a")
        self.assertEqual((entry.title, entry.teaser, entry.gm_notes), ("New", "Keep me", "secret"))

    def test_never_deletes(self):
        Entry.objects.create(slug="keep", title="Keep")
        e = Entry.objects.create(slug="b", title="B")
        EntrySection.objects.create(entry=e, heading="Old", body="x")
        self.run_cmd(self.patch({"wiki.Entry": [{"slug": "b", "sections": [{"heading": "New", "body": "y"}]}]}))
        self.assertTrue(Entry.objects.filter(slug="keep").exists())
        self.assertEqual(e.sections.count(), 2)

    def test_applies_once(self):
        path = self.patch({"wiki.Entry": [{"slug": "a", "title": "A"}]})
        self.run_cmd(path)
        Entry.objects.filter(slug="a").update(title="Edited in game")
        self.run_cmd(path)
        self.assertEqual(Entry.objects.get(slug="a").title, "Edited in game")
        self.assertEqual(PatchLog.objects.count(), 1)

    def test_bad_patch_rolls_back_everything(self):
        path = self.patch({"wiki.Entry": [{"slug": "good", "title": "Good"}],
                           "world.Location": [{"slug": "bad", "title": "Bad", "biome": "Nowhere"}]})
        with self.assertRaises(CommandError):
            self.run_cmd(path)
        self.assertFalse(Entry.objects.filter(slug="good").exists())
        self.assertEqual(PatchLog.objects.count(), 0)

    def test_refuses_models_that_are_not_world_content(self):
        with self.assertRaises(CommandError):
            self.run_cmd(self.patch({"characters.Discovery": [{"id": 1}]}))

    def test_unknown_field_is_an_error(self):
        with self.assertRaises(CommandError):
            self.run_cmd(self.patch({"wiki.Entry": [{"slug": "a", "titel": "typo"}]}))

    def test_location_links_biome_and_parent_by_name(self):
        biome = Biome.objects.first()
        self.run_cmd(self.patch({"world.Location": [
            {"slug": "town", "title": "Town", "biome": biome.name},
            {"slug": "inn", "title": "Inn", "biome": biome.name, "parent": "town"},
        ]}))
        inn = Location.objects.get(slug="inn")
        self.assertEqual(inn.parent.slug, "town")
        self.assertEqual(inn.kind, Entry.LOCATION)

    def test_pending_applies_only_unapplied_and_dry_run_changes_nothing(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "0001_a.json").write_text(json.dumps({"wiki.Entry": [{"slug": "a", "title": "A"}]}))
        with self.settings(BASE_DIR=folder.parent):
            (folder.parent / "content").mkdir(exist_ok=True)
            target = folder.parent / "content"
            for f in target.glob("*.json"):
                f.unlink()
            (target / "0001_a.json").write_text(json.dumps({"wiki.Entry": [{"slug": "a", "title": "A"}]}))
            self.run_cmd("--pending", "--dry-run")
            self.assertFalse(Entry.objects.filter(slug="a").exists())
            self.run_cmd("--pending")
            self.assertTrue(Entry.objects.filter(slug="a").exists())
            self.run_cmd("--pending")
            self.assertEqual(PatchLog.objects.count(), 1)


class SeedIfEmptyTests(TestCase):
    def test_if_empty_seeds_once_and_never_overwrites(self):
        from rules.models import Mastery
        call_command("seed", "--if-empty", stdout=StringIO())
        first = Mastery.objects.first()
        Mastery.objects.filter(pk=first.pk).update(name="Edited")
        call_command("seed", "--if-empty", stdout=StringIO())
        self.assertTrue(Mastery.objects.filter(name="Edited").exists())
