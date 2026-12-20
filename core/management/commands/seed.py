from django.core.management.base import BaseCommand

from core.seeding import seed_all
from rules.models import Mastery


class Command(BaseCommand):
    help = "Load or refresh SRD v1.2 rules tables, biomes and occupation suggestions."

    def add_arguments(self, parser):
        parser.add_argument(
            "--if-empty", action="store_true",
            help="Only seed an empty database, so rules edited in the admin are never overwritten.",
        )

    def handle(self, *args, **options):
        if options["if_empty"] and Mastery.objects.exists():
            self.stdout.write("Rules already loaded, skipping.")
            return
        seed_all()
        self.stdout.write(self.style.SUCCESS("Rules, biomes and occupations are loaded."))
