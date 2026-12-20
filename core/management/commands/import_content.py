from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.content import PatchError, run_patches
from core.models import PatchLog


class Command(BaseCommand):
    help = "Apply content patches from content/*.json (each runs once; patches never delete)."

    def add_arguments(self, parser):
        parser.add_argument("files", nargs="*", help="Patch file(s) to apply.")
        parser.add_argument("--pending", action="store_true", help="Apply every patch in content/ not yet applied.")
        parser.add_argument("--dry-run", action="store_true", help="Show what would change, then roll back.")

    def handle(self, *args, **opts):
        if opts["pending"]:
            folder = Path(settings.BASE_DIR) / "content"
            paths = sorted(folder.glob("*.json")) if folder.is_dir() else []
        else:
            paths = [Path(f) for f in opts["files"]]
        if not paths:
            if opts["pending"]:
                self.stdout.write("No patches found.")
                return
            raise CommandError("Give a patch file, or use --pending.")
        try:
            report = run_patches(paths, dry_run=opts["dry_run"])
        except PatchError as exc:
            raise CommandError(f"{exc} (nothing was changed)")
        for name, lines in report:
            self.stdout.write(self.style.MIGRATE_HEADING(name))
            for line in lines:
                self.stdout.write(f"  {line}")
        if opts["dry_run"]:
            self.stdout.write(self.style.WARNING("Dry run: rolled back."))
