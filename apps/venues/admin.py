from django.contrib import admin

from .models import Screen, Seat, SeatCategory, Venue

admin.site.register(Venue)
admin.site.register(Screen)
admin.site.register(SeatCategory)
admin.site.register(Seat)