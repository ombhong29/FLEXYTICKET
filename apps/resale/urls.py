from django.urls import path
from . import views

urlpatterns = [
    path(
        "",
        views.resale_marketplace,
        name="resale-marketplace",
    ),

    path(
        "create/<int:booking_seat_id>/",
        views.create_resale_listing,
        name="create-resale-listing",
    ),

    path(
        "cancel/<int:listing_id>/",
        views.cancel_resale_listing,
        name="cancel-resale-listing",
    ),

    # Resale payment APIs
    path(
        "api/create-order/",
        views.CreateResaleOrderView.as_view(),
        name="resale-create-order",
    ),

    path(
        "api/verify-payment/",
        views.VerifyResalePaymentView.as_view(),
        name="resale-verify-payment",
    ),

    path(
    "buy/<int:listing_id>/",
    views.resale_buy,
    name="resale-buy",
    ),

    path(
    "update-price/<int:listing_id>/",
    views.update_resale_price,
    name="update-resale-price",
    ),
]