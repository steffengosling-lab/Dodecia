from django.core.management.base import BaseCommand

from core.seeding import seed_all


class Command(BaseCommand):
    help = "Load or refresh SRD v1.2 rules tables, biomes and occupation suggestions."

    def handle(self, *args, **options):
        seed_all()
        self.stdout.write(self.style.SUCCESS("Rules, biomes and occupations are loaded."))
