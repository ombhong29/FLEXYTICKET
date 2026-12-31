from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.events.views import CategoryViewSet, EventViewSet
from apps.experiences.views import discover
from apps.movies.views import MovieViewSet
from django.contrib.auth import views as auth_views
from apps.shows.views import ShowViewSet, seat_layout
from apps.venues.views import VenueViewSet
from django.contrib.auth.views import LoginView, LogoutView
from apps.bookings.views import BookingViewSet, my_bookings, guest_hold
from apps.payments.views import CreateOrderView, VerifyPaymentView, WebhookView, checkout
from apps.movies.views import movie_detail, movie_list, movie_showtimes
from apps.accounts.views import register_page
from apps.bookings.views import (
    BookingViewSet,
    my_bookings,
    reschedule_page,
    reschedule_seats,
)
from apps.events.views import (
    event_list,
    event_detail,
    event_ticket_selection,
)
from apps.dashboard.views import home, set_city
# Create router



router = DefaultRouter()

router.register("bookings", BookingViewSet, basename="booking")   # with the router lines
# Register ViewSets
router.register("movies", MovieViewSet, basename="movie")
router.register("categories", CategoryViewSet, basename="category")
router.register("events", EventViewSet, basename="event")
router.register("venues", VenueViewSet, basename="venue")
router.register("shows", ShowViewSet, basename="show")

urlpatterns = [
    path("admin/", admin.site.urls),


    # inside urlpatterns
    path("shows/<int:show_id>/seats/", seat_layout),
   
    # Authentication APIs
    path("api/auth/", include("apps.accounts.urls")),

    

    # Guest seat holding API
    path(
        "api/bookings/guest-hold/",
        guest_hold,
        name="guest_hold",
    ),

    # Movies, Categories and Events APIs
    path("api/", include(router.urls)),

    # Discover page
    path("discover/", discover, name="discover"),
    path("api/payments/create-order/", CreateOrderView.as_view()),
    path("api/payments/verify/", VerifyPaymentView.as_view()),
    path("api/payments/webhook/", WebhookView.as_view()),
    path("checkout/<int:booking_id>/", checkout),

    path(
    "login/",
    LoginView.as_view(template_name="accounts/login.html"),
    name="login",
    ),
    path(
    "logout/",
    LogoutView.as_view(),
    name="logout",
    ),

   path("", home, name="home"),

   path("movies/<int:movie_id>/", movie_detail, name="movie-detail"),

   path(
    "movies/<int:movie_id>/shows/",
    movie_showtimes,
    name="movie-showtimes",
    ),

   path("movies/", movie_list, name="movie-list"),

   path("events/", event_list, name="event-list"),

   path("events/<int:event_id>/", event_detail, name="event-detail"),

   path(
    "events/<int:event_id>/shows/<int:show_id>/tickets/",
    event_ticket_selection,
    name="event-ticket-selection",
    ),

   

    path("dashboard/",include("apps.dashboard.urls"),),

    path("register/", register_page, name="register"),

    path("my-bookings/", my_bookings, name="my-bookings"),

    path("booking/<int:booking_id>/reschedule/", reschedule_page, name="reschedule-page",),

    path("booking/<int:booking_id>/reschedule/<int:show_id>/seats/", reschedule_seats, name="reschedule-seats",),

    path("feedback/", include("apps.feedback.urls")),

    path("resale/", include("apps.resale.urls")),
    
    path("set-city/", set_city, name="set-city"),
    
    path("geolocation/", include("apps.geolocation.urls")),

    path(
    "api/bookings/guest-hold/",
    guest_hold,
    name="guest_hold",
    ),
]


# Serve uploaded images during development
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )