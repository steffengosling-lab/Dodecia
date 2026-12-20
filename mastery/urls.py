from django.contrib import admin
from django.urls import include, path

from core import views as core_views

urlpatterns = [
    path("", core_views.home, name="home"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("character/", include("characters.urls")),
    path("wiki/", include("wiki.urls")),
    path("people/", include("wiki.people_urls")),
    path("quests/", include("wiki.quest_urls")),
    path("map/", include("world.urls")),
    path("gm/scenes/", include("scenes.urls")),
    path("gm/npcs/", include("npcs.urls")),
    path("gm/monsters/", include("bestiary.urls")),
    path("gm/", include("gm.urls")),
]
