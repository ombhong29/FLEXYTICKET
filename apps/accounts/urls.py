from django.urls import path
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

from . import views


urlpatterns = [
    # Authentication APIs
    path("register/", views.RegisterView.as_view()),
    path("login/", TokenObtainPairView.as_view()),
    path("refresh/", TokenRefreshView.as_view()),

    # Website logout
    path("logout/", views.logout_view, name="logout"),

    # City selection
    path("set-city/", views.set_city, name="set-city"),

    # Profile APIs
    path("me/", views.ProfileView.as_view()),
    path("organizer/profile/", views.OrganizerProfileView.as_view()),

    # Registration page
    path("signup/", views.register_page, name="register"),
]