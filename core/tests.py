import re
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from characters.models import Character
from characters.services import create_character
from core.seeding import seed_all
from core.theme import theme_file_exists
from scenes.services import close_scene, create_scene
from world.models import Biome, Location

User = get_user_model()
PW = "tide-and-silver-42"
THEME_DIR = Path(__file__).resolve().parent.parent / "static" / "css" / "themes"


def luminance(hex_colour):
    hex_colour = hex_colour.lstrip("#")
    channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


class ThemeFileTests(TestCase):
    def setUp(self):
        seed_all()

    def test_every_seeded_biome_has_a_theme_file(self):
        for biome in Biome.objects.all():
            self.assertTrue(theme_file_exists(biome.theme_slug), biome.name)

    def test_every_theme_file_is_scoped_and_only_sets_variables(self):
        for css in THEME_DIR.glob("*.css"):
            text = css.read_text()
            self.assertIn(f':root[data-biome="{css.stem}"]', text, css.name)
            body = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
            self.assertNotRegex(body, r"\n\s*(body|\.page|a|h1)\s*\{", css.name)
            self.assertIn("--atmosphere", body, css.name)

    def test_theme_palettes_stay_readable_against_their_measured_worst_case_background(self):
        """Re-run tools/measure_theme_contrast.py --write after changing an atmosphere."""
        for css in THEME_DIR.glob("*.css"):
            text = css.read_text()
            worst = re.search(r"worst-case background: (#[0-9a-fA-F]{6})", text).group(1)
            palette = dict(re.findall(r"--(text|muted|silver):\s*(#[0-9a-fA-F]{6});", text))
            for name in ("text", "muted", "silver"):
                self.assertGreaterEqual(contrast(palette[name], worst), 4.5, f"{css.stem} {name}")

    def test_unsafe_theme_names_are_rejected(self):
        for slug in ("../custom", "forest/../../x", "", "Forest", "no-such-theme"):
            self.assertFalse(theme_file_exists(slug), slug)

    def test_default_stylesheet_has_the_atmosphere_hooks(self):
        css = (THEME_DIR.parent / "custom.css").read_text()
        self.assertIn("--atmosphere", css)
        self.assertIn("body::before", css)


class ThemeResolutionTests(TestCase):
    def setUp(self):
        seed_all()
        self.user = User.objects.create_user("ada", password=PW)
        self.char = create_character(self.user, "Brannoc")
        self.swamp = Biome.objects.get(name="Swamp")
        self.forest = Biome.objects.get(name="Forest")
        self.client.login(username="ada", password=PW)

    def page(self, name="wiki:list"):
        return self.client.get(reverse(name))

    def test_no_location_means_the_default_look(self):
        response = self.page()
        self.assertNotContains(response, "data-biome")
        self.assertNotContains(response, "css/themes/")
        self.assertContains(response, "css/custom.css")

    def test_character_location_sets_the_biome_theme(self):
        hollow = Location.objects.create(title="Hollow Fen", biome=self.swamp)
        self.char.location = hollow
        self.char.save()
        response = self.page()
        self.assertContains(response, 'data-biome="swamp"')
        self.assertContains(response, "css/themes/swamp.css")

    def test_theme_loads_after_the_base_stylesheet(self):
        self.char.location = Location.objects.create(title="Hollow Fen", biome=self.swamp)
        self.char.save()
        html = self.page().content.decode()
        self.assertLess(html.index("css/custom.css"), html.index("css/themes/swamp.css"))

    def test_open_scene_overrides_location(self):
        self.char.location = Location.objects.create(title="Hollow Fen", biome=self.swamp)
        self.char.save()
        create_scene("Into the trees", "exploration", [self.char], biome=self.forest)
        self.assertContains(self.page(), 'data-biome="forest"')

    def test_scene_location_biome_is_used_and_moves_the_party_there(self):
        keep = Location.objects.create(title="Old Keep", biome=Biome.objects.get(name="Ruins"))
        create_scene("At the keep", "exploration", [self.char], location=keep)
        self.char.refresh_from_db()
        self.assertEqual(self.char.location, keep)
        self.assertContains(self.page(), 'data-biome="ruins"')

    def test_closed_scene_no_longer_overrides(self):
        self.char.location = Location.objects.create(title="Hollow Fen", biome=self.swamp)
        self.char.save()
        scene = create_scene("Into the trees", "exploration", [self.char], biome=self.forest)
        close_scene(scene)
        self.assertContains(self.page(), 'data-biome="swamp"')

    def test_other_players_scenes_do_not_change_my_theme(self):
        other = create_character(User.objects.create_user("bob", password=PW), "Mara")
        create_scene("Elsewhere", "exploration", [other], biome=self.forest)
        self.assertNotContains(self.page(), "data-biome")

    def test_biome_theme_field_overrides_the_name(self):
        self.swamp.theme = "forest"
        self.swamp.save()
        self.char.location = Location.objects.create(title="Hollow Fen", biome=self.swamp)
        self.char.save()
        self.assertContains(self.page(), 'data-biome="forest"')

    def test_biome_without_a_theme_file_falls_back_to_default(self):
        odd = Biome.objects.create(name="Glasslands", infection_rating=5)
        self.char.location = Location.objects.create(title="The Shards", biome=odd)
        self.char.save()
        self.assertNotContains(self.page(), "data-biome")

    def test_place_label_shows_the_biome_name_only(self):
        self.char.location = Location.objects.create(title="Secret Hideout", biome=self.swamp)
        self.char.save()
        response = self.page()
        self.assertContains(response, 'class="place"')
        self.assertNotContains(response, "Secret Hideout")  # a location name could spoil a discovery

    def test_login_page_is_always_the_default_look(self):
        self.client.logout()
        self.assertNotContains(self.client.get(reverse("accounts:login")), "data-biome")


class GMThemeTests(TestCase):
    def setUp(self):
        seed_all()
        self.gm = User.objects.create_user("gm", password=PW, is_staff=True)
        self.player = User.objects.create_user("ada", password=PW)
        self.char = create_character(self.player, "Brannoc")

    def test_gm_only(self):
        self.client.login(username="ada", password=PW)
        self.assertEqual(self.client.get(reverse("gm:themes")).status_code, 403)
        self.assertEqual(self.client.post(reverse("gm:themes"), {"theme": "swamp"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("gm:move_party"), {"location": 1}).status_code, 403)

    def test_preview_applies_only_to_the_gm_and_can_be_cleared(self):
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("gm:themes"), {"theme": "dungeon"})
        self.assertContains(self.client.get(reverse("gm:dashboard")), 'data-biome="dungeon"')
        self.client.post(reverse("gm:themes"), {"theme": ""})
        self.assertNotContains(self.client.get(reverse("gm:dashboard")), "data-biome")
        # players never see the GM's preview
        self.client.logout()
        self.client.login(username="ada", password=PW)
        self.assertNotContains(self.client.get(reverse("wiki:list")), "data-biome")

    def test_invalid_preview_names_are_ignored(self):
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("gm:themes"), {"theme": "../../etc/passwd"})
        self.assertNotContains(self.client.get(reverse("gm:dashboard")), "data-biome")

    def test_player_cannot_set_a_preview_by_session_tampering_through_the_ui(self):
        self.client.login(username="ada", password=PW)
        session = self.client.session
        session["theme_preview"] = "dungeon"
        session.save()
        self.assertNotContains(self.client.get(reverse("wiki:list")), "data-biome")

    def test_gm_without_a_character_sees_the_newest_open_scene(self):
        create_scene("Bog trouble", "combat", [self.char], biome=Biome.objects.get(name="Swamp"))
        self.client.login(username="gm", password=PW)
        self.assertContains(self.client.get(reverse("gm:dashboard")), 'data-biome="swamp"')

    def test_gm_can_move_the_party_and_players_see_the_new_biome(self):
        place = Location.objects.create(title="Hollow Fen", biome=Biome.objects.get(name="Swamp"))
        self.client.login(username="gm", password=PW)
        self.client.post(reverse("gm:move_party"), {"location": place.pk})
        self.char.refresh_from_db()
        self.assertEqual(self.char.location, place)
        self.client.logout()
        self.client.login(username="ada", password=PW)
        self.assertContains(self.client.get(reverse("characters:detail")), 'data-biome="swamp"')

    def test_themes_page_lists_every_biome(self):
        self.client.login(username="gm", password=PW)
        page = self.client.get(reverse("gm:themes"))
        for biome in Biome.objects.all():
            self.assertContains(page, biome.name)
        self.assertNotContains(page, "no theme file")
