from django import forms

from characters.models import Character, Occupation
from world.models import Location

from .models import NameTable, NPCProfile


class NPCGenerateForm(forms.Form):
    occupation = forms.ModelChoiceField(
        queryset=Occupation.objects.all(), required=False, empty_label="Random (weighted by how common the job is)"
    )
    count = forms.IntegerField(min_value=1, max_value=12, initial=1)
    location = forms.ModelChoiceField(queryset=Location.objects.all(), required=False, empty_label="Nowhere in particular")
    culture = forms.ChoiceField(label="Name style")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cultures = list(NameTable.objects.order_by("culture").values_list("culture", flat=True).distinct()) or ["Common"]
        self.fields["culture"].choices = [(c, c) for c in cultures]


class NPCEditForm(forms.ModelForm):
    name = forms.CharField(max_length=100)
    description = forms.CharField(widget=forms.Textarea(attrs={"rows": 4}), required=False)

    class Meta:
        model = NPCProfile
        fields = ["role", "faction", "disposition", "speciality", "quirk", "seniority", "home_location"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].initial = self.instance.character.name
        self.fields["description"].initial = self.instance.character.description
        self.order_fields(["name", "description"])

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        clash = Character.objects.filter(name__iexact=name).exclude(pk=self.instance.character_id)
        if clash.exists():
            raise forms.ValidationError("A character with that name already exists.")
        return name

    def save(self, commit=True):
        profile = super().save(commit=commit)
        character = profile.character
        character.name = self.cleaned_data["name"]
        character.description = self.cleaned_data["description"]
        character.location = profile.home_location
        character.save()
        return profile
