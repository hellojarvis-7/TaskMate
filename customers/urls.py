from django.urls import path
from . import views

urlpatterns = [
    path(
        'dashboard/',
        views.dashboard_view,
        name='customer_dashboard'
    ),

    path(
        'profile/',
         views.customer_profile,
         name='customer_profile'
    ),

    path(
        'service/<int:service_id>/providers/',
        views.provider_list,
        name='provider_list'
    ),

    path(
        'service/<int:service_id>/provider/<int:provider_id>/',
        views.provider_detail,
        name='provider_detail'
    ),

    path(
        'service/<int:service_id>/provider/<int:provider_id>/book/',
        views.provider_booking_form,
        name='provider_booking_form'
    ),

    path(
        'book/<int:service_id>/provider/<int:provider_id>/',
        views.book_service,
        name='book_service'
    ),
    path(
        'service/<int:service_id>/open-request/',
        views.open_request_form,
        name='open_request_form'
    ),

    path(
        'service/<int:service_id>/open-request/submit/',
        views.create_open_request,
        name='create_open_request'
    ),

    path(
        'quote/<int:request_id>/accept/',
        views.accept_quote,
        name='accept_quote'
    ),
    path(
        'payment/esewa/success/',
        views.esewa_payment_success,
        name='esewa_payment_success'
    ),
    path(
        'payment/esewa/failure/',
        views.esewa_payment_failure,
        name='esewa_payment_failure'
    ),
    path(
        'payment/khalti/return/',
        views.khalti_payment_return,
        name='khalti_payment_return'
    ),

    path(
        'quote/<int:request_id>/reject/',
        views.reject_quote,
        name='reject_quote'
    ),

    path(
        'review/<int:request_id>/',
        views.submit_review,
        name='submit_review'
    ),
    path(
        'booking/<int:request_id>/cancel/',
        views.cancel_booking,
        name='cancel_booking'
    ),

    path(
        'location/save/',
        views.save_customer_location,
        name='save_customer_location'
    ),
]
