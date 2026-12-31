from django.db import transaction
from rest_framework import serializers

from .models import Screen, Seat, SeatCategory, Venue


class VenueSerializer(serializers.ModelSerializer):
    screens = serializers.SerializerMethodField()  # value comes from get_screens

    class Meta:
        model = Venue
        fields = ["id", "name", "city", "address", "screens"]

    def get_screens(self, venue):
        return [
            {
                "id": screen.id,
                "name": screen.name,
                "categories": [{"id": c.id, "name": c.name} for c in screen.categories.all()],
            }
            for screen in venue.screens.all()
        ]


class CategoryInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=50)
    rows = serializers.ListField(child=serializers.CharField(max_length=2), allow_empty=False)
    seats_per_row = serializers.IntegerField(min_value=1, max_value=50)


class ScreenInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=80)
    categories = CategoryInputSerializer(many=True, allow_empty=False)

    def validate(self, data):
        venue = self.context["venue"]
        if venue.screens.filter(name=data["name"]).exists():
            raise serializers.ValidationError("This venue already has a screen with that name.")
        names = [c["name"] for c in data["categories"]]
        rows = [r.upper() for c in data["categories"] for r in c["rows"]]
        if len(names) != len(set(names)):
            raise serializers.ValidationError("Category names must be different.")
        if len(rows) != len(set(rows)):
            raise serializers.ValidationError("A row can be used only once.")
        return data

    @transaction.atomic  # screen, categories and seats: all or nothing
    def create(self, validated_data):
        screen = Screen.objects.create(venue=self.context["venue"], name=validated_data["name"])
        for item in validated_data["categories"]:
            category = SeatCategory.objects.create(screen=screen, name=item["name"])
            Seat.objects.bulk_create([
                Seat(screen=screen, category=category, row=row.upper(), number=number)
                for row in item["rows"]
                for number in range(1, item["seats_per_row"] + 1)
            ])
        return screen