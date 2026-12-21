from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse

from accounts.session import get_active_character
from wiki.models import Entry

from .graph import build_graph


@login_required
def player_map(request):
    """The places this character's party knows, and the routes between places they know."""
    character = get_active_character(request)
    if character is None:
        return redirect("accounts:new_character")
    known = Entry.objects.visible_to(character).filter(kind=Entry.LOCATION, level__gte=Entry.KNOWN)
    levels = dict(known.values_list("pk", "level"))
    current = character.location_id if character.location_id in levels else None
    graph = build_graph(levels, current_id=current, url_for=lambda loc: reverse("wiki:detail", args=[loc.slug]))
    return render(request, "world/map.html", {"graph": graph, "is_gm": False})
