from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.session import get_active_character
from characters.models import Discovery

from .models import Entry


@login_required
def entry_list(request):
    character = get_active_character(request)
    if character is None:
        return redirect("accounts:new_character")
    entries = Entry.objects.visible_to(character)
    query = request.GET.get("q", "").strip()
    kind = request.GET.get("kind", "")
    if query:
        # Search covers titles and teasers only, so hidden section text can never be probed.
        entries = entries.filter(Q(title__icontains=query) | Q(teaser__icontains=query))
    if kind in dict(Entry.KINDS):
        entries = entries.filter(kind=kind)
    return render(request, "wiki/list.html", {
        "entries": entries.order_by("title"), "query": query, "kind": kind, "kinds": Entry.KINDS,
        "discovered_total": Entry.objects.visible_to(character).count(),
    })


@login_required
def entry_detail(request, slug):
    character = get_active_character(request)
    visible = Entry.objects.visible_to(character)
    entry = get_object_or_404(visible, slug=slug)  # undiscovered entries are a plain 404
    level = entry.level
    all_sections = list(entry.sections.all())
    readable = [s for s in all_sections if level >= Entry.KNOWN and s.tier <= level]
    locked = len(all_sections) - len(readable)
    links = dict(visible.values_list("slug", "title"))
    location = getattr(entry, "location", None)
    monster = getattr(entry, "monstertype", None)
    habitat = [sp.biome.name for sp in monster.spawns.select_related("biome")] if monster else []
    return render(request, "wiki/detail.html", {
        "entry": entry, "level": level, "level_label": dict(Entry.LEVELS)[level],
        "sections": readable, "locked_count": locked if entry.show_locked_hint else 0,
        "links": links, "location": location, "monster": monster, "habitat": habitat, "studied": level >= Entry.STUDIED,
        "locked_range": range(locked if entry.show_locked_hint else 0),
    })


@login_required
def people(request):
    """Every NPC the character's party has met or heard of, for quick recall at the table."""
    character = get_active_character(request)
    if character is None:
        return redirect("accounts:new_character")
    condition = Q(character=character)
    if character.party_id:
        condition |= Q(party_id=character.party_id)
    discoveries = Discovery.objects.filter(condition).select_related("entry").order_by("-discovered_at")
    where = {}
    for d in discoveries:
        where.setdefault(d.entry_id, d.note or d.source)
    npcs = Entry.objects.visible_to(character).filter(kind=Entry.NPC).order_by("title")
    labels = dict(Entry.LEVELS)
    entries = []
    for e in npcs:
        e.get_level_label = labels[e.level]
        entries.append({"entry": e, "where": where.get(e.pk, "")})
    return render(request, "wiki/people.html", {"people": entries, "recent": list(discoveries[:8])})

