import random

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from rules.models import Mastery, StatusDefinition, Tier


class Party(models.Model):
    """A group of adventuring characters. Discoveries are shared across the party."""

    name = models.CharField(max_length=100, default="The Party")

    class Meta:
        verbose_name_plural = "parties"

    def __str__(self):
        return self.name

    @classmethod
    def default(cls):
        party = cls.objects.order_by("id").first()
        return party or cls.objects.create(name="The Party")


class Occupation(models.Model):
    """A suggested mastery spread for new characters and a template for generated NPCs."""

    name = models.CharField(max_length=60, unique=True)
    description = models.CharField(max_length=300, blank=True)
    weight = models.PositiveSmallIntegerField(default=10, help_text="How common this job is for NPCs.")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def point_cost(self):
        return sum(m.tier.creation_cost for m in self.masteries.select_related("tier"))


class OccupationMastery(models.Model):
    occupation = models.ForeignKey(Occupation, on_delete=models.CASCADE, related_name="masteries")
    mastery = models.ForeignKey(Mastery, on_delete=models.CASCADE)
    tier = models.ForeignKey(Tier, on_delete=models.PROTECT)

    class Meta:
        unique_together = ("occupation", "mastery")
        verbose_name_plural = "occupation masteries"

    def __str__(self):
        return f"{self.occupation}: {self.mastery} ({self.tier})"


class Character(models.Model):
    PC, NPC = "pc", "npc"
    KINDS = [(PC, "Player character"), (NPC, "NPC")]
    HEALTHY, LAST_BREATH, STABILISED, RECOVERING, DEAD = (
        "healthy", "last_breath", "stabilised", "recovering", "dead",
    )
    STATES = [
        (HEALTHY, "Healthy"), (LAST_BREATH, "Last Breath"), (STABILISED, "Stabilised"),
        (RECOVERING, "Recovering"), (DEAD, "Dead"),
    ]

    name = models.CharField(max_length=100, unique=True)
    kind = models.CharField(max_length=3, choices=KINDS, default=PC)
    description = models.TextField(blank=True)
    occupation = models.ForeignKey(Occupation, null=True, blank=True, on_delete=models.SET_NULL)
    max_hp = models.PositiveSmallIntegerField(default=10)
    current_hp = models.PositiveSmallIntegerField(default=10)
    state = models.CharField(max_length=20, choices=STATES, default=HEALTHY)
    party = models.ForeignKey(Party, null=True, blank=True, on_delete=models.SET_NULL, related_name="members")
    location = models.ForeignKey("world.Location", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="character_name_ci_unique"),
        ]

    def __str__(self):
        return self.name

    def apply_hp_delta(self, delta):
        """Change HP. HP floors at 0, and reaching 0 starts Last Breath (never an instant death)."""
        self.current_hp = max(0, min(self.max_hp, self.current_hp + delta))
        if self.current_hp == 0 and self.state in (self.HEALTHY, self.RECOVERING):
            self.state = self.LAST_BREATH
        self.save(update_fields=["current_hp", "state"])


class PlayerProfile(models.Model):
    character = models.OneToOneField(Character, on_delete=models.CASCADE, related_name="profile")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profiles")
    backstory = models.TextField(blank=True)
    goals = models.TextField(blank=True)
    traits = models.TextField(blank=True)

    def __str__(self):
        return f"{self.character} ({self.owner})"


class CharacterMastery(models.Model):
    character = models.ForeignKey(Character, on_delete=models.CASCADE, related_name="masteries")
    mastery = models.ForeignKey(Mastery, on_delete=models.PROTECT)
    tier = models.ForeignKey(Tier, on_delete=models.PROTECT)
    current_xp = models.PositiveIntegerField(default=0)
    lifetime_xp = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("character", "mastery")
        ordering = ["mastery__order"]
        verbose_name_plural = "character masteries"

    def __str__(self):
        return f"{self.character}: {self.mastery} ({self.tier})"


class XPEvent(models.Model):
    """One XP-earning roll. Pending until consolidated at Rest. This is the XP tracker."""

    NORMAL, CRIT_SUCCESS, CRIT_FAIL = "normal", "crit_success", "crit_fail"
    OUTCOMES = [
        (NORMAL, "Normal roll"),
        (CRIT_SUCCESS, "Natural 12"),
        (CRIT_FAIL, "Natural 1"),
    ]

    character = models.ForeignKey(Character, on_delete=models.CASCADE, related_name="xp_events")
    mastery = models.ForeignKey(Mastery, on_delete=models.PROTECT)
    outcome = models.CharField(max_length=15, choices=OUTCOMES, default=NORMAL)
    amount = models.PositiveSmallIntegerField(default=1)
    note = models.CharField(max_length=200, blank=True)
    logged_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    consolidated_at = models.DateTimeField(null=True, blank=True)
    voided = models.BooleanField(default=False, help_text="The GM can void an entry before it is consolidated.")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.character} +{self.amount} {self.mastery}"

    @classmethod
    def amount_for(cls, outcome):
        """1 XP per roll, double for a natural 12 or a natural 1."""
        return 2 if outcome in (cls.CRIT_SUCCESS, cls.CRIT_FAIL) else 1


class CharacterStatus(models.Model):
    character = models.ForeignKey(Character, on_delete=models.CASCADE, related_name="statuses")
    definition = models.ForeignKey(StatusDefinition, on_delete=models.PROTECT)
    applied_day = models.PositiveIntegerField(default=1)
    expires_day = models.PositiveIntegerField(null=True, blank=True)
    cause = models.CharField(max_length=200, blank=True)
    treated = models.BooleanField(default=False)
    treated_day = models.PositiveIntegerField(null=True, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-active", "-applied_day"]
        verbose_name_plural = "character statuses"

    def __str__(self):
        return f"{self.character}: {self.definition}"

    @classmethod
    def apply(cls, character, definition, day, cause=""):
        low, high = definition.duration_min_days, definition.duration_max_days
        expires = None
        if low is not None:
            expires = day + (random.randint(low, high) if high is not None else low)
        return cls.objects.create(
            character=character, definition=definition, applied_day=day, expires_day=expires, cause=cause
        )

    @property
    def tier_penalty(self):
        """Treated statuses lose one step of impact."""
        penalty = self.definition.tier_penalty
        return max(0, penalty - 1) if self.treated else penalty


class Discovery(models.Model):
    """What has been revealed. A party row is shared by every member, including
    stand-ins who join later. A character row is bespoke knowledge only that
    character holds."""

    entry = models.ForeignKey("wiki.Entry", on_delete=models.CASCADE, related_name="discoveries")
    party = models.ForeignKey(Party, null=True, blank=True, on_delete=models.CASCADE, related_name="discoveries")
    character = models.ForeignKey(
        Character, null=True, blank=True, on_delete=models.CASCADE, related_name="discoveries"
    )
    level = models.PositiveSmallIntegerField(choices=[(1, "Rumour"), (2, "Known"), (3, "Studied")], default=2)
    source = models.CharField(max_length=120, blank=True, help_text="GM grant, encounter, quest reward...")
    discovered_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(party__isnull=False, character__isnull=True) | Q(party__isnull=True, character__isnull=False)),
                name="discovery_party_xor_character",
            ),
            models.UniqueConstraint(
                fields=["entry", "party"], condition=Q(character__isnull=True), name="discovery_unique_party_entry"
            ),
            models.UniqueConstraint(
                fields=["entry", "character"], condition=Q(party__isnull=True), name="discovery_unique_character_entry"
            ),
        ]
        ordering = ["-discovered_at"]
        verbose_name_plural = "discoveries"

    def __str__(self):
        who = self.party or self.character
        return f"{who} knows {self.entry} ({self.get_level_display()})"


class Item(models.Model):
    """Something a character owns. Armour adds to the Guard of one body zone, and
    a weapon names the mastery it is rolled with and the damage type it deals.
    Only equipped items count."""

    ARMOUR, WEAPON, OTHER = "armour", "weapon", "other"
    KINDS = [(ARMOUR, "Armour"), (WEAPON, "Weapon"), (OTHER, "Other")]
    ZONES = [("head", "Head"), ("body", "Body"), ("legs", "Legs")]

    character = models.ForeignKey(Character, on_delete=models.CASCADE, related_name="items")
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=10, choices=KINDS, default=OTHER)
    equipped = models.BooleanField(default=False)
    description = models.CharField(max_length=300, blank=True)
    # Armour
    zone = models.CharField(max_length=5, choices=ZONES, blank=True, help_text="Armour only: the zone it guards.")
    guard_bonus = models.PositiveSmallIntegerField(default=0, help_text="Armour only: added to the zone's base Guard.")
    # Weapons
    mastery = models.ForeignKey("rules.Mastery", null=True, blank=True, on_delete=models.PROTECT, related_name="+",
                                help_text="Weapons only: the mastery used to attack with it.")
    damage_type = models.ForeignKey("rules.DamageType", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    damage_modifier = models.SmallIntegerField(default=0, help_text="Weapons only: the weapon's own damage modifier.")
    refinement = models.SmallIntegerField(default=0, help_text="Weapons only: extra damage from refining, e.g. 1 for a +1 sword.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["kind", "name"]

    def __str__(self):
        return self.name

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.kind == self.ARMOUR and not self.zone:
            raise ValidationError({"zone": "Armour needs a zone."})
        if self.kind == self.WEAPON and self.mastery_id is None:
            raise ValidationError({"mastery": "A weapon needs the mastery it is rolled with."})

    @property
    def total_damage_modifier(self):
        return self.damage_modifier + self.refinement

    @property
    def display_name(self):
        return f"{self.name} +{self.refinement}" if self.kind == self.WEAPON and self.refinement > 0 else self.name
