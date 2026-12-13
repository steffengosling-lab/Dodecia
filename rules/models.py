"""Seeded rules tables. Everything here is editable in the admin, so tiers,
thresholds and statuses can be tuned without code changes."""
from django.db import models


class Mastery(models.Model):
    COMBAT = "combat"
    EXPLORATION = "exploration"
    SOCIAL = "social"
    CRAFTS = "crafts"
    CATEGORIES = [
        (COMBAT, "Combat"),
        (EXPLORATION, "Exploration"),
        (SOCIAL, "Social"),
        (CRAFTS, "Knowledge and Crafts"),
    ]

    name = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(unique=True)
    category = models.CharField(max_length=20, choices=CATEGORIES)
    description = models.TextField(blank=True)
    is_physical = models.BooleanField(
        default=False, help_text="Physical masteries are hit by Tired and similar statuses."
    )
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "masteries"

    def __str__(self):
        return self.name


class Tier(models.Model):
    name = models.CharField(max_length=30, unique=True)
    order = models.PositiveSmallIntegerField(unique=True)
    dice_count = models.PositiveSmallIntegerField(default=0)
    dice_sides = models.PositiveSmallIntegerField(default=0)
    creation_cost = models.PositiveSmallIntegerField()
    passive_dc = models.PositiveSmallIntegerField(help_text="Defence DC when an NPC holds this tier.")
    static_bonus = models.PositiveSmallIntegerField(help_text="Added to a monster's Attack Base.")
    xp_threshold = models.PositiveIntegerField(help_text="Cumulative XP needed to reach this tier.")

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name

    @property
    def dice_label(self):
        return f"{self.dice_count}d{self.dice_sides}" if self.dice_count else "no dice"


class DamageType(models.Model):
    name = models.CharField(max_length=30, unique=True)
    effects = models.CharField(max_length=200, blank=True)
    infection_modifier = models.SmallIntegerField(default=0)

    def __str__(self):
        return self.name


class ShelterType(models.Model):
    name = models.CharField(max_length=30, unique=True)
    recovery_modifier = models.SmallIntegerField()
    examples = models.CharField(max_length=200, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name


class StatusDefinition(models.Model):
    PHYSICAL = "physical"
    INFECTION = "infection"
    CONDITION = "condition"
    CATEGORIES = [(PHYSICAL, "Physical"), (INFECTION, "Infection"), (CONDITION, "Condition")]
    MINOR, MODERATE, MAJOR = "minor", "moderate", "major"
    SEVERITIES = [(MINOR, "Minor"), (MODERATE, "Moderate"), (MAJOR, "Major")]
    SCOPE_NONE, SCOPE_ALL, SCOPE_PHYSICAL = "none", "all", "physical"
    SCOPES = [
        (SCOPE_NONE, "No tier penalty"),
        (SCOPE_ALL, "All masteries"),
        (SCOPE_PHYSICAL, "Physical masteries"),
    ]

    name = models.CharField(max_length=50, unique=True)
    category = models.CharField(max_length=20, choices=CATEGORIES, default=PHYSICAL)
    severity = models.CharField(max_length=10, choices=SEVERITIES, default=MINOR)
    duration_min_days = models.PositiveSmallIntegerField(null=True, blank=True)
    duration_max_days = models.PositiveSmallIntegerField(null=True, blank=True)
    effect = models.TextField(blank=True)
    treatment_dc = models.PositiveSmallIntegerField(default=6)
    tier_penalty = models.PositiveSmallIntegerField(default=0)
    penalty_scope = models.CharField(max_length=10, choices=SCOPES, default=SCOPE_NONE)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return self.name
