from django.db import models

from characters.models import Character


class NameTable(models.Model):
    """Names for the NPC generator. Add your own cultures in the admin."""

    GIVEN, FAMILY = "given", "family"
    KINDS = [(GIVEN, "Given name"), (FAMILY, "Family name")]

    culture = models.CharField(max_length=50)
    kind = models.CharField(max_length=10, choices=KINDS)
    name = models.CharField(max_length=50)

    class Meta:
        unique_together = ("culture", "kind", "name")
        ordering = ["culture", "kind", "name"]

    def __str__(self):
        return f"{self.name} ({self.culture}, {self.kind})"


class NPCProfile(models.Model):
    """NPC-only details. The Character row holds name, HP and masteries."""

    DISPOSITIONS = [
        ("friendly", "Friendly"), ("neutral", "Neutral"), ("wary", "Wary"), ("hostile", "Hostile"),
    ]

    character = models.OneToOneField(Character, on_delete=models.CASCADE, related_name="npc")
    role = models.CharField(max_length=80, blank=True)
    faction = models.CharField(max_length=80, blank=True)
    disposition = models.CharField(max_length=10, choices=DISPOSITIONS, default="neutral")
    speciality = models.CharField(max_length=120, blank=True)
    quirk = models.CharField(max_length=200, blank=True)
    seniority = models.CharField(max_length=30, blank=True)
    home_location = models.ForeignKey("world.Location", null=True, blank=True, on_delete=models.SET_NULL)
    entry = models.ForeignKey("wiki.Entry", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    approved = models.BooleanField(default=False, help_text="Drafts are generated NPCs the GM has not approved yet.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.character.name
