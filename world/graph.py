"""Data for the connection graph. The server decides what is included, so a place or route a
player has not discovered is never in the page at all."""
import zlib

from .models import Location, LocationLink


def _hue(name):
    return zlib.crc32(name.encode()) % 360


def build_graph(levels, current_id=None, url_for=None, gm=False):
    """levels: {location id: discovery level}. Players pass only places they know (level 2 or more).
    The GM passes every place, with level 0 for hidden ones. Returns plain dicts for json_script."""
    ids = set(levels)
    locations = Location.objects.filter(pk__in=ids).select_related("biome").order_by("title")
    nodes = []
    for loc in locations:
        nodes.append({
            "id": loc.pk, "slug": loc.slug, "title": loc.title, "biome": loc.biome.name, "hue": _hue(loc.biome.name),
            "level": levels[loc.pk], "current": loc.pk == current_id, "url": url_for(loc) if url_for else "",
            "x": float(loc.map_x_cm) if loc.map_x_cm is not None else None,
            "y": float(loc.map_y_cm) if loc.map_y_cm is not None else None,
        })
    edges = []
    for link in LinkQuery(ids):
        miles = link.miles
        parts = [link.label] if link.label else []
        if miles is not None:
            parts.append(f"{miles:g} mi")
        hidden = gm and (levels[link.a_id] < 2 or levels[link.b_id] < 2)
        edges.append({"a": link.a_id, "b": link.b_id, "text": " · ".join(parts), "hidden": hidden})
    return {"nodes": nodes, "edges": edges, "gm": gm}


def LinkQuery(ids):
    """Links with both ends in ids. Both ends must be in the set, which is the visibility rule."""
    return LocationLink.objects.filter(a_id__in=ids, b_id__in=ids).select_related("a", "b")
