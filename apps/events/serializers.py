from rest_framework import serializers
from .models import Category, Event


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]


class EventSerializer(serializers.ModelSerializer):
    organizer_name = serializers.CharField(source="organizer.organization_name", read_only=True)

    class Meta:
        model = Event
        # "organizer" is left out so nobody can create events in another's name
        fields = [
            "id", "organizer_name", "category", "title", "description", "city", "poster",
            "is_published", "allow_showtime_change", "allow_resale", "created_at",
        ]

    def validate_poster(self, image):
        if image and image.size > 2 * 1024 * 1024:
            raise serializers.ValidationError("Poster must be 2 MB or smaller.")
        return image