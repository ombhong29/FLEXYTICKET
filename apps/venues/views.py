from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Venue
from .permissions import IsApprovedOrganizerOrStaff
from .serializers import ScreenInputSerializer, VenueSerializer


class VenueViewSet(  # mixins: only create, list and view
    mixins.CreateModelMixin, mixins.ListModelMixin,
    mixins.RetrieveModelMixin, viewsets.GenericViewSet,
):
    serializer_class = VenueSerializer
    permission_classes = [IsApprovedOrganizerOrStaff]
    search_fields = ["name", "city"]

    def get_queryset(self):
        venues = Venue.objects.prefetch_related("screens__categories")
        if self.request.user.is_staff:
            return venues
        return venues.filter(owner__user=self.request.user)  # only your venues

    def perform_create(self, serializer):
        user = self.request.user
        serializer.save(owner=None if user.is_staff else user.organizer_profile)

    @action(detail=True, methods=["post"])  # /api/venues/1/screens/
    def screens(self, request, pk=None):
        venue = self.get_object()  # 404 if it is not your venue
        serializer = ScreenInputSerializer(data=request.data, context={"venue": venue})
        serializer.is_valid(raise_exception=True)
        screen = serializer.save()
        return Response(
            {
                "screen_id": screen.id,
                "seats_created": screen.seats.count(),
                "categories": list(screen.categories.values("id", "name")),
            },
            status=status.HTTP_201_CREATED,
        )