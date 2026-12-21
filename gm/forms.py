from django import forms

from characters.models import Item


class GiveItemForm(forms.ModelForm):
    """The GM hands an item to a character. It arrives unequipped."""

    class Meta:
        model = Item
        fields = ["name", "kind", "zone", "guard_bonus", "mastery", "damage_type", "damage_modifier", "refinement", "description"]
