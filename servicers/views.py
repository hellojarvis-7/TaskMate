
from decimal import Decimal, InvalidOperation

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db import transaction
from django.utils import timezone

from customers.models import ServiceRequest, Review, Payment
from notifications.models import Notification

from math import radians, sin, cos, sqrt, atan2

from .models import ProviderProfile, ProviderPortfolioImage
from .forms import ProviderProfileForm, ProviderPortfolioImageForm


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

def provider_is_authorized(user):
    return (
        user.is_authenticated
        and user.role == 'SERVICER'
        and user.is_approved
        and not user.is_blocked
        and user.is_active
    )


@login_required
def dashboard_view(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    assigned_jobs = ServiceRequest.objects.filter(
        servicer=request.user
    ).order_by('-request_date')

    open_jobs = ServiceRequest.objects.filter(
        status='PENDING',
        servicer__isnull=True
    ).order_by('-request_date')

    reviews = Review.objects.filter(
        service_request__servicer=request.user
    ).order_by('-created_at')

    provider_lat = request.user.latitude
    provider_lon = request.user.longitude

    for job in list(assigned_jobs) + list(open_jobs):
        job.distance_from_customer = None

        if (
            provider_lat is not None
            and provider_lon is not None
            and job.latitude is not None
            and job.longitude is not None
        ):
            job.distance_from_customer = calculate_distance(
                provider_lat,
                provider_lon,
                job.latitude,
                job.longitude
            )

    profile = ProviderProfile.objects.filter(
        user=request.user
    ).first()

    return render(request, 'servicers/dashboard.html', {
        'assigned_jobs': assigned_jobs,
        'open_jobs': open_jobs,
        'reviews': reviews,
        'profile': profile,
    })
@login_required
def provider_profile_view(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    profile, created = ProviderProfile.objects.get_or_create(
        user=request.user
    )

    return render(request, 'servicers/provider_profile.html', {
        'profile': profile,
        'active_page': 'profile',
        'page_title': 'My Profile',
        'page_subtitle': 'View your professional information and services.',
    })


@login_required
def provider_portfolio_view(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    profile, created = ProviderProfile.objects.get_or_create(
        user=request.user
    )

    portfolio_images = profile.portfolio_images.all().order_by('-uploaded_at')

    return render(request, 'servicers/provider_portfolio.html', {
        'profile': profile,
        'portfolio_images': portfolio_images,
        'active_page': 'portfolio',
        'page_title': 'My Portfolio',
        'page_subtitle': 'Showcase your completed work.',
    })


@login_required
def provider_jobs_view(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    assigned_jobs = ServiceRequest.objects.filter(
        servicer=request.user
    ).prefetch_related('payments').order_by('-request_date')

    provider_lat = request.user.latitude
    provider_lon = request.user.longitude

    for job in assigned_jobs:
        job.distance_from_customer = None

        if (
            provider_lat is not None
            and provider_lon is not None
            and job.latitude is not None
            and job.longitude is not None
        ):
            job.distance_from_customer = calculate_distance(
                provider_lat,
                provider_lon,
                job.latitude,
                job.longitude
            )

    return render(request, 'servicers/provider_jobs.html', {
        'assigned_jobs': assigned_jobs,
        'active_page': 'jobs',
        'page_title': 'My Jobs',
        'page_subtitle': 'Manage your assigned customer jobs.',
    })


@login_required
def provider_open_requests_view(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    open_jobs = ServiceRequest.objects.filter(
        status='PENDING',
        servicer__isnull=True
    ).order_by('-request_date')

    provider_lat = request.user.latitude
    provider_lon = request.user.longitude

    for job in open_jobs:
        job.distance_from_customer = None

        if (
            provider_lat is not None
            and provider_lon is not None
            and job.latitude is not None
            and job.longitude is not None
        ):
            job.distance_from_customer = calculate_distance(
                provider_lat,
                provider_lon,
                job.latitude,
                job.longitude
            )

    return render(request, 'servicers/provider_open_requests.html', {
        'open_jobs': open_jobs,
        'active_page': 'open_requests',
        'page_title': 'Open Requests',
        'page_subtitle': 'Find available customer service requests.',
    })


@login_required
def provider_reviews_view(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    reviews = Review.objects.filter(
        service_request__servicer=request.user
    ).order_by('-created_at')

    return render(request, 'servicers/provider_reviews.html', {
        'reviews': reviews,
        'active_page': 'reviews',
        'page_title': 'Customer Reviews',
        'page_subtitle': 'Read feedback from your customers.',
    })


@login_required
def provider_location_view(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    return render(request, 'servicers/provider_location.html', {
        'active_page': 'location',
        'page_title': 'My Location',
        'page_subtitle': 'Manage your service location.',
    })

@login_required
@require_POST
def claim_open_request(request, job_id):
    if not provider_is_authorized(request.user):
        return redirect('home')

    job = get_object_or_404(
        ServiceRequest,
        id=job_id,
        status='PENDING',
        servicer__isnull=True
    )

    if not ProviderProfile.objects.filter(
        user=request.user,
        offered_services=job.service
    ).exists():
        messages.error(
            request,
            'You cannot claim this request because you do not offer this service.'
        )
        return redirect('provider_open_requests')

    updated = ServiceRequest.objects.filter(
        id=job_id,
        status='PENDING',
        servicer__isnull=True
    ).update(servicer=request.user)

    if updated == 0:
        messages.error(
            request,
            'This request has already been claimed by another provider.'
        )
    else:
        messages.success(
            request,
            'You have successfully claimed this service request.'
        )

        Notification.objects.create(
            recipient=job.customer,
            title='Provider Assigned',
            message=(
                f'{request.user.username} has accepted your '
                f'{job.service.name} service request.'
            ),
            link='/customers/dashboard/'
        )

    return redirect('provider_open_requests')

@login_required
@require_POST
def send_quote(request, job_id):
    if not provider_is_authorized(request.user):
        return redirect('home')

    job = get_object_or_404(
        ServiceRequest,
        id=job_id,
        status='PENDING',
        servicer=request.user
    )

    try:
        amount = Decimal(request.POST.get('quote_amount', ''))
    except (InvalidOperation, TypeError):
        messages.error(request, 'Please enter a valid quotation amount.')
        return redirect('provider_jobs')

    explanation = request.POST.get(
        'quote_explanation', ''
    ).strip()

    if not amount.is_finite() or amount <= 0:
        messages.error(
            request,
            'Quotation amount must be greater than zero.'
        )
        return redirect('provider_jobs')

    if not explanation:
        messages.error(
            request,
            'Please explain your quotation.'
        )
        return redirect('provider_jobs')

    job.quote_amount = amount
    job.quote_explanation = explanation
    job.status = 'QUOTED'

    job.save(update_fields=[
        'quote_amount',
        'quote_explanation',
        'status'
    ])
    Notification.objects.create(
        recipient=job.customer,
        title='New Quotation Received',
        message=(
            f'{request.user.username} sent you a quotation '
            f'for {job.service.name}. '
            f'Amount: Rs. {amount}'
        ),
        link='/customers/dashboard/'
    )

    messages.success(
        request,
        'Your quotation has been sent to the customer.'
    )

    return redirect('provider_jobs')


@login_required
@require_POST
def complete_job(request, job_id):
    if not provider_is_authorized(request.user):
        return redirect('home')

    job = get_object_or_404(
        ServiceRequest,
        id=job_id,
        servicer=request.user,
        status='ACCEPTED'
    )

    job.status = 'COMPLETED'
    job.save(update_fields=['status'])

    Notification.objects.create(
        recipient=job.customer,
        title='Service Completed',
        message=(
            f'{request.user.username} has completed your '
            f'{job.service.name} service.'
        ),
        link='/customers/dashboard/'
    )

    return redirect('provider_jobs')


@login_required
@require_POST
def confirm_cash_payment(request, payment_id):
    if not provider_is_authorized(request.user):
        return redirect('home')

    with transaction.atomic():
        payment_ref = get_object_or_404(
            Payment.objects.filter(
                service_request__servicer=request.user,
                service_request__status='COMPLETED',
                method=Payment.Method.CASH,
                status=Payment.Status.PENDING,
            ),
            id=payment_id,
        )
        service_request = get_object_or_404(
            ServiceRequest.objects.select_for_update(),
            id=payment_ref.service_request_id,
            servicer=request.user,
            status='COMPLETED',
        )
        payment = get_object_or_404(
            Payment.objects.select_for_update(),
            id=payment_id,
            service_request=service_request,
            method=Payment.Method.CASH,
            status=Payment.Status.PENDING,
        )
        if Payment.objects.filter(
            service_request=service_request,
            status=Payment.Status.COMPLETED,
        ).exists():
            messages.warning(request, 'A payment has already been confirmed for this job.')
            return redirect('provider_jobs')

        payment.status = Payment.Status.COMPLETED
        payment.completed_at = timezone.now()
        payment.save(update_fields=['status', 'completed_at', 'updated_at'])

    messages.success(request, 'Cash payment received and recorded.')
    return redirect('provider_jobs')


@login_required
@require_POST
def save_provider_location(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    try:
        latitude = Decimal(request.POST.get('latitude', ''))
        longitude = Decimal(request.POST.get('longitude', ''))
    except (InvalidOperation, TypeError):
        messages.error(request, 'Invalid location coordinates.')
        return redirect('provider_location')

    if (
        not latitude.is_finite()
        or not longitude.is_finite()
        or not (-90 <= latitude <= 90)
        or not (-180 <= longitude <= 180)
    ):
        messages.error(request, 'Location coordinates are out of range.')
        return redirect('provider_location')

    request.user.latitude = latitude
    request.user.longitude = longitude
    request.user.location_address = request.POST.get(
        'location_address', ''
    ).strip()

    request.user.save(update_fields=[
        'latitude',
        'longitude',
        'location_address'
    ])

    messages.success(request, 'Your location has been saved successfully.')
    return redirect('provider_location')

@login_required
def edit_provider_profile(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    profile, created = ProviderProfile.objects.get_or_create(
        user=request.user
    )

    if request.method == 'POST':
        form = ProviderProfileForm(
            request.POST,
            request.FILES,
            instance=profile
        )

        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Your professional profile has been updated successfully.'
            )
            return redirect('provider_profile')
    else:
        form = ProviderProfileForm(instance=profile)

    return render(
        request,
        'servicers/edit_profile.html',
        {
            'form': form,
            'profile': profile,
            'active_page': 'edit_profile',
            'page_title': 'Edit Profile',
            'page_subtitle': 'Update your professional information.',
        }
    )
@login_required
def upload_portfolio_image(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    profile, created = ProviderProfile.objects.get_or_create(
        user=request.user
    )

    if request.method == 'POST':
        form = ProviderPortfolioImageForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():
            portfolio_image = form.save(commit=False)
            portfolio_image.profile = profile
            portfolio_image.save()

            messages.success(
                request,
                'Portfolio image uploaded successfully.'
            )
            return redirect('provider_portfolio')
    else:
        form = ProviderPortfolioImageForm()

    return render(
        request,
        'servicers/upload_portfolio.html',
        {
            'form': form,
            'profile': profile,
            'active_page': 'portfolio',
            'page_title': 'Upload Portfolio Image',
            'page_subtitle': 'Showcase your completed work.',
        }
    )
