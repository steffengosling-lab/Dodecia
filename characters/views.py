from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.session import get_active_character
from rules.models import Mastery, Tier

from .models import XPEvent
from .services import effective_tier_order, equipped_weapon, guard_for, log_xp, pending_xp, toggle_equipped


@login_required
def detail(request):
    character = get_active_character(request)
    if character is None:
        return redirect("accounts:new_character")
    tiers = list(Tier.objects.all())
    pending = pending_xp(character)
    statuses = list(character.statuses.filter(active=True).select_related("definition"))
    rows = []
    for cm in character.masteries.select_related("mastery", "tier"):
        next_tier = next((t for t in tiers if t.order == cm.tier.order + 1), None)
        floor = cm.tier.xp_threshold
        pct = 100
        if next_tier:
            span = max(1, next_tier.xp_threshold - floor)
            pct = min(100, round((cm.current_xp - floor) / span * 100))
        effective = max(0, effective_tier_order(cm, statuses))
        rows.append({
            "cm": cm,
            "next_tier": next_tier,
            "pct": pct,
            "pending": pending.get(cm.mastery_id, 0),
            "effective": next((t for t in tiers if t.order == effective), cm.tier),
            "reduced": effective < cm.tier.order,
            "pips": range(cm.tier.order),
            "empty_pips": range(len(tiers) - 1 - cm.tier.order),
        })
    items = list(character.items.select_related("damage_type", "mastery"))
    context = {
        "character": character,
        "rows": rows,
        "statuses": statuses,
        "mastery_groups": [
            (label, [r for r in rows if r["cm"].mastery.category == value])
            for value, label in Mastery.CATEGORIES
        ],
        "outcomes": XPEvent.OUTCOMES,
        "guard": guard_for(character),
        "weapon": equipped_weapon(character),
        "items": items,
        "equipped_items": [i for i in items if i.equipped],
        "carried_items": [i for i in items if not i.equipped],
        "recent_xp": character.xp_events.select_related("mastery")[:8],
        "total_pending": sum(pending.values()),
        "hp_pips": range(character.max_hp),
        "wounds": character.wounds.filter(open=True).select_related("damage_type"),
    }
    return render(request, "characters/detail.html", context)


@login_required
@require_POST
def add_xp(request):
    """Players log their own XP-earning rolls. Entries stay pending until the next Rest."""
    character = get_active_character(request)
    if character is None:
        return redirect("accounts:new_character")
    outcome = request.POST.get("outcome", XPEvent.NORMAL)
    if outcome not in dict(XPEvent.OUTCOMES):
        outcome = XPEvent.NORMAL
    mastery = Mastery.objects.filter(pk=request.POST.get("mastery")).first()
    if mastery is None:
        messages.error(request, "Choose a mastery to log.")
        return redirect("characters:detail")
    event = log_xp(character, mastery, outcome, request.user, note=request.POST.get("note", "")[:200])
    messages.success(request, f"Logged +{event.amount} XP for {mastery.name}. It counts after your next Rest.")
    return redirect("characters:detail")


@login_required
@require_POST
def equip(request, pk):
    character = get_active_character(request)
    if character is None:
        return redirect("accounts:new_character")
    item = get_object_or_404(character.items, pk=pk)  # only your own items
    toggle_equipped(item)
    return redirect(reverse("characters:detail") + "#tab-inventory")
