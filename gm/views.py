from functools import wraps

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.contrib.auth.views import redirect_to_login
from django.db import transaction
from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from bestiary.services import roll_encounter
from characters.models import Character, CharacterStatus, Discovery, Party, XPEvent
from characters.services import consolidate_xp, equipped_weapon, grant_discovery, guard_for, pending_xp
from rules.models import StatusDefinition
from scenes.models import Scene
from wiki.models import Entry, Quest
from core.theme import PREVIEW_KEY, theme_file_exists
from world.models import Biome, Campaign, Location

from world.graph import build_graph

from .forms import GiveItemForm


def _back(request, default="gm:dashboard"):
    """Return to the page the button was on, but only ever to a GM page."""
    back = request.POST.get("back", "")
    return redirect(back if back.startswith("/gm/") else default)


def gm_required(view):
    """Staff only. Anonymous visitors go to login. Signed-in players get a 403."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


@gm_required
def dashboard(request):
    campaign = Campaign.get()
    party_rows = []
    for character in Character.objects.filter(kind=Character.PC).select_related("party", "occupation"):
        party_rows.append({
            "character": character,
            "statuses": character.statuses.filter(active=True).select_related("definition"),
            "pending": sum(pending_xp(character).values()),
        })
    return render(request, "gm/dashboard.html", {
        "campaign": campaign,
        "party_rows": party_rows,
        "status_definitions": StatusDefinition.objects.all(),
        "open_scenes": Scene.objects.filter(closed_at__isnull=True),
        "locations": Location.objects.select_related("biome"),
        "pending_events": XPEvent.objects.filter(consolidated_at__isnull=True, voided=False).select_related("character", "mastery")[:30],
    })


@gm_required
@require_POST
def adjust_hp(request, pk):
    character = get_object_or_404(Character, pk=pk)
    try:
        delta = int(request.POST.get("delta", "0"))
    except ValueError:
        delta = 0
    character.apply_hp_delta(delta)
    if character.state == Character.LAST_BREATH:
        messages.warning(request, f"{character.name} is in Last Breath.")
    return _back(request)


@gm_required
@require_POST
def add_status(request, pk):
    character = get_object_or_404(Character, pk=pk)
    definition = get_object_or_404(StatusDefinition, pk=request.POST.get("definition"))
    CharacterStatus.apply(character, definition, Campaign.get().current_day, request.POST.get("cause", "")[:200])
    return _back(request)


@gm_required
@require_POST
def status_action(request, pk):
    status = get_object_or_404(CharacterStatus, pk=pk)
    action = request.POST.get("action")
    if action == "treat":
        status.treated = True
        status.treated_day = Campaign.get().current_day
    elif action == "remove":
        status.active = False
    status.save()
    return _back(request)


@gm_required
@require_POST
def void_xp(request, pk):
    event = get_object_or_404(XPEvent, pk=pk, consolidated_at__isnull=True)
    event.voided = True
    event.save(update_fields=["voided"])
    return redirect("gm:dashboard")


@gm_required
@require_POST
def rest(request):
    """Quick rest for the whole party with a Poor shelter and a Poor meal. For a real rest with
    shelter, meals and a location, open a Rest scene instead."""
    from rules.models import ShelterType
    from scenes.services import DEFAULT_INFECTION_RATING, rest_report, run_rest

    characters = list(Character.objects.filter(kind=Character.PC))
    results = run_rest(characters, ShelterType.objects.get(name="Poor"), "poor", 0, DEFAULT_INFECTION_RATING)
    messages.success(request, f"Rest complete. It is now day {Campaign.get().current_day}.")
    for line in rest_report(results):
        messages.info(request, line)
    return redirect("gm:dashboard")


@gm_required
def biomes(request):
    return render(request, "gm/biomes.html", {"biomes": Biome.objects.prefetch_related("locations", "spawns__monster")})


@gm_required
def discoveries(request):
    party = Party.default()
    if request.method == "POST":
        entry = get_object_or_404(Entry, pk=request.POST.get("entry"))
        level = int(request.POST.get("level", Entry.KNOWN))
        if level not in dict(Entry.LEVELS):
            level = Entry.KNOWN
        target = request.POST.get("target", "party")
        source = request.POST.get("source", "GM grant")[:120]
        if target == "party":
            existing = Discovery.objects.filter(entry=entry, party=party, character__isnull=True).first()
            if existing:
                existing.level = max(existing.level, level)
                existing.save()
            else:
                Discovery.objects.create(entry=entry, party=party, level=level, source=source)
        else:
            character = get_object_or_404(Character, pk=target)
            existing = Discovery.objects.filter(entry=entry, character=character, party__isnull=True).first()
            if existing:
                existing.level = max(existing.level, level)
                existing.save()
            else:
                Discovery.objects.create(entry=entry, character=character, level=level, source=source)
        messages.success(request, f"{entry.title} is now known.")
        return redirect("gm:discoveries")
    return render(request, "gm/discoveries.html", {
        "entries": Entry.objects.all(),
        "characters": Character.objects.filter(kind=Character.PC),
        "levels": Entry.LEVELS,
        "granted": Discovery.objects.select_related("entry", "party", "character")[:50],
    })


@gm_required
@require_POST
def revoke_discovery(request, pk):
    get_object_or_404(Discovery, pk=pk).delete()
    return redirect("gm:discoveries")


@gm_required
@require_POST
def move_party(request):
    """Put every player character at a location. Their biome sets the atmosphere they see."""
    location = get_object_or_404(Location, pk=request.POST.get("location"))
    count = Character.objects.filter(kind=Character.PC).update(location=location)
    messages.success(request, f"{count} character{'s' if count != 1 else ''} moved to {location.title} ({location.biome.name}).")
    return _back(request)


@gm_required
def themes(request):
    """Preview any biome atmosphere on your own screen. Players are not affected."""
    if request.method == "POST":
        slug = request.POST.get("theme", "")
        if slug and theme_file_exists(slug):
            request.session[PREVIEW_KEY] = slug
        else:
            request.session.pop(PREVIEW_KEY, None)
        return redirect("gm:themes")
    rows = [{"biome": b, "slug": b.theme_slug, "available": theme_file_exists(b.theme_slug)} for b in Biome.objects.all()]
    return render(request, "gm/themes.html", {"rows": rows, "previewing": request.session.get(PREVIEW_KEY)})


@gm_required
def wiki_index(request):
    party = Party.default()
    levels = dict(Discovery.objects.filter(party=party, character__isnull=True).values_list("entry_id", "level"))
    query = request.GET.get("q", "").strip()
    entries = Entry.objects.all()
    if query:
        entries = entries.filter(title__icontains=query)
    names = dict(Entry.LEVELS)
    rows = [{"entry": e, "level": levels.get(e.pk), "label": names.get(levels.get(e.pk))} for e in entries.order_by("title")]
    return render(request, "gm/wiki_index.html", {"rows": rows, "query": query})


def _entry_context(entry):
    """Sections, linked entries and the party's discovery levels for one entry, for the GM pages."""
    from wiki.templatetags.wiki_extras import LINK

    party = Party.default()
    sections = list(entry.sections.all())
    slugs = []
    for text in [entry.teaser] + [s.body for s in sections]:
        for found in LINK.findall(text or ""):
            if found not in slugs and found != entry.slug:
                slugs.append(found)
    levels = dict(Discovery.objects.filter(party=party, character__isnull=True).values_list("entry_id", "level"))
    linked = [{"entry": e, "level": levels.get(e.pk)} for e in Entry.objects.filter(slug__in=slugs)]
    return {
        "entry": entry, "sections": sections, "linked": linked, "level": levels.get(entry.pk),
        "level_names": dict(Entry.LEVELS), "missing": [s for s in slugs if s not in {x["entry"].slug for x in linked}],
    }


@gm_required
def wiki_entry(request, slug):
    """The GM's view of an entry: everything on it, and a Reveal button for it and each entry it links to."""
    entry = get_object_or_404(Entry, slug=slug)
    return render(request, "gm/wiki_entry.html", _entry_context(entry))


@gm_required
@require_POST
def reveal(request, pk):
    entry = get_object_or_404(Entry, pk=pk)
    level = int(request.POST.get("level", Entry.KNOWN)) if request.POST.get("level", "").isdigit() else Entry.KNOWN
    if level not in (Entry.RUMOUR, Entry.KNOWN):  # Studied is granted deliberately on the Discoveries page
        level = Entry.KNOWN
    grant_discovery(entry, level, party=Party.default(), source=request.POST.get("source", "GM reveal"))
    messages.success(request, f"{entry.title}: {dict(Entry.LEVELS)[level].lower()} to the party.")
    back = request.POST.get("back", "")
    return redirect(back if back.startswith("/gm/") else "gm:wiki_index")


@gm_required
@require_POST
def give_item(request, pk):
    character = get_object_or_404(Character, pk=pk, kind=Character.PC)
    form = GiveItemForm(request.POST)
    if form.is_valid():
        item = form.save(commit=False)
        item.character = character
        item.save()
        messages.success(request, f"{item.display_name} given to {character.name}.")
    else:
        problems = "; ".join(f"{f}: {' '.join(e)}" for f, e in form.errors.items())
        messages.error(request, f"Item not given ({problems}).")
    return _back(request)


@gm_required
def table(request):
    """One wide page for running the table: context, players, and the wiki side by side."""
    pcs = list(Character.objects.filter(kind=Character.PC).select_related("location__biome", "occupation"))
    scene = Scene.objects.filter(closed_at__isnull=True).select_related("location__biome", "biome").first()
    location = scene.location if scene and scene.location_id else next((c.location for c in pcs if c.location_id), None)
    # The scene's own biome or location wins, as it does for infection and rest.
    source = scene if scene and (scene.biome_id or scene.location_id) else location
    biome = scene.biome if scene and scene.biome_id else (location.biome if location else None)
    context = {
        "party": Party.default(), "campaign": Campaign.get(), "scene": scene, "location": location, "biome": biome,
        "infection": source.infection_rating if source else None, "rest": source.rest_modifier if source else None,
        "quests": Quest.objects.order_by("-pk")[:6], "here": request.get_full_path(),
        "status_definitions": StatusDefinition.objects.all(), "item_form": GiveItemForm(),
    }
    if request.method == "POST":  # the encounter roller; rolling changes nothing in the database
        danger = request.POST.get("max_danger", "")
        result = roll_encounter(biome, max_danger=int(danger) if danger.isdigit() else None) if biome else None
        context.update(rolled=True, encounter=result)
    players = []
    for c in pcs:
        players.append({
            "character": c, "guard": guard_for(c), "weapon": equipped_weapon(c),
            "statuses": c.statuses.filter(active=True).select_related("definition"),
            "wounds": c.wounds.filter(open=True).select_related("damage_type"),
            "items": list(c.items.all()), "pending": sum(pending_xp(c).values()),
        })
    context["players"] = players
    # Wiki panels
    query = request.GET.get("q", "").strip()
    levels = dict(Discovery.objects.filter(party=context["party"], character__isnull=True).values_list("entry_id", "level"))
    entries = Entry.objects.filter(title__icontains=query) if query else Entry.objects.all()
    names = dict(Entry.LEVELS)
    context["query"] = query
    context["rows"] = [{"entry": e, "level": levels.get(e.pk), "label": names.get(levels.get(e.pk))} for e in entries.order_by("title")[:300]]
    selected = Entry.objects.filter(slug=request.GET.get("entry", "")).first()
    if selected:
        context.update(_entry_context(selected))
    return render(request, "gm/table.html", context)


@gm_required
def graph_map(request):
    """Every place and route. Places the party has not discovered are drawn faded."""
    party = Party.default()
    known = dict(Discovery.objects.filter(party=party, character__isnull=True).values_list("entry_id", "level"))
    levels = {pk: known.get(pk, 0) for pk in Location.objects.values_list("pk", flat=True)}
    here = Character.objects.filter(kind=Character.PC, location__isnull=False).values_list("location_id", flat=True).first()
    graph = build_graph(levels, current_id=here, gm=True, url_for=lambda loc: f"{reverse('gm:table')}?entry={loc.slug}")
    return render(request, "world/map.html", {"graph": graph, "is_gm": True})
