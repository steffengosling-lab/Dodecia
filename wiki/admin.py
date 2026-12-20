from django.contrib import admin

from .models import Entry, EntrySection, Quest


class EntrySectionInline(admin.StackedInline):
    model = EntrySection
    extra = 1


@admin.register(Quest)
class QuestAdmin(admin.ModelAdmin):
    list_display = ("title", "quest_type", "status", "provider")
    list_filter = ("status", "quest_type")
    search_fields = ("title", "aim")
    inlines = [EntrySectionInline]
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Entry)
class EntryAdmin(admin.ModelAdmin):
    list_display = ("title", "kind")
    list_filter = ("kind",)
    search_fields = ("title", "teaser")
    inlines = [EntrySectionInline]
    prepopulated_fields = {"slug": ("title",)}
