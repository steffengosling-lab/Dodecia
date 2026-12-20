from django.urls import path

from . import views

app_name = "quests"
urlpatterns = [
    path("", views.quest_board, name="board"),
    path("<slug:slug>/", views.quest_detail, name="detail"),
    path("<slug:slug>/notes/", views.quest_note, name="note"),
]
