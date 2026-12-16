from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.core.validators import RegexValidator

from legacy.models import TailorProfiles, TailorServices


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(label="Email", max_length=150)

    def clean_username(self):
        return self.cleaned_data["username"].lower()

    def get_invalid_login_error(self):
        inactive = (
            get_user_model()
            .objects.filter(email=self.cleaned_data["username"], is_active=False)
            .first()
        )
        if inactive and inactive.check_password(self.cleaned_data["password"]):
            return forms.ValidationError(
                "Your account is deactivated. Contact an administrator for help."
            )
        return forms.ValidationError("Invalid email address or password.")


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


class SignupForm(forms.Form):
    role = forms.ChoiceField(choices=[("customer", "Customer"), ("tailor", "Tailor")])
    name = forms.CharField(min_length=2, max_length=100)
    email = forms.EmailField(max_length=150)
    phone = forms.CharField(
        required=False,
        max_length=20,
        validators=[RegexValidator(r"^[0-9+()\-\s]{7,20}$", "Enter a valid phone number.")],
    )
    password = forms.CharField(min_length=8, max_length=72, strip=False, widget=forms.PasswordInput)
    password_confirmation = forms.CharField(strip=False, widget=forms.PasswordInput)

    def clean_password(self):
        password = self.cleaned_data["password"]
        if len(password.encode()) > 72:
            raise forms.ValidationError("Password must contain at most 72 bytes.")
        return password

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        data = super().clean()
        if data.get("password") and data.get("password_confirmation") != data["password"]:
            self.add_error("password_confirmation", "Password confirmation does not match.")
        return data
