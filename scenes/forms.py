from django import forms

from characters.models import Character
from rules.models import DamageType, StatusDefinition

from .models import Scene, Wound


class SceneForm(forms.ModelForm):
    participants = forms.ModelMultipleChoiceField(
        queryset=Character.objects.filter(kind=Character.PC), widget=forms.CheckboxSelectMultiple
    )
    hearty = forms.ModelMultipleChoiceField(
        queryset=Character.objects.filter(kind=Character.PC), widget=forms.CheckboxSelectMultiple, required=False,
        label="Hearty portion (extra food for the sick, +1 recovery)",
    )

    class Meta:
        model = Scene
        fields = ["title", "scene_type", "location", "biome", "lethal_stakes", "participants", "notes",
                  "shelter", "meal_quality", "cook", "hearty"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("location") and not cleaned.get("biome"):
            raise forms.ValidationError("Choose a location or a biome. It sets infection risk and rest quality.")
        return cleaned


class WoundForm(forms.Form):
    character = forms.ModelChoiceField(queryset=Character.objects.none())
    zone = forms.ChoiceField(choices=Wound.ZONES)
    damage_type = forms.ModelChoiceField(queryset=DamageType.objects.all())
    damage = forms.IntegerField(min_value=0, max_value=30, initial=1, label="HP lost")
    wound_flag = forms.ChoiceField(choices=Wound.FLAGS, initial="none", label="Weapon condition")
    major = forms.BooleanField(required=False, label="Major wound (+10% infection)")
    status = forms.ModelChoiceField(queryset=StatusDefinition.objects.all(), required=False, empty_label="No extra status")
    immediate_death = forms.BooleanField(required=False, label="Immediate Death (Lethal Stakes only)")

    def __init__(self, scene, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.scene = scene
        self.fields["character"].queryset = scene.participants.all()
        if not scene.lethal_stakes:
            del self.fields["immediate_death"]
