
from django import forms

from .models import CityBoundary


class CityBoundaryAdminForm(forms.ModelForm):

    class Meta:
        model = CityBoundary
        fields = [
            "city_name",
            "boundary_geojson",
            "is_active",
        ]

        widgets = {
            "boundary_geojson": forms.HiddenInput(),
        }
