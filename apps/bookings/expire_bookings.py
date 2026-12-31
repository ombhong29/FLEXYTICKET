from django.core.management.base import BaseCommand

from apps.bookings.services import expire_stale_bookings


class Command(BaseCommand):
    help = "Release seats of unpaid bookings whose hold time has ended."

    def handle(self, *args, **options):
        self.stdout.write(f"Expired {expire_stale_bookings()} booking(s).")