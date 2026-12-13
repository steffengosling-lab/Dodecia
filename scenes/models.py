from django.db import models

from characters.models import Character
from rules.models import DamageType, ShelterType
from world.models import Biome, Location


class Scene(models.Model):
    COMBAT, TRAVEL, EXPLORATION, SOCIAL, REST = "combat", "travel", "exploration", "social", "rest"
    TYPES = [
        (COMBAT, "Combat"), (TRAVEL, "Travel"), (EXPLORATION, "Exploration"), (SOCIAL, "Social"), (REST, "Rest"),
    ]
    MEALS = [("none", "No meal"), ("poor", "Poor"), ("good", "Good"), ("excellent", "Excellent"), ("masterwork", "Masterwork")]

    title = models.CharField(max_length=150)
    scene_type = models.CharField(max_length=15, choices=TYPES, default=EXPLORATION)
    location = models.ForeignKey(Location, null=True, blank=True, on_delete=models.SET_NULL)
    biome = models.ForeignKey(
        Biome, null=True, blank=True, on_delete=models.SET_NULL,
        help_text="Overrides the location's biome for this scene only.",
    )
    day = models.PositiveIntegerField(default=1)
    lethal_stakes = models.BooleanField(
        default=False, help_text="Tick only if the players agreed beforehand. Enables Immediate Death."
    )
    participants = models.ManyToManyField(Character, related_name="scenes", blank=True)
    notes = models.TextField(blank=True)
    opened_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    report = models.TextField(blank=True, help_text="What happened when the scene closed.")

    # Rest scenes only
    shelter = models.ForeignKey(ShelterType, null=True, blank=True, on_delete=models.SET_NULL)
    meal_quality = models.CharField(max_length=12, choices=MEALS, default="poor")
    cook = models.ForeignKey(Character, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    hearty = models.ManyToManyField(Character, blank=True, related_name="+")

    class Meta:
        ordering = ["-opened_at"]

    def __str__(self):
        return self.title

    @property
    def is_open(self):
        return self.closed_at is None

    @property
    def infection_rating(self):
        """Environment infection %. A scene biome override beats the location."""
        if self.biome:
            return self.biome.infection_rating
        return self.location.infection_rating if self.location else 0

    @property
    def rest_modifier(self):
        if self.biome:
            return self.biome.rest_modifier
        return self.location.rest_modifier if self.location else 0

    @property
    def environment_name(self):
        if self.biome:
            return self.biome.name
        return self.location.biome.name if self.location else "Unknown"


class Wound(models.Model):
    ZONES = [("head", "Head"), ("body", "Body"), ("legs", "Legs")]
    FLAGS = [("none", "Clean"), ("foul", "Foul (rusted, filthy)"), ("poisoned", "Poisoned or diseased")]

    character = models.ForeignKey(Character, on_delete=models.CASCADE, related_name="wounds")
    scene = models.ForeignKey(Scene, on_delete=models.CASCADE, related_name="wounds")
    zone = models.CharField(max_length=5, choices=ZONES)
    damage_type = models.ForeignKey(DamageType, on_delete=models.PROTECT, related_name="+")
    damage = models.PositiveSmallIntegerField(default=0)
    wound_flag = models.CharField(max_length=10, choices=FLAGS, default="none")
    major = models.BooleanField(default=False)
    bandaged = models.BooleanField(default=False)
    first_aid = models.BooleanField(default=False)
    poultice = models.BooleanField(default=False)
    treated_day = models.PositiveIntegerField(null=True, blank=True)
    infection_checked = models.BooleanField(default=False)
    infected = models.BooleanField(default=False)
    open = models.BooleanField(default=True, help_text="Open wounds can still become infected at Rest.")
    day = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.character}: {self.damage_type} to the {self.zone}"

    @property
    def treatments(self):
        return [name for name in ("bandaged", "first_aid", "poultice") if getattr(self, name)]

    @property
    def is_treated(self):
        return bool(self.treatments)

    @property
    def flags(self):
        return [] if self.wound_flag == "none" else [self.wound_flag]


class InfectionCheck(models.Model):
    """Audit trail of every d100 infection roll."""

    wound = models.ForeignKey(Wound, on_delete=models.CASCADE, related_name="checks")
    scene = models.ForeignKey(Scene, null=True, blank=True, on_delete=models.SET_NULL, related_name="infection_checks")
    day = models.PositiveIntegerField()
    chance = models.PositiveSmallIntegerField()
    roll = models.PositiveSmallIntegerField()
    infected = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"d100 {self.roll} vs {self.chance}%: {'infected' if self.infected else 'clear'}"


class LastBreathEvent(models.Model):
    PENDING, STABILISED, DIED, MERCY = "pending", "stabilised", "died", "mercy"
    OUTCOMES = [(PENDING, "Pending"), (STABILISED, "Stabilised"), (DIED, "Died"), (MERCY, "Mercy")]

    character = models.ForeignKey(Character, on_delete=models.CASCADE, related_name="last_breath_events")
    scene = models.ForeignKey(Scene, on_delete=models.CASCADE, related_name="last_breath_events")
    cause = models.CharField(max_length=200)
    weapon = models.CharField(max_length=100, blank=True)
    location = models.ForeignKey(Location, null=True, blank=True, on_delete=models.SET_NULL)
    outcome = models.CharField(max_length=12, choices=OUTCOMES, default=PENDING)
    attempts = models.PositiveSmallIntegerField(default=0, help_text="First Aid attempts (DC 12).")
    trauma_note = models.CharField(max_length=200, blank=True)
    day = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.character}: {self.cause} ({self.get_outcome_display()})"
