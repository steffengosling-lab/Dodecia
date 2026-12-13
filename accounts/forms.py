
from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm, UsernameField

from characters.models import Character, Occupation
from rules.models import Mastery, Tier
from rules.services import MAX_CREATION_TIER_ORDER, point_cost, validate_point_buy


class LoginForm(AuthenticationForm):
    username = UsernameField(
        label="Username or character name", widget=forms.TextInput(attrs={"autofocus": True})
    )


class CharacterCreationForm(forms.Form):
    """Name, description, an optional occupation suggestion and a tier for every mastery."""

    name = forms.CharField(max_length=100, label="Character name")
    description = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), required=False)
    occupation = forms.ModelChoiceField(
        queryset=Occupation.objects.all(), required=False, empty_label="Start from scratch"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tiers = list(Tier.objects.filter(order__lte=MAX_CREATION_TIER_ORDER))
        self.masteries = list(Mastery.objects.all())
        beginner = self.tiers[0] if self.tiers else None
        tier_qs = Tier.objects.filter(order__lte=MAX_CREATION_TIER_ORDER)
        for mastery in self.masteries:
            self.fields[f"tier_{mastery.slug}"] = forms.ModelChoiceField(
                queryset=tier_qs, initial=beginner, empty_label=None, label=mastery.name
            )

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if Character.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError("A character with that name already exists.")
        return name

    def clean(self):
        cleaned = super().clean()
        tiers = [cleaned.get(f"tier_{m.slug}") for m in self.masteries]
        if all(t is not None for t in tiers):
            for error in validate_point_buy(tiers):
                self.add_error(None, error)
        return cleaned

    @property
    def tiers_by_slug(self):
        return {m.slug: self.cleaned_data[f"tier_{m.slug}"] for m in self.masteries}

    def grouped_fields(self):
        """Mastery tier fields grouped by category for the template."""
        groups = []
        for value, label in Mastery.CATEGORIES:
            fields = [self[f"tier_{m.slug}"] for m in self.masteries if m.category == value]
            if fields:
                groups.append((label, fields))
        return groups

    def preset_json(self):
        """Occupation spreads and tier costs for the live point-buy script."""
        presets = {
            str(o.pk): {om.mastery.slug: om.tier_id for om in o.masteries.select_related("mastery")}
            for o in Occupation.objects.prefetch_related("masteries__mastery")
        }
        return {
            "budget": settings.POINT_BUY_BUDGET,
            "costs": {str(t.pk): t.creation_cost for t in self.tiers},
            "beginner": self.tiers[0].pk if self.tiers else None,
            "presets": presets,
        }
