from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from characters.models import Character, PlayerProfile
from characters.services import create_character

from .forms import CharacterCreationForm, LoginForm
from .session import set_active_character


class CharacterLoginView(LoginView):
    form_class = LoginForm
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        # Logging in with a character name starts that character.
        identifier = form.cleaned_data["username"].strip()
        character = Character.objects.filter(profile__owner=self.request.user, name__iexact=identifier).first()
        if character:
            set_active_character(self.request, character)
        return response


def register(request):
    if request.user.is_authenticated:
        return redirect("characters:detail")
    user_form = UserCreationForm(request.POST or None)
    char_form = CharacterCreationForm(request.POST or None)
    if request.method == "POST" and user_form.is_valid() and char_form.is_valid():
        with transaction.atomic():
            user = user_form.save()
            character = create_character(
                user, char_form.cleaned_data["name"], char_form.cleaned_data["description"],
                char_form.cleaned_data["occupation"], char_form.tiers_by_slug,
            )
        login(request, user, backend="accounts.backends.CharacterNameBackend")
        set_active_character(request, character)
        messages.success(request, f"Welcome, {character.name}.")
        return redirect("characters:detail")
    return render(request, "accounts/register.html", {"user_form": user_form, "form": char_form})


@login_required
def new_character(request):
    form = CharacterCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        character = create_character(
            request.user, form.cleaned_data["name"], form.cleaned_data["description"],
            form.cleaned_data["occupation"], form.tiers_by_slug,
        )
        set_active_character(request, character)
        messages.success(request, f"{character.name} is ready to play.")
        return redirect("characters:detail")
    return render(request, "accounts/new_character.html", {"form": form})


@login_required
@require_POST
def switch_character(request, pk):
    character = get_object_or_404(Character, pk=pk, profile__owner=request.user)
    set_active_character(request, character)
    return redirect("characters:detail")
