from django.urls import path

from . import views

app_name = "npcs"
urlpatterns = [
    path("", views.npc_list, name="list"),
    path("generate/", views.npc_generate, name="generate"),
    path("<int:pk>/", views.npc_detail, name="detail"),
    path("<int:pk>/approve/", views.npc_approve, name="approve"),
    path("<int:pk>/discard/", views.npc_discard, name="discard"),
]
