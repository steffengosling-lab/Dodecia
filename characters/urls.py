from django.urls import path

from . import views

app_name = "characters"
urlpatterns = [
    path("", views.detail, name="detail"),
    path("xp/", views.add_xp, name="add_xp"),
    path("equip/<int:pk>/", views.equip, name="equip"),
]
