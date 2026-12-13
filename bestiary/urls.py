from django.urls import path

from . import views

app_name = "bestiary"
urlpatterns = [
    path("", views.monster_list, name="list"),
    path("encounter/", views.encounter, name="encounter"),
]
