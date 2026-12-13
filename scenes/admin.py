from django.contrib import admin

from . import models

admin.site.register(models.Scene)
admin.site.register(models.Wound)
admin.site.register(models.InfectionCheck)
admin.site.register(models.LastBreathEvent)
