
import mimetypes
import os
from decimal import Decimal, InvalidOperation

from django.db.models import Avg, Count
from django.http import FileResponse, Http404
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db import transaction
from django.utils import timezone
from django.utils.http import content_disposition_header
from django.contrib.auth import get_user_model
from django.urls import reverse

from customers.models import ServiceRequest, Review, Payment
from notifications.models import Notification

from taskmates.location import calculate_distance, location_data, point, save_location

from .models import (
    ProviderProfile,
    ProviderServiceDocument,
    ProviderVerificationDocument,
)
from .forms import AvailabilityForm, ProviderProfileForm


def provider_is_authorized(user):
    return (
        user.is_authenticated
        and user.role == 'SERVICER'
        and not user.is_blocked
        and user.is_active
    )


def provider_is_approved(user):
    return ProviderProfile.objects.filter(
        user=user,
        application_status=ProviderProfile.ApplicationStatus.APPROVED,
    ).exists()


def provider_service_is_approved(user, service):
    return ProviderServiceDocument.objects.filter(
        provider__user=user,
        provider__application_status=ProviderProfile.ApplicationStatus.APPROVED,
        service=service,
        status=ProviderServiceDocument.Status.APPROVED,
    ).exists()


@login_required
def dashboard_view(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    profile, _created = ProviderProfile.objects.get_or_create(user=request.user)
    if provider_is_approved(request.user):
        assigned_jobs = ServiceRequest.objects.filter(
            servicer=request.user,
            service__provider_documents__provider=profile,
            service__provider_documents__status=ProviderServiceDocument.Status.APPROVED,
        ).select_related('service', 'customer').order_by('-request_date')
    else:
        assigned_jobs = ServiceRequest.objects.none()

    reviews = Review.objects.filter(
        service_request__servicer=request.user
    ).select_related('service_request__customer').order_by('-created_at')
    total_reviews = reviews.count()

    status_counts = {
        row['status']: row['count']
        for row in assigned_jobs.values('status').annotate(count=Count('id'))
    }
    total_assigned_jobs = sum(status_counts.values())
    status_labels = dict(ServiceRequest.STATUS_CHOICES)
    job_statuses = [
        {
            'label': status_labels.get(status, status.title()),
            'count': count,
            'percentage': round(count * 100 / total_assigned_jobs) if total_assigned_jobs else 0,
        }
        for status, count in status_counts.items()
    ]

    recent_activity = [
        {
            'kind': 'booking',
            'date': job.request_date,
            'title': f'{job.service.name} booking',
            'detail': f'{job.get_status_display()} · {job.customer.username}',
        }
        for job in assigned_jobs[:5]
    ]
    recent_activity.extend(
        {
            'kind': 'review',
            'date': review.created_at,
            'title': f'{review.rating}-star customer review',
            'detail': review.feedback,
        }
        for review in reviews[:5]
    )
    recent_activity.sort(key=lambda activity: activity['date'], reverse=True)

    selected_service_ids = set(
        profile.offered_services.values_list('pk', flat=True)
    )
    documented_service_ids = set(
        profile.service_documents.values_list('service_id', flat=True)
    )
    required_profile_items = (
        bool(request.user.get_full_name().strip()),
        bool(request.user.email),
        bool(request.user.phone_number),
        bool(request.user.location_address),
        bool(profile.city),
        bool(profile.professional_title),
        bool(profile.bio),
        bool(profile.profile_photo),
        bool(selected_service_ids),
        bool(selected_service_ids) and selected_service_ids.issubset(documented_service_ids),
    )
    profile_completion = round(
        sum(required_profile_items) * 100 / len(required_profile_items)
    )

    return render(request, 'servicers/dashboard.html', {
        'awaiting_quotes': assigned_jobs.filter(status='PENDING'),
        'assigned_jobs': assigned_jobs,
        'recent_activity': recent_activity[:5],
        'job_statuses': job_statuses,
        'average_rating': reviews.aggregate(value=Avg('rating'))['value'],
        'review_count': total_reviews,
        'total_bookings': total_assigned_jobs,
        'active_bookings': sum(
            status_counts.get(status, 0)
            for status in ('PENDING', 'QUOTED', 'ACCEPTED')
        ),
        'completed_bookings': status_counts.get('COMPLETED', 0),
        'greeting_name': request.user.first_name or request.user.username,
        'profile': profile,
        'profile_completion': profile_completion,
        'application_status': profile.get_application_status_display(),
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
        'provider_display_user': request.user,
        'service_documents': profile.service_documents.select_related('service'),
        'verification_documents': profile.verification_documents.all(),
        'active_page': 'profile',
        'page_title': 'My Profile',
        'page_subtitle': 'View your professional information and services.',
    })

@login_required
def provider_jobs_view(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    profile, _created = ProviderProfile.objects.get_or_create(user=request.user)
    application_approved = provider_is_approved(request.user)
    if application_approved:
        assigned_jobs = ServiceRequest.objects.filter(
            servicer=request.user,
            service__provider_documents__provider=profile,
            service__provider_documents__status=ProviderServiceDocument.Status.APPROVED,
        ).prefetch_related('payments').order_by('-request_date').distinct()
    else:
        assigned_jobs = ServiceRequest.objects.none()

    provider_lat = request.user.latitude
    provider_lon = request.user.longitude

    for job in assigned_jobs:
        job.can_view_address = job.status == 'ACCEPTED'
        job.service_pin = point(job) if job.can_view_address and job.share_booking_location else None
        job.distance_from_customer = None

        if (
            job.share_booking_location and job.status in ('PENDING', 'QUOTED', 'ACCEPTED')
            and provider_lat is not None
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
            if not job.can_view_address:
                job.distance_from_customer = round(job.distance_from_customer, 1)

    return render(request, 'servicers/provider_jobs.html', {
        'assigned_jobs': assigned_jobs,
        'active_page': 'jobs',
        'page_title': 'Manage Bookings',
        'application_approved': application_approved,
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
        'provider_display_user': request.user,
        'active_page': 'location',
        'page_title': 'My Location',
        'page_subtitle': 'Manage your service location.',
        'service_pin': point(request.user),
        'radius': ProviderProfile.objects.filter(user=request.user).values_list('service_radius_km', flat=True).first(),
    })

@login_required
@require_POST
@transaction.atomic
def send_quote(request, job_id):
    if not provider_is_authorized(request.user):
        return redirect('home')
    if not provider_is_approved(request.user):
        messages.info(request, 'Your application must be approved before managing bookings.')
        return redirect('provider_profile')

    job = get_object_or_404(
        ServiceRequest.objects.select_for_update(),
        id=job_id,
        status='PENDING',
        servicer=request.user
    )
    if not provider_service_is_approved(request.user, job.service):
        raise Http404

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
        link=reverse('customer_dashboard') + f'?event={job.pk}-{job.status}#booking-{job.pk}'
    )

    messages.success(
        request,
        'Your quotation has been sent to the customer.'
    )

    return redirect('provider_jobs')


@login_required
@require_POST
@transaction.atomic
def complete_job(request, job_id):
    if not provider_is_authorized(request.user):
        return redirect('home')
    if not provider_is_approved(request.user):
        messages.info(request, 'Your application must be approved before managing bookings.')
        return redirect('provider_profile')

    job = get_object_or_404(
        ServiceRequest.objects.select_for_update(),
        id=job_id,
        servicer=request.user,
        status='ACCEPTED'
    )
    if not provider_service_is_approved(request.user, job.service):
        raise Http404

    job.status = 'COMPLETED'
    job.save(update_fields=['status'])

    Notification.objects.create(
        recipient=job.customer,
        title='Service Completed',
        message=(
            f'{request.user.username} has completed your '
            f'{job.service.name} service. Open your bill and confirm after paying in cash.'
        ),
        link=reverse('customer_dashboard') + f'?event={job.pk}-completed#booking-{job.pk}'
    )

    return redirect('provider_jobs')


@login_required
def provider_payments(request):
    if not provider_is_authorized(request.user):
        return redirect('home')
    payments = Payment.objects.filter(
        service_request__servicer=request.user,
        status=Payment.Status.COMPLETED,
    ).select_related('service_request__service', 'service_request__customer').order_by('-updated_at')
    return render(request, 'servicers/payments.html', {
        'payments': payments, 'active_page': 'payments', 'page_title': 'Payments',
    })


@login_required
@require_POST
def save_provider_location(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    try:
        values = location_data(request.POST)
        # Editing just the address or radius does not refresh an old GPS fix.
        if (request.POST.get('pin_unchanged') == '1'
                and request.user.latitude == values['latitude']
                and request.user.longitude == values['longitude']):
            values = {}
        radius = int(request.POST['radius']) if request.POST.get('radius') else None
        if radius is not None and not 1 <= radius <= 500:
            raise ValueError('Choose a radius between 1 and 500 km.')
        address = request.POST.get('location_address', '').strip()
        if len(address) > 255:
            raise ValueError('Please shorten the address.')
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect('provider_location')
    with transaction.atomic():
        profile, _ = ProviderProfile.objects.get_or_create(user=request.user)
        profile.service_radius_km = radius
        profile.save(update_fields=['service_radius_km'])
        save_location(request.user, dict(values, location_address=address))
    messages.success(request, 'Your location has been saved successfully.')
    return redirect('provider_location')

@login_required
def edit_provider_profile(request):
    if not provider_is_authorized(request.user):
        return redirect('home')

    profile, _created = ProviderProfile.objects.get_or_create(user=request.user)
    if profile.application_status == ProviderProfile.ApplicationStatus.PENDING:
        messages.info(request, 'Your application is under review and cannot be changed right now.')
        return redirect('provider_profile')

    saving_hours = request.method == 'POST' and request.POST.get('action') == 'save_availability'
    availability = AvailabilityForm(request.POST if saving_hours else None, instance=profile)
    if saving_hours:
        if availability.is_valid():
            availability.save(commit=False).save(update_fields=AvailabilityForm.Meta.fields)
            messages.success(request, 'Working availability saved.')
            return redirect('provider_profile')
        form = ProviderProfileForm(instance=profile)
    elif request.method == 'POST':
        submitting = request.POST.get('action') == 'submit_application'
        if (
            profile.application_status == ProviderProfile.ApplicationStatus.APPROVED
            and not submitting
        ):
            messages.error(
                request,
                'Changes to an approved provider profile must be submitted for review.',
            )
            return redirect('provider_profile')
        form = ProviderProfileForm(
            request.POST,
            request.FILES,
            instance=profile,
            require_service_documents=submitting,
        )

        if form.is_valid():
            with transaction.atomic():
                profile = form.save(commit=False)
                profile.save()
                form.save_m2m()
                form.save_user()
                custom_services = form.save_custom_services()
                if custom_services:
                    profile.offered_services.add(*custom_services)
                _save_service_documents(
                    form,
                    profile,
                    submitting,
                    custom_services,
                )

                if submitting:
                    profile.application_status = ProviderProfile.ApplicationStatus.PENDING
                    profile.application_rejection_reason = ''
                    profile.application_submitted_at = timezone.now()
                    profile.application_reviewed_at = None
                    profile.application_reviewed_by = None
                    profile.save(update_fields=(
                        'application_status',
                        'application_rejection_reason',
                        'application_submitted_at',
                        'application_reviewed_at',
                        'application_reviewed_by',
                    ))
                    request.user.is_approved = False
                    request.user.save(update_fields=('is_approved',))
                    pending_applications_url = (
                        reverse('admin:servicers_providerprofile_changelist')
                        + '?application_status__exact=PENDING'
                    )
                    applicant_name = (
                        profile.user.get_full_name().strip()
                        or profile.user.get_username()
                    )
                    Notification.objects.bulk_create(
                        Notification(
                            recipient=administrator,
                            title='Provider application submitted',
                            message=f'{applicant_name} submitted an application for review.',
                            link=pending_applications_url,
                        )
                        for administrator in get_user_model().objects.filter(
                            is_staff=True,
                            is_active=True,
                        )
                    )

            messages.success(
                request,
                'Your application has been submitted for administrator review.'
                if submitting
                else 'Your profile draft has been saved.',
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
            'active_page': 'profile',
            'page_title': 'Edit Profile',
            'page_subtitle': 'Complete your provider application and supporting documents.',
            'availability': availability,
            'service_document_rows': form.service_document_rows,
            'application_status': profile.get_application_status_display(),
            'can_save_draft': profile.application_status != ProviderProfile.ApplicationStatus.APPROVED,
        }
    )


def _delete_private_document_after_commit(document):
    file_name = document.name
    storage = document.storage
    if file_name:
        transaction.on_commit(lambda: storage.delete(file_name))


def _save_service_documents(form, profile, submitting, custom_services=()):
    selected_services = list(form.cleaned_data.get('offered_services') or [])
    selected_services.extend(custom_services)
    selected_ids = {service.pk for service in selected_services}

    for existing in profile.service_documents.exclude(service_id__in=selected_ids):
        _delete_private_document_after_commit(existing.document)
        existing.delete()

    existing_by_service = {
        item.service_id: item
        for item in profile.service_documents.select_related('service')
    }
    document_inputs = {
        service.pk: (file_field.name, remove_field.name, existing_document)
        for service, file_field, remove_field, existing_document
        in form.service_document_rows
    }
    for spec in form.custom_service_specs:
        service = spec['service']
        document_inputs[service.pk] = (
            spec['document_field_name'],
            None,
            existing_by_service.get(service.pk),
        )

    for service in selected_services:
        file_name, remove_name, _existing_document = document_inputs[service.pk]
        uploaded_file = form.cleaned_data.get(file_name)
        existing = existing_by_service.get(service.pk)
        remove_existing = form.cleaned_data.get(remove_name, False) if remove_name else False

        if existing and remove_existing and not uploaded_file:
            _delete_private_document_after_commit(existing.document)
            existing.delete()
            existing = None

        if existing is None and not uploaded_file:
            continue
        if existing is None:
            existing = ProviderServiceDocument(provider=profile, service=service)
        elif uploaded_file:
            _delete_private_document_after_commit(existing.document)
            existing.document = uploaded_file

        if uploaded_file and existing.pk is None:
            existing.document = uploaded_file
        if submitting:
            existing.status = ProviderServiceDocument.Status.PENDING
            existing.rejection_reason = ''
            existing.submitted_at = timezone.now()
            existing.reviewed_at = None
            existing.reviewed_by = None
        elif existing.pk is None:
            existing.status = ProviderServiceDocument.Status.DRAFT
        existing.save()


@login_required
def provider_document_file(request, document_type, document_id):
    if document_type == 'service':
        document = get_object_or_404(ProviderServiceDocument, pk=document_id)
        provider_user_id = document.provider.user_id
        file_field = document.document
    elif document_type == 'verification':
        document = get_object_or_404(ProviderVerificationDocument, pk=document_id)
        provider_user_id = document.provider.user_id
        file_field = document.document
    else:
        raise Http404

    if not request.user.is_staff and request.user.pk != provider_user_id:
        raise Http404

    try:
        file_handle = file_field.open('rb')
    except (FileNotFoundError, OSError) as exc:
        raise Http404 from exc

    content_type = mimetypes.guess_type(file_field.name)[0] or 'application/octet-stream'
    response = FileResponse(file_handle, content_type=content_type)
    response['Content-Disposition'] = content_disposition_header(
        False,
        os.path.basename(file_field.name),
    )
    if content_type == 'application/pdf':
        response['X-Frame-Options'] = 'SAMEORIGIN'
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response
