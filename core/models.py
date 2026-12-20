from django.db import models


class PatchLog(models.Model):
    """One row per content patch already applied, so each patch runs once."""

    name = models.CharField(max_length=200, unique=True)
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
