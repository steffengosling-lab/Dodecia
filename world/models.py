from django.db import models
from django.utils.text import slugify

from wiki.models import Entry

# 1 cm on the BlackRock Bay map = 1 league = 3 miles
MILES_PER_LEAGUE = 3


class Campaign(models.Model):
    """Single row holding the campaign clock. A day is one Rest cycle."""

    name = models.CharField(max_length=100, default="Campaign")
    current_day = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.name} (day {self.current_day})"

    @classmethod
    def get(cls):
        campaign, _ = cls.objects.get_or_create(pk=1)
        return campaign


class Biome(models.Model):
    TRAVEL = [
        ("Trivial", "Trivial"), ("Standard", "Standard"), ("Challenging", "Challenging"),
        ("Difficult", "Difficult"), ("Severe", "Severe"),
    ]

    name = models.CharField(max_length=50, unique=True)
    infection_rating = models.PositiveSmallIntegerField(help_text="Base infection chance, percent.")
    rest_modifier = models.SmallIntegerField(default=0)
    travel_difficulty = models.CharField(max_length=20, choices=TRAVEL, default="Standard")
    danger_rating = models.PositiveSmallIntegerField(default=1, help_text="1 (safe) to 5 (deadly).")
    description = models.TextField(blank=True)
    theme = models.SlugField(
        blank=True,
        help_text="Name of the file in static/css/themes/ (without .css). Leave blank to use the biome name.",
    )

    class Meta:
        ordering = ["infection_rating", "name"]

    def __str__(self):
        return self.name

    @property
    def theme_slug(self):
        return self.theme or slugify(self.name)


class Location(Entry):
    """A wiki entry that sits in a biome. Overrides apply to this place only."""

    TYPES = [
        ("settlement", "Settlement"), ("road", "Road"), ("forest", "Forest"), ("mountain", "Mountain"),
        ("swamp", "Swamp"), ("jungle", "Jungle"), ("desert", "Desert"), ("dungeon", "Dungeon"),
        ("ruins", "Ruins"), ("coast", "Coast"),
    ]

    biome = models.ForeignKey(Biome, on_delete=models.PROTECT, related_name="locations")
    location_type = models.CharField(max_length=20, choices=TYPES, default="settlement")
    infection_override = models.PositiveSmallIntegerField(null=True, blank=True)
    rest_override = models.SmallIntegerField(null=True, blank=True)
    map_x_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    map_y_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children")

    def save(self, *args, **kwargs):
        self.kind = Entry.LOCATION
        super().save(*args, **kwargs)

    @property
    def infection_rating(self):
        return self.biome.infection_rating if self.infection_override is None else self.infection_override

    @property
    def rest_modifier(self):
        return self.biome.rest_modifier if self.rest_override is None else self.rest_override

    def leagues_to(self, other):
        """Straight-line distance in leagues, using map coordinates (1 cm = 1 league)."""
        if None in (self.map_x_cm, self.map_y_cm, other.map_x_cm, other.map_y_cm):
            return None
        dx, dy = float(self.map_x_cm - other.map_x_cm), float(self.map_y_cm - other.map_y_cm)
        return round((dx * dx + dy * dy) ** 0.5, 1)

    def miles_to(self, other):
        leagues = self.leagues_to(other)
        return None if leagues is None else round(leagues * MILES_PER_LEAGUE, 1)


class LocationLink(models.Model):
    """A route between two locations (a road, river, pass). Links run both ways. The pair is stored
    in a fixed order (lower id first) so a pair can only exist once. Players see a link only when
    they know both ends."""

    a = models.ForeignKey(Location, on_delete=models.CASCADE, related_name="links_from")
    b = models.ForeignKey(Location, on_delete=models.CASCADE, related_name="links_to")
    label = models.CharField(max_length=80, blank=True, help_text='Optional, e.g. "north road" or "ferry".')
    distance_miles = models.DecimalField(
        max_digits=6, decimal_places=1, null=True, blank=True,
        help_text="Leave blank to work it out from the map coordinates, when both places have them.",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["a", "b"], name="one_link_per_pair"),
            models.CheckConstraint(condition=~models.Q(a=models.F("b")), name="link_not_to_itself"),
        ]

    def __str__(self):
        return f"{self.a} - {self.b}"

    def normalise(self):
        """Put the lower id first. Needs both ends saved."""
        if self.a_id and self.b_id and self.a_id > self.b_id:
            self.a, self.b = self.b, self.a

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.a_id and self.a_id == self.b_id:
            raise ValidationError("A place cannot be linked to itself.")
        self.normalise()
        clash = LocationLink.objects.filter(a_id=self.a_id, b_id=self.b_id).exclude(pk=self.pk)
        if self.a_id and self.b_id and clash.exists():
            raise ValidationError("These two places are already linked.")

    def save(self, *args, **kwargs):
        self.normalise()
        super().save(*args, **kwargs)

    @property
    def miles(self):
        """The distance to show: the override, else straight-line from the map, else None."""
        if self.distance_miles is not None:
            return float(self.distance_miles)
        return self.a.miles_to(self.b)
