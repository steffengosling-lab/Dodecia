from django.contrib.auth.backends import ModelBackend

from characters.models import PlayerProfile


class CharacterNameBackend(ModelBackend):
    """Accepts a username or a character name in the username field."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        user = super().authenticate(request, username=username, password=password, **kwargs)
        if user is not None:
            return user
        profile = (
            PlayerProfile.objects.select_related("owner").filter(character__name__iexact=username.strip()).first()
        )
        if profile is None:
            return None
        return super().authenticate(request, username=profile.owner.get_username(), password=password)
