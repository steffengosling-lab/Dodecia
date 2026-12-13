from django.contrib import admin

from . import models

for model in (models.Mastery, models.Tier, models.DamageType, models.ShelterType, models.StatusDefinition):
    admin.site.register(model)
