from django.db import models

from rules.models import DamageType, Tier
from wiki.models import Entry
from world.models import Biome


class MonsterType(Entry):
    """A creature. Monsters never roll: the player rolls a defence against the
    static Attack Value (attack_base + the attack tier's static bonus)."""

    WOUND_FLAGS = [("none", "Clean wounds"), ("foul", "Foul (rusted, filthy)"), ("poisoned", "Poisoned or diseased")]

    attack_base = models.PositiveSmallIntegerField(default=6)
    attack_tier = models.ForeignKey(Tier, on_delete=models.PROTECT, related_name="+")
    damage_modifier = models.SmallIntegerField(default=0)
    damage_type = models.ForeignKey(DamageType, on_delete=models.PROTECT, related_name="+")
    hp = models.PositiveSmallIntegerField(default=10)
    guard_head = models.PositiveSmallIntegerField(default=2)
    guard_body = models.PositiveSmallIntegerField(default=4)
    guard_legs = models.PositiveSmallIntegerField(default=4)
    wound_flag = models.CharField(max_length=10, choices=WOUND_FLAGS, default="none")
    danger_rating = models.PositiveSmallIntegerField(default=1, help_text="1 (minor) to 5 (deadly).")
    weakness = models.CharField(max_length=200, blank=True, help_text="Revealed at Studied level.")

    def save(self, *args, **kwargs):
        self.kind = Entry.MONSTER
        super().save(*args, **kwargs)

    @property
    def attack_value(self):
        return self.attack_base + self.attack_tier.static_bonus

    @property
    def wound_flags(self):
        return [] if self.wound_flag == "none" else [self.wound_flag]

    @property
    def guards(self):
        return {"head": self.guard_head, "body": self.guard_body, "legs": self.guard_legs}


class MonsterSpawn(models.Model):
    """Which monsters turn up in which biome, and how often."""

    biome = models.ForeignKey(Biome, on_delete=models.CASCADE, related_name="spawns")
    monster = models.ForeignKey(MonsterType, on_delete=models.CASCADE, related_name="spawns")
    weight = models.PositiveSmallIntegerField(default=10)
    group_min = models.PositiveSmallIntegerField(default=1)
    group_max = models.PositiveSmallIntegerField(default=1)

    class Meta:
        unique_together = ("biome", "monster")
        ordering = ["biome__name", "-weight"]

    def __str__(self):
        return f"{self.monster} in {self.biome} (weight {self.weight})"
