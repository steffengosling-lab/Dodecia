from django.contrib import admin

from .models import Entry, EntrySection


class EntrySectionInline(admin.StackedInline):
    model = EntrySection
    extra = 1


@admin.register(Entry)
class EntryAdmin(admin.ModelAdmin):
    list_display = ("title", "kind")
    list_filter = ("kind",)
    search_fields = ("title", "teaser")
    inlines = [EntrySectionInline]
    prepopulated_fields = {"slug": ("title",)}
