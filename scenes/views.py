from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from gm.views import gm_required

from .forms import SceneForm, WoundForm
from .models import LastBreathEvent, Scene, Wound
from .services import (close_scene, create_scene, record_wound, stabilise_attempt, treat_wound,
                       wound_infection_chance)


@gm_required
def scene_list(request):
    return render(request, "scenes/list.html", {
        "open_scenes": Scene.objects.filter(closed_at__isnull=True),
        "closed_scenes": Scene.objects.filter(closed_at__isnull=False)[:15],
    })


@gm_required
def scene_new(request):
    form = SceneForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        scene = create_scene(
            d["title"], d["scene_type"], d["participants"], location=d["location"], biome=d["biome"],
            lethal_stakes=d["lethal_stakes"], shelter=d["shelter"], meal_quality=d["meal_quality"],
            cook=d["cook"], hearty=d["hearty"], notes=d["notes"],
        )
        return redirect("scenes:detail", pk=scene.pk)
    return render(request, "scenes/new.html", {"form": form})


@gm_required
def scene_detail(request, pk):
    scene = get_object_or_404(Scene.objects.select_related("location", "biome", "shelter"), pk=pk)
    wounds = list(scene.wounds.select_related("character", "damage_type"))
    for wound in wounds:
        wound.chance_now = wound_infection_chance(wound, scene.infection_rating)
    return render(request, "scenes/detail.html", {
        "scene": scene,
        "participants": scene.participants.all(),
        "wounds": wounds,
        "wound_form": WoundForm(scene) if scene.is_open else None,
        "events": scene.last_breath_events.select_related("character"),
        "pending_events": scene.last_breath_events.filter(outcome=LastBreathEvent.PENDING).select_related("character"),
        "checks": scene.infection_checks.select_related("wound__character", "wound__damage_type"),
    })


@gm_required
@require_POST
def add_wound(request, pk):
    scene = get_object_or_404(Scene, pk=pk, closed_at__isnull=True)
    form = WoundForm(scene, request.POST)
    if form.is_valid():
        d = form.cleaned_data
        try:
            record_wound(
                scene, d["character"], d["zone"], d["damage_type"], d["damage"], flag=d["wound_flag"],
                major=d["major"], status_definition=d["status"], immediate_death=d.get("immediate_death", False),
            )
        except ValueError as error:
            messages.error(request, str(error))
        else:
            d["character"].refresh_from_db()
            if d["character"].state == "last_breath":
                messages.warning(request, f"{d['character'].name} is in Last Breath. First Aid DC 12 to stabilise.")
            elif d["character"].state == "dead":
                messages.error(request, f"{d['character'].name} is dead.")
    else:
        messages.error(request, "Could not record that wound. Check the form.")
    return redirect("scenes:detail", pk=pk)


@gm_required
@require_POST
def wound_treat(request, pk):
    wound = get_object_or_404(Wound, pk=pk)
    if wound.scene.is_open or wound.open:
        try:
            treat_wound(wound, request.POST.get("kind", ""))
        except ValueError:
            messages.error(request, "Unknown treatment.")
    return redirect("scenes:detail", pk=wound.scene_id)


@gm_required
@require_POST
def last_breath_attempt(request, pk):
    event = get_object_or_404(LastBreathEvent, pk=pk, outcome=LastBreathEvent.PENDING)
    success = request.POST.get("result") == "success"
    stabilise_attempt(event, success, trauma_note=request.POST.get("trauma_note", "")[:200])
    if success:
        messages.success(request, f"{event.character.name} is stabilised, and gains a Major Trauma.")
    else:
        messages.warning(request, f"First Aid failed on {event.character.name}. Attempts: {event.attempts}.")
    return redirect("scenes:detail", pk=event.scene_id)


@gm_required
@require_POST
def scene_close(request, pk):
    scene = get_object_or_404(Scene, pk=pk, closed_at__isnull=True)
    mercy_ids = {int(i) for i in request.POST.getlist("mercy") if i.isdigit()}
    close_scene(scene, mercy_ids=mercy_ids)
    messages.success(request, "Scene closed.")
    return redirect("scenes:detail", pk=pk)
