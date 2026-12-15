from math import radians, sin, cos, sqrt, atan2
import json
from decimal import Decimal, InvalidOperation
from datetime import datetime
from django.utils import timezone
from django.http import JsonResponse

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST

from services.models import Category, ServiceListing
from customers.models import ServiceRequest, ServiceRequestPhoto, Review
from django.db.models import Avg, Count
from servicers.models import ProviderProfile
from notifications.models import Notification

def get_valid_appointment_date(value):
    if not value:
        return None

    try:
        appointment_date = datetime.fromisoformat(value)

        if timezone.is_naive(appointment_date):
            appointment_date = timezone.make_aware(
                appointment_date,
                timezone.get_current_timezone()
            )

        if appointment_date <= timezone.now():
            return None

        return appointment_date

    except (ValueError, TypeError):
        return None

def calculate_distance(lat1, lon1, lat2, lon2):
    earth_radius = 6371

    lat1 = radians(float(lat1))
    lon1 = radians(float(lon1))
    lat2 = radians(float(lat2))
    lon2 = radians(float(lon2))

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        sin(dlat / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    )

    c = 2 * atan2(sqrt(a), sqrt(1 - a))

    return round(earth_radius * c, 2)
@login_required
def dashboard_view(request):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    services = ServiceListing.objects.filter(is_active=True)

    history = ServiceRequest.objects.filter(
        customer=request.user
    ).select_related('servicer', 'service').order_by('-request_date')

    for booking in history:
        booking.distance_from_provider = None

        if (
            booking.servicer
            and booking.latitude is not None
            and booking.longitude is not None
            and booking.servicer.latitude is not None
            and booking.servicer.longitude is not None
        ):
            booking.distance_from_provider = calculate_distance(
                booking.latitude,
                booking.longitude,
                booking.servicer.latitude,
                booking.servicer.longitude
            )

    total_bookings = history.count()

    active_bookings = history.filter(
        status__in=['PENDING', 'QUOTED', 'ACCEPTED']
    ).count()

    completed_bookings = history.filter(
        status='COMPLETED'
    ).count()

    cancelled_bookings = history.filter(
        status='CANCELLED'
    ).count()

    return render(request, 'customers/dashboard.html', {
        'services': services,
        'history': history,
        'total_bookings': total_bookings,
        'active_bookings': active_bookings,
        'completed_bookings': completed_bookings,
        'cancelled_bookings': cancelled_bookings
    })

@login_required
@require_POST
def cancel_booking(request, request_id):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    booking = get_object_or_404(
        ServiceRequest,
        id=request_id,
        customer=request.user,
        status__in=['PENDING', 'QUOTED', 'ACCEPTED']
    )

    booking.status = 'CANCELLED'
    booking.save(update_fields=['status'])

    if booking.servicer:
        Notification.objects.create(
            recipient=booking.servicer,
            title='Booking Cancelled',
            message=(
                f'{request.user.username} cancelled the '
                f'{booking.service.name} booking.'
            ),
            link='/servicers/dashboard/'
        )

    return redirect('customer_dashboard')
@login_required
def customer_profile(request):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    if request.method == 'POST':
        profile_picture = request.FILES.get('profile_picture')

        if profile_picture:
            request.user.profile_picture = profile_picture
            request.user.save(update_fields=['profile_picture'])

        return redirect('customer_profile')

    return render(
        request,
        'customers/customer_profile.html'
    )
@login_required
@require_POST
def save_customer_location(request):
    if request.user.role != 'CUSTOMER':
        return JsonResponse(
            {'error': 'Unauthorized'},
            status=403
        )

    try:
        data = json.loads(request.body)

        latitude = Decimal(str(data.get('latitude', '')))
        longitude = Decimal(str(data.get('longitude', '')))

    except (json.JSONDecodeError, InvalidOperation, TypeError, ValueError):
        return JsonResponse(
            {'error': 'Invalid location coordinates.'},
            status=400
        )

    if (
        not latitude.is_finite()
        or not longitude.is_finite()
        or not (-90 <= latitude <= 90)
        or not (-180 <= longitude <= 180)
    ):
        return JsonResponse(
            {'error': 'Location coordinates are out of range.'},
            status=400
        )

    request.user.latitude = latitude
    request.user.longitude = longitude

    request.user.save(update_fields=[
        'latitude',
        'longitude'
    ])

    return JsonResponse({
        'success': True,
        'message': 'Your location has been saved.'
    })

@login_required
def provider_list(request, service_id):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    service = get_object_or_404(
        ServiceListing,
        id=service_id,
        is_active=True
    )

    providers = ProviderProfile.objects.filter(
        offered_services=service,
        user__role='SERVICER',
        user__is_approved=True,
        user__is_blocked=False,
        user__is_active=True
    ).select_related('user').distinct()

    for profile in providers:
        review_data = Review.objects.filter(
            service_request__servicer=profile.user
        ).aggregate(
            average_rating=Avg('rating'),
            review_count=Count('id')
        )

        profile.average_rating = review_data['average_rating']
        profile.review_count = review_data['review_count']

        profile.distance_km = None

        if (
            request.user.latitude is not None
            and request.user.longitude is not None
            and profile.user.latitude is not None
            and profile.user.longitude is not None
        ):
            profile.distance_km = calculate_distance(
                request.user.latitude,
                request.user.longitude,
                profile.user.latitude,
                profile.user.longitude
            )

    # Sort nearest providers first
        # Provider sorting options
    sort_by = request.GET.get('sort', 'nearest')

    if sort_by == 'rating':
        providers = sorted(
            providers,
            key=lambda profile: (
                profile.average_rating is not None,
                profile.average_rating or 0
            ),
            reverse=True
        )

    elif sort_by == 'experience':
        providers = sorted(
            providers,
            key=lambda profile: profile.years_experience,
            reverse=True
        )

    else:
        sort_by = 'nearest'

        if (
            request.user.latitude is not None
            and request.user.longitude is not None
        ):
            providers = sorted(
                providers,
                key=lambda profile: (
                    profile.distance_km is None,
                    profile.distance_km
                    if profile.distance_km is not None
                    else float('inf')
                )
            )

    return render(
        request,
        'customers/provider_list.html',
        {
            'service': service,
            'providers': providers,
            'sort_by': sort_by,
        }
    )


@login_required
def provider_detail(request, service_id, provider_id):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    service = get_object_or_404(
        ServiceListing,
        id=service_id,
        is_active=True
    )

    profile = get_object_or_404(
        ProviderProfile.objects.select_related('user').prefetch_related(
            'offered_services',
            'portfolio_images'
        ),
        user_id=provider_id,
        offered_services=service,
        user__role='SERVICER',
        user__is_approved=True,
        user__is_blocked=False,
        user__is_active=True
    )

    reviews = Review.objects.filter(
        service_request__servicer=profile.user
    ).select_related(
        'service_request__customer'
    ).order_by('-created_at')

    review_data = reviews.aggregate(
        average_rating=Avg('rating'),
        review_count=Count('id')
    )

    profile.average_rating = review_data['average_rating']
    profile.review_count = review_data['review_count']

    return render(
        request,
        'customers/provider_detail.html',
        {
            'service': service,
            'profile': profile,
            'reviews': reviews,
        }
    )


@login_required
def provider_booking_form(request, service_id, provider_id):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    service = get_object_or_404(
        ServiceListing,
        id=service_id,
        is_active=True
    )

    profile = get_object_or_404(
        ProviderProfile.objects.select_related('user'),
        user_id=provider_id,
        offered_services=service,
        user__role='SERVICER',
        user__is_approved=True,
        user__is_blocked=False,
        user__is_active=True
    )

    return render(
        request,
        'customers/book_provider.html',
        {
            'service': service,
            'profile': profile,
        }
    )


@login_required
@require_POST
def book_service(request, service_id, provider_id):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    appointment_date = get_valid_appointment_date(
        request.POST.get('scheduled_date')
    )

    if appointment_date is None:
        return redirect('provider_booking_form', service_id=service_id, provider_id=provider_id)

    service = get_object_or_404(
        ServiceListing,
        id=service_id,
        is_active=True
    )

    provider_profile = get_object_or_404(
        ProviderProfile,
        user_id=provider_id,
        offered_services=service,
        user__role='SERVICER',
        user__is_approved=True,
        user__is_blocked=False,
        user__is_active=True
    )
    # Check provider working availability
    local_appointment = timezone.localtime(appointment_date)

    appointment_day = local_appointment.strftime('%A')
    appointment_time = local_appointment.time().replace(tzinfo=None)

    if (
        not provider_profile.working_days
        or not provider_profile.working_start_time
        or not provider_profile.working_end_time
    ):
        messages.error(
            request,
            'This provider has not configured their working availability yet.'
        )
        return redirect(
            'provider_booking_form',
            service_id=service_id,
            provider_id=provider_id
        )

    if appointment_day not in provider_profile.working_days:
        messages.error(
            request,
            f'This provider does not work on {appointment_day}.'
        )
        return redirect(
            'provider_booking_form',
            service_id=service_id,
            provider_id=provider_id
        )

    if not (
        provider_profile.working_start_time
        <= appointment_time
        < provider_profile.working_end_time
    ):
        messages.error(
            request,
            'Please select a time within the provider working hours.'
        )
        return redirect(
            'provider_booking_form',
            service_id=service_id,
            provider_id=provider_id
        )

    # Prevent double booking
    existing_booking = ServiceRequest.objects.filter(
        servicer=provider_profile.user,
        scheduled_date=appointment_date,
        status__in=['PENDING', 'QUOTED', 'ACCEPTED']
    ).exists()

    if existing_booking:
        messages.error(
            request,
            'This appointment time is already booked. Please choose another time.'
        )
        return redirect(
            'provider_booking_form',
            service_id=service_id,
            provider_id=provider_id
        )
    service_request = ServiceRequest.objects.create(
        customer=request.user,
        servicer=provider_profile.user,
        service=service,
        status='PENDING',
        address=request.POST.get('address', ''),
        latitude=request.POST.get('latitude') or None,
        longitude=request.POST.get('longitude') or None,
        scheduled_date=appointment_date,
        notes=request.POST.get('notes', '')
    )

    for photo in request.FILES.getlist('photos'):
        ServiceRequestPhoto.objects.create(
            service_request=service_request,
            image=photo
        )

    Notification.objects.create(
        recipient=provider_profile.user,
        title='New Service Booking',
        message=(
            f'{request.user.username} has booked your '
            f'{service.name} service.'
        ),
        link='/servicers/dashboard/'
    )

    return redirect('customer_dashboard')


@login_required
def open_request_form(request, service_id):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    service = get_object_or_404(
        ServiceListing,
        id=service_id,
        is_active=True
    )

    return render(
        request,
        'customers/book_open_request.html',
        {'service': service}
    )
@login_required
@require_POST
def create_open_request(request, service_id):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    appointment_date = get_valid_appointment_date(
        request.POST.get('scheduled_date')
    )

    if appointment_date is None:
        return redirect('open_request_form', service_id=service_id)

    service = get_object_or_404(
        ServiceListing,
        id=service_id,
        is_active=True
    )

    service_request = ServiceRequest.objects.create(
        customer=request.user,
        servicer=None,
        service=service,
        status='PENDING',
        address=request.POST.get('address', ''),
        latitude=request.POST.get('latitude') or None,
        longitude=request.POST.get('longitude') or None,
        scheduled_date=appointment_date,
        notes=request.POST.get('notes', '')
    )

    for photo in request.FILES.getlist('photos'):
        ServiceRequestPhoto.objects.create(
            service_request=service_request,
            image=photo
        )

    matching_providers = ProviderProfile.objects.filter(
        offered_services=service,
        user__role='SERVICER',
        user__is_approved=True,
        user__is_blocked=False,
        user__is_active=True
    ).distinct()

    notifications = [
        Notification(
            recipient=provider.user,
            title='New Service Request Available',
            message=(
                f'A customer has requested {service.name}. '
                'Check your dashboard for details.'
            ),
            link='/servicers/dashboard/'
        )
        for provider in matching_providers
    ]

    Notification.objects.bulk_create(notifications)

    return redirect('customer_dashboard')
@login_required
@require_POST
def accept_quote(request, request_id):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    service_request = get_object_or_404(
        ServiceRequest,
        id=request_id,
        customer=request.user,
        status='QUOTED'
    )

    service_request.status = 'ACCEPTED'
    service_request.save(update_fields=['status'])

    if service_request.servicer:
        Notification.objects.create(
            recipient=service_request.servicer,
            title='Quotation Accepted',
            message=(
                f'{request.user.username} accepted your quotation '
                f'for {service_request.service.name}.'
            ),
            link='/servicers/dashboard/'
        )

    return redirect('customer_dashboard')


@login_required
@require_POST
def reject_quote(request, request_id):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    service_request = get_object_or_404(
        ServiceRequest,
        id=request_id,
        customer=request.user,
        status='QUOTED'
    )

    service_request.status = 'REJECTED'
    service_request.save(update_fields=['status'])

    if service_request.servicer:
        Notification.objects.create(
            recipient=service_request.servicer,
            title='Quotation Rejected',
            message=(
                f'{request.user.username} rejected your quotation '
                f'for {service_request.service.name}.'
            ),
            link='/servicers/dashboard/'
        )

    return redirect('customer_dashboard')

@login_required
@require_POST
def submit_review(request, request_id):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    service_request = get_object_or_404(
        ServiceRequest,
        id=request_id,
        customer=request.user,
        status='COMPLETED'
    )

    rating = request.POST.get('rating')
    feedback = request.POST.get('feedback')

    if rating and feedback:
        Review.objects.update_or_create(
            service_request=service_request,
            defaults={
                'rating': rating,
                'feedback': feedback
            }
        )

    return redirect('customer_dashboard')
