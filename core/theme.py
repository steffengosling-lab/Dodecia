"""Biome themes. The base look is static/css/custom.css. When a character is in a biome,
base.html also loads static/css/themes/<slug>.css, which only overrides CSS variables
(palette plus the --atmosphere background layer)."""
import re
from functools import lru_cache

from django.contrib.staticfiles import finders
from django.utils.text import slugify

SLUG = re.compile(r"^[a-z0-9-]+$")
PREVIEW_KEY = "theme_preview"


@lru_cache(maxsize=None)
def theme_file_exists(slug):
    return bool(SLUG.match(slug or "")) and finders.find(f"css/themes/{slug}.css") is not None


def biome_theme(biome):
    """(slug, label) for a biome, or None when it has no theme file."""
    if biome is None:
        return None
    slug = biome.theme_slug
    return (slug, biome.name) if theme_file_exists(slug) else None


def scene_biome(scene):
    if scene.biome_id:
        return scene.biome
    if scene.location_id:
        return scene.location.biome
    return None


def character_biome(character):
    """What the character is living through right now: an open scene beats their location."""
    from scenes.models import Scene

    if character is None:
        return None
    scene = (
        Scene.objects.filter(closed_at__isnull=True, participants=character)
        .select_related("biome", "location__biome").order_by("-opened_at").first()
    )
    if scene and scene_biome(scene):
        return scene_biome(scene)
    if character.location_id:
        return character.location.biome
    return None


def resolve_theme(request, character):
    """Returns (slug, label) or None. Staff can pin a preview from the GM themes page."""
    user = request.user
    if user.is_staff:
        preview = request.session.get(PREVIEW_KEY)
        if preview and theme_file_exists(preview):
            return preview, preview.replace("-", " ").title()
    found = biome_theme(character_biome(character))
    if found or not user.is_staff:
        return found
    from scenes.models import Scene

    scene = (
        Scene.objects.filter(closed_at__isnull=True)
        .select_related("biome", "location__biome").order_by("-opened_at").first()
    )
    return biome_theme(scene_biome(scene)) if scene else None
