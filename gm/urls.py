from django.urls import path

from . import views

app_name = "gm"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("map/", views.graph_map, name="map"),
    path("table/", views.table, name="table"),
    path("character/<int:pk>/item/", views.give_item, name="give_item"),
    path("biomes/", views.biomes, name="biomes"),
    path("discoveries/", views.discoveries, name="discoveries"),
    path("discoveries/<int:pk>/revoke/", views.revoke_discovery, name="revoke_discovery"),
    path("wiki/", views.wiki_index, name="wiki_index"),
    path("wiki/<slug:slug>/", views.wiki_entry, name="wiki_entry"),
    path("reveal/<int:pk>/", views.reveal, name="reveal"),
    path("rest/", views.rest, name="rest"),
    path("themes/", views.themes, name="themes"),
    path("party/move/", views.move_party, name="move_party"),
    path("character/<int:pk>/hp/", views.adjust_hp, name="adjust_hp"),
    path("character/<int:pk>/status/", views.add_status, name="add_status"),
    path("status/<int:pk>/action/", views.status_action, name="status_action"),
    path("xp/<int:pk>/void/", views.void_xp, name="void_xp"),
]
