from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from characters.models import Character, Occupation
from characters.services import create_character
from core.seeding import seed_all
from rules.models import Mastery, Tier

User = get_user_model()


def form_data(name="Brannoc", occupation=None, **overrides):
    data = {"name": name, "description": "A test character.", "occupation": occupation.pk if occupation else ""}
    beginner = Tier.objects.get(name="Beginner")
    for m in Mastery.objects.all():
        data[f"tier_{m.slug}"] = beginner.pk
    data.update(overrides)
    return data


class RegistrationTests(TestCase):
    def setUp(self):
        seed_all()

    def post(self, **char):
        data = {"username": "ada", "password1": "tide-and-silver-42", "password2": "tide-and-silver-42"}
        data.update(form_data(**char))
        return self.client.post(reverse("accounts:register"), data)

    def test_registration_creates_account_and_character(self):
        hunter = Occupation.objects.get(name="Hunter")
        overrides = {f"tier_{om.mastery.slug}": om.tier_id for om in hunter.masteries.all()}
        response = self.post(name="Brannoc", occupation=hunter, **overrides)
        self.assertRedirects(response, reverse("characters:detail"))
        character = Character.objects.get(name="Brannoc")
        self.assertEqual(character.profile.owner.username, "ada")
        self.assertEqual(character.masteries.count(), Mastery.objects.count())
        self.assertEqual(character.max_hp, 10)

    def test_over_budget_is_rejected(self):
        expert = Tier.objects.get(name="Expert").pk
        response = self.post(tier_lore=expert, tier_cooking=expert, tier_ranged=expert)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Character.objects.exists())
        self.assertFalse(User.objects.filter(username="ada").exists())

    def test_master_is_not_selectable(self):
        master = Tier.objects.get(name="Master").pk
        response = self.post(tier_lore=master)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Character.objects.exists())

    def test_duplicate_character_name_rejected_case_insensitively(self):
        self.post(name="Brannoc")
        self.client.logout()
        data = {"username": "bob", "password1": "tide-and-silver-42", "password2": "tide-and-silver-42"}
        data.update(form_data(name="brannoc"))
        response = self.client.post(reverse("accounts:register"), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Character.objects.count(), 1)


class LoginTests(TestCase):
    def setUp(self):
        seed_all()
        self.user = User.objects.create_user("ada", password="tide-and-silver-42")
        self.first = create_character(self.user, "Brannoc")
        self.second = create_character(self.user, "Sela")

    def test_login_with_username(self):
        self.assertTrue(self.client.login(username="ada", password="tide-and-silver-42"))

    def test_login_with_character_name_starts_that_character(self):
        response = self.client.post(reverse("accounts:login"), {"username": "sela", "password": "tide-and-silver-42"})
        self.assertRedirects(response, reverse("characters:detail"), fetch_redirect_response=False)
        page = self.client.get(reverse("characters:detail"))
        self.assertContains(page, "<h1>Sela</h1>", html=True)

    def test_wrong_password_fails(self):
        response = self.client.post(reverse("accounts:login"), {"username": "Sela", "password": "nope"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_switching_characters_and_ownership(self):
        self.client.login(username="ada", password="tide-and-silver-42")
        self.client.post(reverse("accounts:switch", args=[self.second.pk]))
        self.assertContains(self.client.get(reverse("characters:detail")), "<h1>Sela</h1>", html=True)
        other = User.objects.create_user("bob", password="tide-and-silver-42")
        stranger = create_character(other, "Mara")
        response = self.client.post(reverse("accounts:switch", args=[stranger.pk]))
        self.assertEqual(response.status_code, 404)

    def test_my_character_tab_on_every_page(self):
        self.client.login(username="ada", password="tide-and-silver-42")
        for name in ("wiki:list", "journal:index"):
            self.assertContains(self.client.get(reverse(name)), "My Character")

    def test_custom_css_is_the_default_stylesheet(self):
        self.client.login(username="ada", password="tide-and-silver-42")
        self.assertContains(self.client.get(reverse("wiki:list")), "css/custom.css")
