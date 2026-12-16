import logging
import time

from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from customers.models import ServiceRequest
from django.db.models import Count, Sum
from django.contrib.auth import get_user_model
from django.core.mail import EmailMessage
from django.shortcuts import redirect, render

from .forms import ContactForm

logger = logging.getLogger(__name__)
CONTACT_SUPPORT_EMAIL = 'evapujara@gmail.com'


def contact_view(request):
    initial = {}
    if request.user.is_authenticated:
        initial = {
            'full_name': request.user.get_full_name().strip() or request.user.get_username(),
            'email': request.user.email or '',
        }
    form = ContactForm(request.POST if request.method == 'POST' else None, initial=initial)

    if request.method == 'POST' and form.is_valid():
        now = time.time()
        last_sent = request.session.get('contact_last_sent_at', 0)
        if isinstance(last_sent, (int, float)) and now - last_sent < 30:
            form.add_error(None, 'Please wait a little before sending another message.')
        else:
            cleaned = form.cleaned_data
            body = '\n'.join((
                'Name: ' + cleaned['full_name'],
                'Email: ' + cleaned['email'],
                'Subject: ' + cleaned['subject'],
                '',
                cleaned['message'],
            ))
            try:
                email_message = EmailMessage(
                    subject='KaamSathi contact: ' + cleaned['subject'],
                    body=body,
                    from_email=settings.DEFAULT_FROM_EMAIL or settings.EMAIL_HOST_USER or None,
                    to=[CONTACT_SUPPORT_EMAIL],
                    reply_to=[cleaned['email']],
                )
                sent_count = email_message.send(fail_silently=False)
                if sent_count != 1:
                    raise RuntimeError('Contact email backend did not send a message.')
            except Exception:
                logger.exception('Unable to send a KaamSathi contact message.')
                messages.error(request, 'We could not send your message right now. Please try again later.')
            else:
                request.session['contact_last_sent_at'] = now
                messages.success(request, 'Your message has been sent. Thank you for contacting KaamSathi.')
                return redirect('contact_us')

    return render(request, 'contact.html', {'contact_form': form})

@staff_member_required
def admin_analytics_api(request):
    User = get_user_model()
    
    # Existing Bookings by Status
    status_counts = ServiceRequest.objects.values('status').annotate(count=Count('status'))
    # Existing Bookings by Service Type
    service_counts = ServiceRequest.objects.values('service__name').annotate(count=Count('id'))
    
    # NEW: Users by Role
    # NEW: Users by Role
    role_counts = User.objects.values('role').annotate(count=Count('id'))
    
    # NEW: Average Rating by Provider
    from customers.models import Review
    from django.db.models import Avg
    
    providers = User.objects.filter(role='SERVICER')
    provider_names = []
    provider_ratings = []
    
    for provider in providers:
        avg = Review.objects.filter(service_request__servicer=provider).aggregate(Avg('rating'))['rating__avg']
        if avg is not None:
            provider_names.append(provider.username)
            provider_ratings.append(round(avg, 2))
    # Admin dashboard summary statistics
    total_customers = User.objects.filter(role='CUSTOMER').count()
    total_providers = User.objects.filter(role='SERVICER').count()
    total_bookings = ServiceRequest.objects.count()
    completed_bookings = ServiceRequest.objects.filter(status='COMPLETED').count()
    cancelled_bookings = ServiceRequest.objects.filter(status='CANCELLED').count()
    
    data = {
        'total_customers': total_customers,
        'total_providers': total_providers,
        'total_bookings': total_bookings,
        'completed_bookings': completed_bookings,
        'cancelled_bookings': cancelled_bookings,
        'status_labels': [item['status'] for item in status_counts],
        'status_data': [item['count'] for item in status_counts],
        
        'service_labels': [item['service__name'] for item in service_counts],
        'service_data': [item['count'] for item in service_counts],
        
        'role_labels': [item['role'] for item in role_counts],
        'role_data': [item['count'] for item in role_counts],
        
        'provider_labels': provider_names,
        'provider_ratings': provider_ratings,
    }
    
    return JsonResponse(data)
