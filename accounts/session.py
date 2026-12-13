from characters.models import Character

SESSION_KEY = "active_character_id"


def get_active_character(request):
    """The character this player is currently playing, cached on the request."""
    if hasattr(request, "_active_character"):
        return request._active_character
    character = None
    owned = Character.objects.filter(profile__owner=request.user).select_related("occupation", "party")
    char_id = request.session.get(SESSION_KEY)
    if char_id:
        character = owned.filter(pk=char_id).first()
    if character is None:
        character = owned.order_by("id").first()
        if character:
            request.session[SESSION_KEY] = character.pk
    request._active_character = character
    return character


def set_active_character(request, character):
    request.session[SESSION_KEY] = character.pk
    request._active_character = character
