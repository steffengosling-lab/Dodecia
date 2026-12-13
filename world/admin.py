from django.contrib import admin

from wiki.admin import EntrySectionInline

from .models import Biome, Campaign, Location


@admin.register(Biome)
class BiomeAdmin(admin.ModelAdmin):
    list_display = ("name", "infection_rating", "rest_modifier", "travel_difficulty", "danger_rating")


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("title", "biome", "location_type")
    list_filter = ("biome", "location_type")
    search_fields = ("title",)
    exclude = ("kind",)
    inlines = [EntrySectionInline]


admin.site.register(Campaign)
