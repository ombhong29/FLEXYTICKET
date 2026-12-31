from django.shortcuts import get_object_or_404, redirect, render

from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from .forms import RegisterForm
from .models import OrganizerProfile
from .permissions import IsOrganizer
from .serializers import OrganizerProfileSerializer, ProfileSerializer, RegisterSerializer
from django.contrib.auth import logout

def logout_view(request):
    if request.method == "POST":
        logout(request)
    
    return redirect("/")

class RegisterView(generics.CreateAPIView):  # POST creates a record
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]  # no login needed to sign up

class ProfileView(generics.RetrieveUpdateAPIView):  # GET and PATCH
    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user  # only ever your own profile


class OrganizerProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = OrganizerProfileSerializer
    permission_classes = [IsOrganizer]

    def get_object(self):
        return get_object_or_404(OrganizerProfile, user=self.request.user)


def register_page(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = RegisterForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect("login")
    else:
        form = RegisterForm()

    return render(
        request,
        "accounts/register.html",
        {"form": form},
    )

def set_city(request):
    if request.method == "GET":
        city = request.GET.get("city", "").strip()

        if city:
            request.session["selected_city"] = city

    return redirect("/")