from rest_framework import serializers

from .models import Booking


class BookingCreateSerializer(serializers.Serializer):
    show = serializers.IntegerField()
    seat_ids = serializers.ListField(child=serializers.IntegerField(), allow_empty=False, max_length=10)


class BookingSerializer(serializers.ModelSerializer):
    seats = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = ["id", "show", "status", "total_amount", "expires_at", "created_at", "seats"]

    def get_seats(self, booking):
        return [f"{bs.show_seat.seat.row}{bs.show_seat.seat.number}" for bs in booking.booking_seats.all()]

class RescheduleBookingSerializer(serializers.Serializer):
    new_show = serializers.IntegerField()
    seat_ids = serializers.ListField(
        child=serializers.IntegerField(),
        allow_empty=False,
        max_length=10
    )
