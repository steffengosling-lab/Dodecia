from django.contrib import admin

from wiki.admin import EntrySectionInline

from .models import MonsterSpawn, MonsterType


class MonsterSpawnInline(admin.TabularInline):
    model = MonsterSpawn
    extra = 1


@admin.register(MonsterType)
class MonsterTypeAdmin(admin.ModelAdmin):
    list_display = ("title", "attack_base", "attack_tier", "hp", "danger_rating")
    list_filter = ("danger_rating", "damage_type")
    search_fields = ("title",)
    exclude = ("kind",)
    inlines = [MonsterSpawnInline, EntrySectionInline]


@admin.register(MonsterSpawn)
class MonsterSpawnAdmin(admin.ModelAdmin):
    list_display = ("biome", "monster", "weight", "group_min", "group_max")
    list_filter = ("biome",)
