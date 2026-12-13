from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "accounts"
urlpatterns = [
    path("login/", views.CharacterLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("register/", views.register, name="register"),
    path("characters/new/", views.new_character, name="new_character"),
    path("characters/<int:pk>/switch/", views.switch_character, name="switch"),
]
