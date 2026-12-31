from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from .models import OrganizerProfile, User


class RegisterSerializer(serializers.ModelSerializer):
    # write_only: accepted as input, never sent back
    password = serializers.CharField(write_only=True)
    organization_name = serializers.CharField(write_only=True, required=False, max_length=150)

    class Meta:
        model = User
        fields = ["id", "username", "email", "password", "phone", "role", "organization_name"]

    def validate(self, data):  # checks involving several fields
        if data.get("role") == User.Role.ORGANIZER and not data.get("organization_name"):
            raise serializers.ValidationError(
                {"organization_name": "Organizers must give an organization name."}
            )
        user = User(username=data["username"], email=data["email"])
        validate_password(data["password"], user)  # rejects weak passwords
        return data

    @transaction.atomic  # save both user and profile, or neither
    def create(self, validated_data):
        organization_name = validated_data.pop("organization_name", None)
        user = User.objects.create_user(**validated_data)  # hashes the password
        if user.role == User.Role.ORGANIZER:
            OrganizerProfile.objects.create(user=user, organization_name=organization_name)
        return user


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email", "phone", "role"]
        read_only_fields = ["id", "username", "role"]  # users can't change their role


class OrganizerProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrganizerProfile
        fields = ["organization_name", "is_approved", "created_at"]
        read_only_fields = ["is_approved", "created_at"]  # only admin approves