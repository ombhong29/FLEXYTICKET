
from django import forms
from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from .models import User, OrganizerProfile


class RegisterForm(forms.Form):
    username = forms.CharField(max_length=150)
    email = forms.EmailField()
    phone = forms.CharField(max_length=15, required=False)

    password = forms.CharField(
        widget=forms.PasswordInput,
        validators=[validate_password],
    )

    confirm_password = forms.CharField(
        widget=forms.PasswordInput,
    )

    

   

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email

    def clean(self):
        cleaned_data = super().clean()

        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")
        organization_name = cleaned_data.get("organization_name")

        if password and confirm_password and password != confirm_password:
            self.add_error("confirm_password", "Passwords do not match.")

        
        return cleaned_data

    @transaction.atomic
    def save(self):
        data = self.cleaned_data

        user = User.objects.create_user(
            username=data["username"],
            email=data["email"],
            password=data["password"],
            phone=data.get("phone", ""),
            role=data["role"],
        )

        return user

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            if name == "role":
                continue

            field.widget.attrs["class"] = "form-control"