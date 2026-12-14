from django import forms
from django.contrib.auth.forms import AuthenticationForm


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(label="Email")
from legacy.models import TailorProfiles, TailorServices


class TailorProfileForm(forms.ModelForm):
    class Meta:
        model = TailorProfiles
        fields = ["shop_name", "city", "address", "max_active_orders"]


class TailorServiceForm(forms.ModelForm):
    class Meta:
        model = TailorServices
        fields = [
            "garment_type",
            "base_price",
            "avg_days",
            "specialization",
            "is_enabled",
        ]
