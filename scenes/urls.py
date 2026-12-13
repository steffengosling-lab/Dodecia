from django.urls import path

from . import views

app_name = "scenes"
urlpatterns = [
    path("", views.scene_list, name="list"),
    path("new/", views.scene_new, name="new"),
    path("<int:pk>/", views.scene_detail, name="detail"),
    path("<int:pk>/wound/", views.add_wound, name="add_wound"),
    path("<int:pk>/close/", views.scene_close, name="close"),
    path("wounds/<int:pk>/treat/", views.wound_treat, name="wound_treat"),
    path("last-breath/<int:pk>/", views.last_breath_attempt, name="last_breath"),
]
