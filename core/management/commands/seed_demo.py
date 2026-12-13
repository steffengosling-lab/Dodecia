"""Development helper: a GM, a player and three placeholder wiki entries so the
discovery rules can be seen working. Refuses to run when DEBUG is off."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from characters.models import Discovery, Occupation, Party
from characters.services import create_character
from core.seeding import seed_all
from rules.models import Tier
from wiki.models import Entry, EntrySection


class Command(BaseCommand):
    help = "Create demo users and placeholder wiki content (development only)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DJANGO_DEBUG=1.")
        seed_all()
        User = get_user_model()
        gm, _ = User.objects.get_or_create(username="gm", defaults=dict(is_staff=True, is_superuser=True))
        gm.set_password("gm-dev-only")
        gm.save()
        player, created = User.objects.get_or_create(username="player")
        player.set_password("player-dev-only")
        player.save()
        if created:
            hunter = Occupation.objects.get(name="Hunter")
            spread = {om.mastery.slug: om.tier for om in hunter.masteries.select_related("mastery", "tier")}
            create_character(player, "Demo Wanderer", "A placeholder character.", hunter, spread)

        party = Party.default()
        known = Entry.objects.get_or_create(
            title="Placeholder: A Known Place", defaults=dict(kind="lore", teaser="The party has been here.")
        )[0]
        EntrySection.objects.get_or_create(entry=known, tier=2, heading="What the party knows", defaults=dict(body="Visible at Known level."))
        EntrySection.objects.get_or_create(entry=known, tier=3, heading="What only study reveals", defaults=dict(body="Visible at Studied level only."))
        rumour = Entry.objects.get_or_create(
            title="Placeholder: A Rumour", defaults=dict(kind="lore", teaser="Someone mentioned this in passing.")
        )[0]
        EntrySection.objects.get_or_create(entry=rumour, tier=2, heading="Details", defaults=dict(body="Still hidden."))
        Entry.objects.get_or_create(title="Placeholder: Undiscovered", defaults=dict(kind="lore", teaser="Players cannot see this."))
        Discovery.objects.get_or_create(entry=known, party=party, defaults=dict(level=2, source="demo"))
        Discovery.objects.get_or_create(entry=rumour, party=party, defaults=dict(level=1, source="demo"))
        self.stdout.write(self.style.SUCCESS("Demo ready. GM: gm / gm-dev-only. Player: player / player-dev-only."))
