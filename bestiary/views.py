from django import forms
from django.shortcuts import render

from gm.views import gm_required
from world.models import Biome

from .models import MonsterType
from .services import roll_encounter


class EncounterForm(forms.Form):
    biome = forms.ModelChoiceField(queryset=Biome.objects.all())
    max_danger = forms.TypedChoiceField(
        label="Highest danger allowed", coerce=int, required=False, empty_value=None,
        choices=[("", "Any")] + [(i, f"{i} or lower") for i in range(1, 6)],
    )


@gm_required
def monster_list(request):
    monsters = MonsterType.objects.select_related("attack_tier", "damage_type").prefetch_related("spawns__biome")
    return render(request, "bestiary/list.html", {"monsters": monsters})


@gm_required
def encounter(request):
    form = EncounterForm(request.POST or None)
    result = None
    empty = False
    if request.method == "POST" and form.is_valid():
        biome = form.cleaned_data["biome"]
        result = roll_encounter(biome, max_danger=form.cleaned_data["max_danger"])
        empty = result is None
        return render(request, "bestiary/encounter.html", {"form": form, "result": result, "empty": empty, "biome": biome})
    return render(request, "bestiary/encounter.html", {"form": form, "result": None, "empty": False})
