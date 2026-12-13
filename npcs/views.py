from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from characters.models import Character
from gm.views import gm_required
from wiki.models import Entry, EntrySection

from .forms import NPCEditForm, NPCGenerateForm
from .generator import generate_many, passive_defences
from .models import NPCProfile


@gm_required
def npc_list(request):
    profiles = NPCProfile.objects.select_related("character", "home_location", "character__occupation")
    return render(request, "npcs/list.html", {
        "drafts": profiles.filter(approved=False),
        "approved": profiles.filter(approved=True),
    })


@gm_required
def npc_generate(request):
    form = NPCGenerateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        made = generate_many(
            form.cleaned_data["count"],
            occupation=form.cleaned_data["occupation"],
            location=form.cleaned_data["location"],
            culture=form.cleaned_data["culture"],
        )
        names = ", ".join(c.name for c in made)
        messages.success(request, f"Generated {len(made)} draft NPC{'s' if len(made) != 1 else ''}: {names}.")
        return redirect("npcs:list")
    return render(request, "npcs/generate.html", {"form": form})


@gm_required
def npc_detail(request, pk):
    profile = get_object_or_404(NPCProfile.objects.select_related("character"), pk=pk)
    form = NPCEditForm(request.POST or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Saved.")
        return redirect("npcs:detail", pk=pk)
    defences = passive_defences(profile.character)
    trained = [d for d in defences if d["tier"] is not None]
    return render(request, "npcs/detail.html", {
        "profile": profile, "character": profile.character, "form": form,
        "trained": trained, "untrained_count": len(defences) - len(trained),
    })


@gm_required
@require_POST
def npc_approve(request, pk):
    """Approve a draft and create its wiki entry (hidden from players until you grant a discovery)."""
    profile = get_object_or_404(NPCProfile.objects.select_related("character", "home_location"), pk=pk)
    if not profile.approved:
        character = profile.character
        where = f" in {profile.home_location.title}" if profile.home_location else ""
        entry = Entry.objects.create(
            kind=Entry.NPC, title=character.name, teaser=f"{profile.seniority} {profile.role.lower()}{where}.".strip(),
            gm_notes="\n".join(
                f"{d['mastery'].name}: {d['tier'].name} (DC {d['dc']})" for d in passive_defences(character) if d["tier"]
            ) + "\nAll other masteries: DC 6.",
        )
        EntrySection.objects.create(entry=entry, tier=2, heading="Who they are", body=character.description, order=0)
        details = [f"Speciality: {profile.speciality}." if profile.speciality else "", profile.quirk,
                   f"Usually {profile.get_disposition_display().lower()} toward strangers."]
        EntrySection.objects.create(entry=entry, tier=3, heading="What you learn by knowing them",
                                    body=" ".join(d for d in details if d), order=1)
        profile.entry = entry
        profile.approved = True
        profile.save()
        messages.success(request, f"{character.name} is approved. Grant a discovery to show them to players.")
    return redirect("npcs:detail", pk=pk)


@gm_required
@require_POST
def npc_discard(request, pk):
    profile = get_object_or_404(NPCProfile.objects.select_related("character"), pk=pk)
    name = profile.character.name
    if profile.entry_id:
        profile.entry.delete()
    profile.character.delete()
    messages.success(request, f"{name} was discarded.")
    return redirect("npcs:list")
