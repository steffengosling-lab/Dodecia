from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.session import get_active_character
from characters.models import Discovery

from .models import Entry, Quest, QuestNote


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


def _quest_context(character, quest):
    visible = Entry.objects.visible_to(character)
    level = quest.level
    known = level >= Entry.KNOWN
    provider = quest.provider if quest.provider_id and visible.filter(pk=quest.provider_id).exists() else None
    return {
        "quest": quest, "level": level, "known": known, "provider": provider,
        "status_label": quest.get_status_display(), "type_label": quest.get_quest_type_display(),
    }


@login_required
def quest_board(request):
    character = get_active_character(request)
    if character is None:
        return redirect("accounts:new_character")
    quests = Quest.objects.visible_to(character).order_by("title")
    cards = [_quest_context(character, q) for q in quests]
    groups = [
        ("Active", [c for c in cards if c["quest"].status == Quest.ACTIVE]),
        ("Available", [c for c in cards if c["quest"].status == Quest.AVAILABLE]),
        ("Finished", [c for c in cards if c["quest"].status in (Quest.COMPLETED, Quest.FAILED)]),
    ]
    return render(request, "wiki/quest_board.html", {"groups": [g for g in groups if g[1]], "total": len(cards)})


@login_required
def quest_detail(request, slug):
    character = get_active_character(request)
    quest = get_object_or_404(Quest.objects.visible_to(character), slug=slug)  # undiscovered is a 404
    visible = Entry.objects.visible_to(character)
    sections = [s for s in quest.sections.all() if quest.level >= Entry.KNOWN and s.tier <= quest.level]
    note = QuestNote.objects.filter(quest=quest, character=character).first()
    context = _quest_context(character, quest)
    context.update({"sections": sections, "links": dict(visible.values_list("slug", "title")),
                    "note": note.text if note else ""})
    return render(request, "wiki/quest_detail.html", context)


@login_required
@require_POST
def quest_note(request, slug):
    character = get_active_character(request)
    quest = get_object_or_404(Quest.objects.visible_to(character), slug=slug)
    QuestNote.objects.update_or_create(
        quest=quest, character=character, defaults={"text": request.POST.get("text", "")[:5000]},
    )
    messages.success(request, "Notes saved.")
    return redirect("quests:detail", slug=slug)
