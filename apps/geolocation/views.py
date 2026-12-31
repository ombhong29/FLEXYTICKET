import json
import math

from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect

from .models import CityBoundary
from .services import is_point_inside_geojson

from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.cache import cache
@require_POST
@csrf_protect
def detect_city(request):
    try:
        data = json.loads(request.body)

        latitude = float(data.get("latitude"))
        longitude = float(data.get("longitude"))

        if not math.isfinite(latitude) or not math.isfinite(longitude):
            raise ValueError

        if not -90 <= latitude <= 90:
            raise ValueError

        if not -180 <= longitude <= 180:
            raise ValueError

    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse(
            {"success": False, "message": "Invalid coordinates."},
            status=400,
        )

    boundaries = CityBoundary.objects.filter(is_active=True)

    for boundary in boundaries:
        try:
            if is_point_inside_geojson(
                longitude,
                latitude,
                boundary.boundary_geojson,
            ):
                request.session["selected_city"] = boundary.city_name
                request.session.modified = True

                return JsonResponse({
                    "success": True,
                    "city": boundary.city_name,
                    "message": "City detected successfully.",
                })

        except (ValueError, TypeError, KeyError, IndexError):
            continue

    return JsonResponse(
        {
            "success": False,
            "message": "Your location is outside our supported city boundaries.",
        },
        status=404,
    )
@require_POST
@csrf_protect
def reverse_geocode(request):
    try:
        data = json.loads(request.body)

        latitude = float(data.get("latitude"))
        longitude = float(data.get("longitude"))

        if not math.isfinite(latitude) or not math.isfinite(longitude):
            raise ValueError

        if not -90 <= latitude <= 90:
            raise ValueError

        if not -180 <= longitude <= 180:
            raise ValueError

    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({
            "success": False,
            "message": "Invalid coordinates.",
        }, status=400)

    # Cache results for 24 hours
    cache_key = (
    f"reverse_geocode_debug_{latitude:.5f}_{longitude:.5f}"
    )

    cached_result = cache.get(cache_key)

    if cached_result is not None:
        return JsonResponse(cached_result)

    # Public Nominatim usage: limit requests to one per second
    if not cache.add("nominatim_request_lock", True, timeout=1):
        return JsonResponse({
            "success": False,
            "message": "Please wait before trying again.",
        }, status=429)

    params = urlencode({
        "lat": latitude,
        "lon": longitude,
        "format": "jsonv2",
        "addressdetails": 1,
        "zoom": 16,
    })

    url = (
        "https://nominatim.openstreetmap.org/reverse?"
        + params
    )

    try:
        req = Request(
            url,
            headers={
                "User-Agent": "FlexiTicket/1.0"
            },
        )

        with urlopen(req, timeout=10) as response:
            result = json.loads(response.read().decode("utf-8"))

        address = result.get("address", {})

        locality = (
            address.get("neighbourhood")
            or address.get("suburb")
            or address.get("quarter")
            or address.get("city_district")
            or address.get("residential")
            or address.get("hamlet")
            or address.get("village")
        )

        response_data = {
            "success": True,
            "locality": locality,
            "message": "Location lookup completed.",
        }

        cache.set(cache_key, response_data, timeout=86400)

        return JsonResponse(response_data)

    except (HTTPError, URLError, TimeoutError, ValueError) as error:
        print("Reverse geocoding error:", error)

        return JsonResponse({
            "success": False,
            "locality": None,
            "message": "Could not identify your locality.",
        }, status=502)