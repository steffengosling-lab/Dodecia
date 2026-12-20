from django.contrib import admin

from . import models


class CharacterMasteryInline(admin.TabularInline):
    model = models.CharacterMastery
    extra = 0


class CharacterStatusInline(admin.TabularInline):
    model = models.CharacterStatus
    extra = 0


class ItemInline(admin.TabularInline):
    model = models.Item
    extra = 0


class OccupationMasteryInline(admin.TabularInline):
    model = models.OccupationMastery
    extra = 1


@admin.register(models.Character)
class CharacterAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "occupation", "current_hp", "state", "party")
    list_filter = ("kind", "state", "party")
    search_fields = ("name",)
    inlines = [CharacterMasteryInline, CharacterStatusInline, ItemInline]


@admin.register(models.Occupation)
class OccupationAdmin(admin.ModelAdmin):
    list_display = ("name", "weight", "point_cost")
    inlines = [OccupationMasteryInline]


@admin.register(models.Discovery)
class DiscoveryAdmin(admin.ModelAdmin):
    list_display = ("entry", "party", "character", "level", "discovered_at")
    list_filter = ("level", "party")


admin.site.register(models.Party)
admin.site.register(models.PlayerProfile)
admin.site.register(models.XPEvent)
