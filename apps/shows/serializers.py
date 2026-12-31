from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.venues.models import Screen, VenueOrganizer

from .models import Show, ShowPrice
from .services import generate_show_seats, EVENT_CATEGORIES

class ShowPriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShowPrice
        fields = ["category", "price"]
        extra_kwargs = {"price": {"min_value": 0}}


class ShowSerializer(serializers.ModelSerializer):
    prices = ShowPriceSerializer(many=True)

    class Meta:
        model = Show
        fields = ["id", "movie", "event", "screen", "start_time", "end_time", "prices"]
        read_only_fields = ["movie"]  # movie shows are added in Django Admin

    def validate(self, data):
        user = self.context["request"].user
        event, screen = data.get("event"), data["screen"]
        if event is None or event.organizer.user_id != user.id:
            raise serializers.ValidationError({"event": "Choose one of your own events."})
        is_venue_owner = (
            screen.venue.owner is not None
            and screen.venue.owner.user_id == user.id
        )

        is_authorized = VenueOrganizer.objects.filter(
            venue=screen.venue,
            organizer__user_id=user.id,
            is_active=True,
        ).exists()

        if not (is_venue_owner or is_authorized):
            raise serializers.ValidationError({
                "screen": "You are not authorized to use this venue."
    })
        if data["start_time"] <= timezone.now():
            raise serializers.ValidationError({"start_time": "Must be in the future."})
        if data["end_time"] <= data["start_time"]:
            raise serializers.ValidationError({"end_time": "Must be after the start time."})

        needed = set(
            screen.categories.filter(
                name__in=EVENT_CATEGORIES
            ).values_list("id", flat=True)
        )
        given = [item["category"].id for item in data["prices"]]
        if len(given) != len(set(given)) or set(given) != needed:
            raise serializers.ValidationError(
                {"prices": "Give exactly one price for each seat category of this screen."}
            )
        return data

    @transaction.atomic
    def create(self, validated_data):
        prices = validated_data.pop("prices")
        # lock this screen so two requests can't create overlapping shows
        Screen.objects.select_for_update().get(pk=validated_data["screen"].pk)
        show = Show(**validated_data)
        try:
            show.clean()
        except DjangoValidationError as error:
            raise serializers.ValidationError({"start_time": error.messages})
        show.save()
        ShowPrice.objects.bulk_create([ShowPrice(show=show, **item) for item in prices])
        generate_show_seats(show)
        return show