"""Wiki entries. Players never query this table directly: every player-facing
view goes through `Entry.objects.visible_to(character)`, which only returns
entries the character (or their party) has discovered."""
from django.db import models
from django.db.models import Max, Q
from django.utils.text import slugify


class EntryQuerySet(models.QuerySet):
    def visible_to(self, character):
        """Entries discovered by the character's party or by the character alone,
        annotated with `level`, the highest discovery level that applies."""
        if character is None:
            return self.none()
        condition = Q(discoveries__character=character)
        if character.party_id:
            condition |= Q(discoveries__party_id=character.party_id)
        # filter() before annotate() so the Max only sees the matching discoveries
        return self.filter(condition).annotate(level=Max("discoveries__level"))


class Entry(models.Model):
    LOCATION, NPC, MONSTER, INGREDIENT, FACTION, QUEST, LORE = (
        "location", "npc", "monster", "ingredient", "faction", "quest", "lore",
    )
    KINDS = [
        (LOCATION, "Place"),
        (NPC, "Person"),
        (MONSTER, "Creature"),
        (INGREDIENT, "Herb or ingredient"),
        (FACTION, "Faction"),
        (QUEST, "Quest"),
        (LORE, "Lore"),
    ]
    # Discovery levels
    RUMOUR, KNOWN, STUDIED = 1, 2, 3
    LEVELS = [(RUMOUR, "Rumour"), (KNOWN, "Known"), (STUDIED, "Studied")]

    kind = models.CharField(max_length=20, choices=KINDS, default=LORE)
    title = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    teaser = models.CharField(
        max_length=300, blank=True, help_text="Shown at Rumour level and in search results."
    )
    gm_notes = models.TextField(blank=True, help_text="Never shown to players.")
    show_locked_hint = models.BooleanField(
        default=True, help_text="Show redaction bars for sections the character has not unlocked yet."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    objects = EntryQuerySet.as_manager()

    class Meta:
        ordering = ["title"]
        verbose_name_plural = "entries"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title) or "entry"
            slug, n = base, 2
            while Entry.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)


class EntrySection(models.Model):
    """A block of text unlocked at a given discovery level (2 = Known, 3 = Studied)."""

    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="sections")
    tier = models.PositiveSmallIntegerField(
        choices=[(2, "Known"), (3, "Studied")], default=2,
        help_text="Discovery level needed to read this section.",
    )
    heading = models.CharField(max_length=100, blank=True)
    body = models.TextField(help_text="Link other entries with [[slug]].")
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.entry.title}: {self.heading or 'section'}"
