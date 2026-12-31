from .models import ShowSeat


MOVIE_CATEGORIES = {
    "Recliner",
    "Prime Plus",
    "Prime",
    "Classic",
}

EVENT_CATEGORIES = {
    "FanPit Left",
    "FanPit Right",
    "VVIP",
    "VIP",
}


def generate_show_seats(show):
    """
    Generate seats only for categories matching the show type.

    Existing ShowSeat records are preserved.
    """

    if show.movie_id:
        allowed_categories = MOVIE_CATEGORIES

    elif show.event_id:
        allowed_categories = EVENT_CATEGORIES

    else:
        raise ValueError(
            "A show must belong to either a movie or an event."
        )

    seats = show.screen.seats.filter(
        category__name__in=allowed_categories
    )

    ShowSeat.objects.bulk_create(
        [
            ShowSeat(show=show, seat=seat)
            for seat in seats
        ],
        ignore_conflicts=True,
    )