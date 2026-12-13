from accounts.session import get_active_character

from .theme import resolve_theme


def active_character(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    character = get_active_character(request)
    if not hasattr(request, "_my_characters"):
        from characters.models import Character

        request._my_characters = list(Character.objects.filter(profile__owner=user))
    theme = resolve_theme(request, character)
    return {
        "active_character": character,
        "my_characters": request._my_characters,
        "biome_theme": {"slug": theme[0], "label": theme[1]} if theme else None,
    }
