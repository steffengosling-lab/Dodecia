from django.contrib import admin

from .models import NameTable, NPCProfile


@admin.register(NameTable)
class NameTableAdmin(admin.ModelAdmin):
    list_display = ("name", "culture", "kind")
    list_filter = ("culture", "kind")
    search_fields = ("name",)


@admin.register(NPCProfile)
class NPCProfileAdmin(admin.ModelAdmin):
    list_display = ("character", "role", "seniority", "disposition", "approved")
    list_filter = ("approved", "disposition")
