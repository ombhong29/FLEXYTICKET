
from datetime import datetime, timedelta, time

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.movies.models import Movie
from apps.events.models import Event
from apps.shows.models import Show, ShowPrice
from apps.shows.services import (
    generate_show_seats,
    MOVIE_CATEGORIES,
    EVENT_CATEGORIES,
)
from apps.venues.models import Screen


class Command(BaseCommand):
    help = "Generate movie and event showtimes for the next 7 days."

    MOVIE_TIMES = [
        time(10, 0),
        time(13, 30),
        time(17, 0),
        time(20, 30),
    ]

    EVENT_TIMES = [
    time(18, 0),
    time(20, 30),
    ]
    DAYS_AHEAD = 14

    
    MOVIE_PRICES = {
    "Regular": 180,
    "Premium": 320,
    "Recliner": 450,
    "Classic": 280,
    "Prime Plus": 350,
    "Prime": 310,
    }

    EVENT_PRICES = {
    "FanPit Left": 500,
    "FanPit Right": 500,
    "VVIP": 800,
    "VIP": 650,
    }


    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Save generated shows. Without this option, preview only.",
        )

    def handle(self, *args, **options):
        self.apply_changes = options["apply"]

        self.stdout.write(
            self.style.WARNING(
                "LIVE MODE: Database changes are enabled."
            )
            if self.apply_changes
            else self.style.SUCCESS(
                "PREVIEW MODE: No database changes will be made."
            )
        )

        self.screens = list(
            Screen.objects.prefetch_related("categories", "seats").order_by("id")
        )

        self.movies = list(
            Movie.objects.filter(is_active=True).order_by("id")
        )

        self.events = list(
            Event.objects.filter(is_published=True).order_by("id")
        )

        self.planned = []
        self.counts = {}
        self.skipped = []

        self.stdout.write(f"\nActive movies: {len(self.movies)}")
        self.stdout.write(f"Published events: {len(self.events)}")
        self.stdout.write(f"Available screens: {len(self.screens)}")

        self.build_schedule()

        self.display_preview()

        if self.apply_changes:
            self.save_schedule()

    def get_title_key(self, title_object, is_event):
        return (
            "event" if is_event else "movie",
            title_object.id,
        )

    def has_existing_session(self, title_object, start_time, is_event):
        filters = {
            "start_time": start_time,
        }

        if is_event:
            filters["event"] = title_object
        else:
            filters["movie"] = title_object

        return Show.objects.filter(**filters).exists()

    def screen_is_available(self, screen, start_time, end_time):
        database_conflict = Show.objects.filter(
            screen=screen,
            is_active=True,
            start_time__lt=end_time,
            end_time__gt=start_time,
        ).exists()

        if database_conflict:
            return False

        for item in self.planned:
            if item["screen"].id != screen.id:
                continue

            if (
                item["start_time"] < end_time
                and item["end_time"] > start_time
            ):
                return False

        return True

    def choose_title(self, titles, is_event, start_time):
        """
        Return eligible titles ordered by their current session count.

        Avoid scheduling the same title twice on one calendar day.
        """

        eligible = []

        for title in titles:
            key = self.get_title_key(title, is_event)
            count = self.counts.get(key, 0)

            if count >= 2:
                continue

            filters = {
                "start_time__date": timezone.localtime(start_time).date(),
                "is_active": True,
                "end_time__gt": timezone.now(),
            }

            if is_event:
                filters["event"] = title
            else:
                filters["movie"] = title

            if Show.objects.filter(**filters).exists():
                continue

            already_planned = any(
                item["title"].id == title.id
                and item["is_event"] == is_event
                and timezone.localtime(
                    item["start_time"]
                ).date() == timezone.localtime(start_time).date()
                for item in self.planned
            )

            if already_planned:
                continue

            eligible.append((count, title))

        eligible.sort(key=lambda item: (item[0], item[1].id))

        return [title for count, title in eligible]
        
    def build_schedule(self):
        """
        Schedule movies and events across both screens.

        Target: two new sessions per title on different days.
        Existing shows and bookings are preserved.
        """

        if not self.screens:
            self.stdout.write(
                self.style.ERROR("No screens are available.")
            )
            return

        local_today = timezone.localdate()
        current_time = timezone.now()

        for movie in self.movies:
            self.counts[self.get_title_key(movie, False)] = (
                Show.objects.filter(
                    movie=movie,
                    is_active=True,
                    end_time__gt=current_time,
                ).count()
            )

        for event in self.events:
            self.counts[self.get_title_key(event, True)] = (
                Show.objects.filter(
                    event=event,
                    is_active=True,
                    end_time__gt=current_time,
                ).count()
            )

        daily_slots = sorted(
            set(self.MOVIE_TIMES + self.EVENT_TIMES)
        )

        for day_offset in range(self.DAYS_AHEAD):
            day = local_today + timedelta(days=day_offset)

            for slot_index, slot in enumerate(daily_slots):
                start_time = self.build_datetime(day, slot)

                if start_time <= current_time + timedelta(hours=1):
                    continue

                if (day_offset + slot_index) % 2 == 0:
                    priority = [False, True]
                else:
                    priority = [True, False]

                # Alternate which screen gets first choice.
                ordered_screens = (
                    self.screens
                    if (day_offset + slot_index) % 2 == 0
                    else list(reversed(self.screens))
                )

                for screen in ordered_screens:

                    if not screen.seats.exists():
                        continue

                    if not screen.categories.exists():
                        continue

                    if not self.screen_is_available(
                        screen,
                        start_time,
                        start_time + timedelta(minutes=1),
                    ):
                        continue

                    for is_event in priority:
                        allowed_times = self.EVENT_TIMES if is_event else self.MOVIE_TIMES

                        if start_time.time().replace(tzinfo=None) not in allowed_times:
                            continue

                        if is_event and screen.venue.name != "MA CINEMA":
                            continue

                        if not is_event and screen.venue.name != "Flexi Cinema":
                            continue

                        titles = self.events if is_event else self.movies

                        scheduled = False

                        for title_object in self.choose_title(
                            titles,
                            is_event,
                            start_time,
                        ):
                            duration = (
                                timedelta(hours=2)
                                if is_event
                                else timedelta(
                                    minutes=title_object.duration_minutes
                                )
                            )

                            end_time = start_time + duration

                            if not self.screen_is_available(
                                screen,
                                start_time,
                                end_time,
                            ):
                                continue

                            try:
                                self.get_title_prices(
                                    title_object,
                                    screen,
                                    is_event,
                                )
                            except ValueError:
                                continue

                            self.planned.append({
                                "title": title_object,
                                "screen": screen,
                                "start_time": start_time,
                                "end_time": end_time,
                                "is_event": is_event,
                                "format": (
                                    None
                                    if is_event
                                    else self.get_movie_format(title_object)
                                ),
                            })

                            key = self.get_title_key(
                                title_object,
                                is_event,
                            )
                            self.counts[key] += 1

                            scheduled = True
                            break

                        if scheduled:
                            break
    def display_preview(self):
        self.stdout.write("\n" + "=" * 65)
        self.stdout.write("SCHEDULE PREVIEW")
        self.stdout.write("=" * 65)

        for item in self.planned:
            title = item["title"]
            screen = item["screen"]

            self.stdout.write(
                f"{item['start_time']:%d-%m-%Y %I:%M %p} | "
                f"{title.title} | "
                f"{screen.name} | "
                f"{'EVENT' if item['is_event'] else 'MOVIE'}"
            )

        self.stdout.write("\n" + "=" * 65)
        self.stdout.write("SUMMARY")
        self.stdout.write("=" * 65)

        self.stdout.write(f"Planned shows: {len(self.planned)}")

        for movie in self.movies:
            count = self.counts.get(
                self.get_title_key(movie, False), 0
            )
            self.stdout.write(
                f"Movie: {movie.title} - {count}/2 sessions"
            )

        for event in self.events:
            count = self.counts.get(
                self.get_title_key(event, True), 0
            )
            self.stdout.write(
                f"Event: {event.title} - {count}/2 sessions"
            )

        if self.skipped:
            self.stdout.write(
                self.style.WARNING(
                    f"\nSkipped scheduling attempts: {len(self.skipped)}"
                )
            )

        incomplete_movies = sum(
            1
            for movie in self.movies
            if self.counts.get(
                self.get_title_key(movie, False), 0
            ) < 2
        )

        incomplete_events = sum(
            1
            for event in self.events
            if self.counts.get(
                self.get_title_key(event, True), 0
            ) < 2
        )

        incomplete = incomplete_movies + incomplete_events

        self.stdout.write(
            f"\nIncomplete movies: {incomplete_movies}"
        )
        self.stdout.write(
            f"Incomplete events: {incomplete_events}"
        )
        self.stdout.write(
            f"Titles with fewer than 2 sessions: {incomplete}"
        )
    def save_schedule(self):
        created = 0

        with transaction.atomic():
            for item in self.planned:
                self.create_scheduled_show(
                    title_object=item["title"],
                    screen=item["screen"],
                    start_time=item["start_time"],
                    end_time=item["end_time"],
                    is_event=item["is_event"],
                    movie_format=item["format"],
                )

                created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"\nSuccessfully created {created} shows."
            )
        )
    
    def get_available_screen(self, start_time, end_time):
        """
        Find a screen without an overlapping active show.
        """
        for screen in Screen.objects.prefetch_related("categories").all():
            conflict = Show.objects.filter(
                screen=screen,
                is_active=True,
                start_time__lt=end_time,
                end_time__gt=start_time,
            ).exists()

            if not conflict:
                return screen

        return None

    def build_datetime(self, day, slot):
        """
        Build an aware datetime using the project's local timezone.
        """
        naive_datetime = datetime.combine(day, slot)
        return timezone.make_aware(
            naive_datetime,
            timezone.get_current_timezone(),
        )

    def get_movie_format(self, movie):
        """
        Use the first supported movie format, or 2D by default.
        """
        supported_formats = dict(Show.Format.choices)

        for movie_format in movie.formats:
            if movie_format in supported_formats:
                return movie_format

        return Show.Format.TWO_D

    def get_default_prices(self, is_event):
        """
        Return default prices for each screen category.
        """
        return self.EVENT_PRICES if is_event else self.MOVIE_PRICES


    def get_title_prices(self, title_object, screen, is_event):
        """
        Reuse existing prices for this movie/event.
        Use defaults only when no existing prices are available.
        """

        existing_prices = ShowPrice.objects.filter(
         show__screen=screen,
         show__movie=title_object if not is_event else None,
         show__event=title_object if is_event else None,
         ).select_related("category").order_by("-show__start_time")

        prices_by_name = {}

        for price in existing_prices:
            if price.category.name not in prices_by_name:
                prices_by_name[price.category.name] = price.price

        defaults = self.get_default_prices(is_event)

        result = []

        allowed_categories = (
            EVENT_CATEGORIES if is_event else MOVIE_CATEGORIES
        )

        categories = screen.categories.filter(
            name__in=allowed_categories,
            seats__isnull=False,
        ).distinct()

        if not categories.exists():
            raise ValueError(
                f"No physical { 'event' if is_event else 'movie' } "
                f"seat categories available on screen {screen.name}."
            )

        result = []

        for category in categories:
            price = prices_by_name.get(category.name)

            if price is None:
                price = defaults.get(category.name)

            if price is None:
                raise ValueError(
                    f"Missing price for category: {category.name}"
                )

            result.append(
                ShowPrice(
                    category=category,
                    price=price,
                )
            )

        return result


    
    @transaction.atomic
    def create_scheduled_show(
        self,
        title_object,
        screen,
        start_time,
        end_time,
        is_event=False,
        movie_format=None,
    ):
        """
        Create one show with prices and seat inventory.
        """

        if is_event:
            show = Show(
                event=title_object,
                screen=screen,
                start_time=start_time,
                end_time=end_time,
                format=Show.Format.TWO_D,
            )
        else:
            show = Show(
                movie=title_object,
                screen=screen,
                start_time=start_time,
                end_time=end_time,
                format=movie_format or Show.Format.TWO_D,
            )

        # Validate scheduling conflicts.
        show.clean()

        # Save the show.
        show.save()

        # Inherit existing prices or use defaults.
        price_objects = self.get_title_prices(
            title_object,
            screen,
            is_event,
        )

        for price_object in price_objects:
            price_object.show = show

        ShowPrice.objects.bulk_create(price_objects)

        # Generate seats for this screen.
        generate_show_seats(show)

        return show
