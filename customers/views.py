from math import radians, sin, cos, sqrt, atan2
import base64
import binascii
import hashlib
import hmac
import http.client
import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from decimal import Decimal, InvalidOperation
from datetime import datetime
from django.utils import timezone
from django.http import JsonResponse
from django.db import IntegrityError, transaction
from django.conf import settings
from django.core.exceptions import DisallowedHost
from django.urls import reverse

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_GET, require_POST

from services.models import Category, ServiceListing
from customers.models import ServiceRequest, ServiceRequestPhoto, Review, Payment
from django.db.models import Avg, Count
from servicers.models import ProviderProfile
from notifications.models import Notification

logger = logging.getLogger(__name__)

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


_ESEWA_RESPONSE_FIELDS = (
    'transaction_code',
    'status',
    'total_amount',
    'transaction_uuid',
    'product_code',
)


def _parse_esewa_amount(value):
    """Parse an eSewa amount without accepting booleans or non-finite values."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        return None
    amount_text = str(value).strip()
    if not re.fullmatch(r'(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?', amount_text):
        return None
    try:
        amount = Decimal(amount_text.replace(',', ''))
    except (InvalidOperation, ValueError):
        return None
    return amount if amount.is_finite() else None


def _log_esewa_diagnostic(event, payment=None, level='warning', **details):
    """Log safe eSewa diagnostics without gateway payloads or credentials."""
    payment_id = getattr(payment, 'pk', None)
    transaction_uuid = getattr(payment, 'transaction_reference', None)
    fields = [
        f'event={event}',
        f'payment_id={payment_id}',
        f'transaction_uuid={transaction_uuid}',
    ]
    fields.extend(f'{name}={value}' for name, value in details.items())
    getattr(logger, level)('eSewa payment diagnostic: %s', ' '.join(fields))


def _decode_verified_esewa_data(encoded_data):
    """Decode eSewa's base64 JSON callback and verify its documented HMAC."""
    if not encoded_data or not settings.ESEWA_SECRET_KEY:
        return None
    try:
        # Query parsing normally decodes '+' already, but some clients send it
        # as a literal space. Restore it before base64 decoding.
        encoded_data = encoded_data.replace(' ', '+')
        raw = encoded_data.encode('ascii')
        raw += b'=' * (-len(raw) % 4)
        decoded = base64.urlsafe_b64decode(raw)
        payload = json.loads(decoded.decode('utf-8'))
    except (UnicodeEncodeError, UnicodeDecodeError, ValueError, TypeError, binascii.Error):
        return None

    if not isinstance(payload, dict):
        return None
    signed_names = payload.get('signed_field_names')
    signature = payload.get('signature')
    if (
        not isinstance(signed_names, str)
        or not isinstance(signature, str)
        or len(signed_names.split(',')) != len(_ESEWA_RESPONSE_FIELDS)
        or set(signed_names.split(',')) != set(_ESEWA_RESPONSE_FIELDS)
        or any(not isinstance(payload.get(name), str) for name in _ESEWA_RESPONSE_FIELDS)
    ):
        return None

    signed_payload = ','.join(
        f'{name}={payload[name]}' for name in signed_names.split(',')
    )
    expected_signature = base64.b64encode(
        hmac.new(
            settings.ESEWA_SECRET_KEY.encode('utf-8'),
            signed_payload.encode('utf-8'),
            hashlib.sha256,
        ).digest()
    ).decode('ascii')
    return payload if hmac.compare_digest(signature, expected_signature) else None


def _payment_matches_esewa_callback(payment, payload):
    service_request = payment.service_request
    callback_amount = _parse_esewa_amount(payload.get('total_amount'))
    return bool(
        payment.method == Payment.Method.ESEWA
        and payment.currency == 'NPR'
        and service_request.quote_amount is not None
        and payment.amount == service_request.quote_amount
        and callback_amount is not None
        and callback_amount == payment.amount
        and payload.get('transaction_uuid') == str(payment.transaction_reference)
        and payload.get('product_code') == settings.ESEWA_PRODUCT_CODE
    )


def _fetch_esewa_transaction_status(payment):
    """Ask eSewa directly for status using values from our database only."""
    endpoint = getattr(settings, 'ESEWA_STATUS_URL', '')
    product_code = getattr(settings, 'ESEWA_PRODUCT_CODE', '')
    missing_endpoint = not isinstance(endpoint, str) or not endpoint.strip()
    missing_product_code = not isinstance(product_code, str) or not product_code
    if missing_endpoint or missing_product_code:
        _log_esewa_diagnostic(
            'missing_configuration', payment,
            missing_status_url=missing_endpoint,
            missing_product_code=missing_product_code,
        )
        return None
    try:
        parsed_endpoint = urllib.parse.urlsplit(endpoint)
    except ValueError:
        _log_esewa_diagnostic('invalid_configuration', payment, reason='invalid_status_url')
        return None
    if parsed_endpoint.scheme != 'https' or not parsed_endpoint.netloc:
        _log_esewa_diagnostic('invalid_configuration', payment, reason='status_url_must_be_https')
        return None

    query = urllib.parse.parse_qsl(parsed_endpoint.query, keep_blank_values=True)
    query.extend((
        ('product_code', product_code),
        ('total_amount', format(payment.amount, '.2f')),
        ('transaction_uuid', str(payment.transaction_reference)),
    ))
    status_url = urllib.parse.urlunsplit((
        parsed_endpoint.scheme,
        parsed_endpoint.netloc,
        parsed_endpoint.path,
        urllib.parse.urlencode(query),
        parsed_endpoint.fragment,
    ))
    req = urllib.request.Request(
        status_url,
        headers={'Accept': 'application/json'},
        method='GET',
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            if response.status != 200:
                _log_esewa_diagnostic(
                    'http_error', payment, status_code=response.status
                )
                return None
            response_body = response.read()
    except urllib.error.HTTPError as error:
        _log_esewa_diagnostic('http_error', payment, status_code=error.code)
        return None
    except urllib.error.URLError as error:
        reason_type = type(error.reason).__name__
        is_timeout = 'timeout' in reason_type.lower()
        _log_esewa_diagnostic(
            'request_timeout' if is_timeout else 'network_error',
            payment,
            level='error',
            error_type=reason_type,
        )
        return None
    except (TimeoutError, OSError, http.client.HTTPException) as error:
        is_timeout = 'timeout' in type(error).__name__.lower()
        _log_esewa_diagnostic(
            'request_timeout' if is_timeout else 'network_error',
            payment,
            level='error',
            error_type=type(error).__name__,
        )
        return None

    if not isinstance(response_body, (bytes, bytearray)):
        _log_esewa_diagnostic(
            'unexpected_response_structure', payment,
            response_type=type(response_body).__name__,
        )
        return None
    try:
        result = json.loads(response_body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        _log_esewa_diagnostic(
            'invalid_json', payment, error_type=type(error).__name__
        )
        return None
    if not isinstance(result, dict):
        _log_esewa_diagnostic(
            'unexpected_response_structure', payment,
            response_type=type(result).__name__,
        )
        return None
    return result


def _khalti_sandbox_initiate_url():
    """Build the KPG-2 sandbox endpoint without sending the key to arbitrary hosts."""
    base_url = getattr(settings, 'KHALTI_API_BASE_URL', '')
    if not base_url:
        return None
    try:
        parsed = urllib.parse.urlsplit(base_url)
        port = parsed.port
    except ValueError:
        return None
    if (
        parsed.scheme != 'https'
        or parsed.hostname != 'dev.khalti.com'
        or port not in (None, 443)
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path.rstrip('/') != '/api/v2'
        or parsed.query
        or parsed.fragment
    ):
        return None
    return urllib.parse.urljoin(base_url.rstrip('/') + '/', 'epayment/initiate/')


def _valid_khalti_payment_url(payment_url, pidx):
    if not isinstance(payment_url, str) or not payment_url:
        return False
    try:
        parsed = urllib.parse.urlsplit(payment_url)
        port = parsed.port
    except ValueError:
        return False
    query_pidx = urllib.parse.parse_qs(parsed.query).get('pidx', [])
    return bool(
        parsed.scheme == 'https'
        and parsed.hostname == 'test-pay.khalti.com'
        and port in (None, 443)
        and parsed.username is None
        and parsed.password is None
        and query_pidx == [pidx]
    )


def _send_khalti_initiation(payment, initiate_url, return_url, website_url):
    """Create a KPG-2 checkout session using only persisted payment values."""
    secret_key = getattr(settings, 'KHALTI_SECRET_KEY', '')
    if not secret_key:
        return None
    amount_paisa = int(payment.amount * Decimal('100'))
    payload = {
        'return_url': return_url,
        'website_url': website_url,
        'amount': amount_paisa,
        'purchase_order_id': str(payment.transaction_reference),
        'purchase_order_name': payment.service_request.service.name,
    }
    api_request = urllib.request.Request(
        initiate_url,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Authorization': f'Key {secret_key}',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(api_request, timeout=10) as response:
            if not 200 <= response.status < 300:
                return None
            result = json.loads(response.read(65536).decode('utf-8'))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, UnicodeDecodeError):
        return None
    if not isinstance(result, dict):
        return None
    pidx = result.get('pidx')
    payment_url = result.get('payment_url')
    if (
        not isinstance(pidx, str)
        or not pidx
        or len(pidx) > 255
        or pidx.strip() != pidx
        or not _valid_khalti_payment_url(payment_url, pidx)
    ):
        return None
    return pidx, payment_url


def _mark_khalti_initiation_failed(payment_id):
    with transaction.atomic():
        payment = Payment.objects.select_for_update().filter(
            pk=payment_id,
            method=Payment.Method.KHALTI,
            status=Payment.Status.PENDING,
        ).first()
        if payment:
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=('status', 'updated_at'))


def _khalti_lookup_url():
    initiate_url = _khalti_sandbox_initiate_url()
    if not initiate_url:
        return None
    return initiate_url.rsplit('initiate/', 1)[0] + 'lookup/'


def _fetch_khalti_lookup(stored_pidx):
    """Look up a transaction using only the pidx persisted on its Payment."""
    lookup_url = _khalti_lookup_url()
    secret_key = getattr(settings, 'KHALTI_SECRET_KEY', '')
    if not lookup_url or not secret_key or not stored_pidx:
        return None
    api_request = urllib.request.Request(
        lookup_url,
        data=json.dumps({'pidx': stored_pidx}).encode('utf-8'),
        headers={
            'Authorization': f'Key {secret_key}',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(api_request, timeout=10) as response:
            if not 200 <= response.status < 300:
                return None
            result = json.loads(response.read(65536).decode('utf-8'))
    except urllib.error.HTTPError as response:
        # Khalti documents HTTP 400 for canceled and expired transactions.
        # Parse only that response; identity and amount must still match below.
        if response.code != 400:
            return None
        try:
            with response:
                result = json.loads(response.read(65536).decode('utf-8'))
        except (OSError, ValueError, UnicodeDecodeError):
            return None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, UnicodeDecodeError):
        return None
    except Exception:
        # Fail closed for transport adapters and timeout types outside the
        # standard urllib exception hierarchy; never expose their details.
        return None
    return result if isinstance(result, dict) else None


def _khalti_lookup_matches(payment, result, stored_pidx):
    if not isinstance(result, dict):
        return False
    returned_amount = result.get('total_amount')
    if isinstance(returned_amount, bool):
        return False
    if isinstance(returned_amount, int):
        amount_paisa = returned_amount
    elif isinstance(returned_amount, str) and returned_amount.isdigit():
        amount_paisa = int(returned_amount)
    else:
        return False
    expected_paisa = int(payment.amount * Decimal('100'))
    return bool(
        result.get('pidx') == stored_pidx
        and stored_pidx == payment.gateway_transaction_reference
        and amount_paisa == expected_paisa
        and payment.service_request.quote_amount == payment.amount
        and payment.currency == 'NPR'
    )


def _apply_khalti_lookup(payment_id, customer_id, stored_pidx, gateway_status):
    """Apply a verified Khalti status once, under payment and booking row locks."""
    with transaction.atomic():
        try:
            payment = Payment.objects.select_for_update().select_related(
                'service_request', 'service_request__service'
            ).get(pk=payment_id, method=Payment.Method.KHALTI)
            service_request = ServiceRequest.objects.select_for_update().get(
                pk=payment.service_request_id
            )
        except (Payment.DoesNotExist, ServiceRequest.DoesNotExist):
            return 'invalid'

        if payment.status == Payment.Status.COMPLETED:
            return 'completed'
        if (
            service_request.customer_id != customer_id
            or payment.gateway_transaction_reference != stored_pidx
            or payment.status not in (Payment.Status.PENDING, Payment.Status.INITIATED)
            or service_request.status != 'QUOTED'
            or service_request.quote_amount != payment.amount
            or payment.currency != 'NPR'
        ):
            return 'invalid'

        if gateway_status == 'Completed':
            payment.status = Payment.Status.COMPLETED
            payment.completed_at = timezone.now()
            try:
                # The state transition and its provider notification commit
                # together, so subsequent callbacks cannot notify again.
                with transaction.atomic():
                    payment.save(update_fields=('status', 'completed_at', 'updated_at'))
                    service_request.status = 'ACCEPTED'
                    service_request.save(update_fields=('status',))
                    if service_request.servicer_id:
                        Notification.objects.create(
                            recipient_id=service_request.servicer_id,
                            title='Quotation Accepted',
                            message=(
                                f'{service_request.customer.username} accepted your quotation '
                                f'for {service_request.service.name}.'
                            ),
                            link='/servicers/dashboard/',
                        )
            except IntegrityError:
                return 'invalid'
            return 'completed'

        if gateway_status == 'User canceled':
            payment.status = Payment.Status.CANCELLED
            payment.save(update_fields=('status', 'updated_at'))
            return 'cancelled'
        if gateway_status in ('Expired', 'Failed'):
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=('status', 'updated_at'))
            return 'failed'
        if gateway_status in ('Pending', 'Initiated'):
            return 'pending'
        return 'unknown'


def _process_khalti_callback(request):
    """Correlate the untrusted return and confirm only through Khalti lookup."""
    purchase_order_id = request.GET.get('purchase_order_id', '')
    callback_pidx = request.GET.get('pidx', '')
    try:
        payment_uuid = uuid.UUID(purchase_order_id)
    except (ValueError, TypeError, AttributeError):
        return 'invalid'
    if not callback_pidx:
        return 'invalid'

    payment = Payment.objects.select_related('service_request').filter(
        transaction_reference=payment_uuid,
        method=Payment.Method.KHALTI,
        service_request__customer=request.user,
    ).first()
    if not payment or not payment.gateway_transaction_reference:
        return 'invalid'
    if callback_pidx != payment.gateway_transaction_reference:
        return 'invalid'
    if payment.status == Payment.Status.COMPLETED:
        return 'completed'
    if payment.status not in (Payment.Status.PENDING, Payment.Status.INITIATED):
        return 'failed' if payment.status == Payment.Status.FAILED else 'cancelled'

    lookup_result = _fetch_khalti_lookup(payment.gateway_transaction_reference)
    if not _khalti_lookup_matches(
        payment, lookup_result, payment.gateway_transaction_reference
    ):
        return 'unavailable'
    return _apply_khalti_lookup(
        payment.pk,
        request.user.pk,
        payment.gateway_transaction_reference,
        lookup_result.get('status'),
    )


def _status_matches_payment(payment, result):
    if not isinstance(result, dict):
        _log_esewa_diagnostic(
            'unexpected_response_structure', payment,
            response_type=type(result).__name__,
        )
        return False

    mismatches = []
    if result.get('transaction_uuid') != str(payment.transaction_reference):
        mismatches.append('transaction_uuid')
    if result.get('product_code') != settings.ESEWA_PRODUCT_CODE:
        mismatches.append('product_code')
    returned_amount = _parse_esewa_amount(result.get('total_amount'))
    if returned_amount is None or returned_amount != payment.amount:
        mismatches.append('amount')
    if payment.service_request.quote_amount != payment.amount:
        mismatches.append('quote_amount')
    if mismatches:
        _log_esewa_diagnostic(
            'transaction_mismatch', payment,
            mismatch_fields=','.join(mismatches),
        )
        return False
    return True


def _apply_esewa_verification(payment_id, authoritative_status, gateway_reference=''):
    """Apply a verified result once, serializing competing callbacks by row lock."""
    with transaction.atomic():
        try:
            payment = Payment.objects.select_for_update().select_related(
                'service_request', 'service_request__service'
            ).get(pk=payment_id, method=Payment.Method.ESEWA)
            service_request = ServiceRequest.objects.select_for_update().get(
                pk=payment.service_request_id
            )
        except (Payment.DoesNotExist, ServiceRequest.DoesNotExist):
            logger.warning(
                'eSewa payment diagnostic: event=verification_record_missing payment_id=%s',
                payment_id,
            )
            return 'invalid'

        if payment.status == Payment.Status.COMPLETED:
            return 'completed'
        if (
            payment.status not in (Payment.Status.PENDING, Payment.Status.INITIATED)
            or service_request.status != 'QUOTED'
            or service_request.quote_amount != payment.amount
            or payment.currency != 'NPR'
        ):
            rejected = []
            if payment.status not in (Payment.Status.PENDING, Payment.Status.INITIATED):
                rejected.append('payment_status')
            if service_request.status != 'QUOTED':
                rejected.append('booking_status')
            if service_request.quote_amount != payment.amount:
                rejected.append('quote_amount')
            if payment.currency != 'NPR':
                rejected.append('currency')
            _log_esewa_diagnostic(
                'verification_state_ineligible', payment,
                rejected_fields=','.join(rejected),
                payment_status=payment.status,
                booking_status=service_request.status,
            )
            return 'invalid'

        now = timezone.now()
        if authoritative_status == 'COMPLETE':
            payment.status = Payment.Status.COMPLETED
            payment.completed_at = now
            if gateway_reference:
                payment.gateway_transaction_reference = gateway_reference[:255]
            try:
                # Keep payment, booking, and the one-time notification in the
                # same savepoint if a database uniqueness constraint rejects it.
                with transaction.atomic():
                    payment.save(update_fields=(
                        'status', 'completed_at', 'gateway_transaction_reference', 'updated_at'
                    ))
                    service_request.status = 'ACCEPTED'
                    service_request.save(update_fields=('status',))
                    if service_request.servicer_id:
                        Notification.objects.create(
                            recipient_id=service_request.servicer_id,
                            title='Quotation Accepted',
                            message=(
                                f'{service_request.customer.username} accepted your quotation '
                                f'for {service_request.service.name}.'
                            ),
                            link='/servicers/dashboard/',
                        )
            except IntegrityError:
                _log_esewa_diagnostic(
                    'completion_transition_conflict', payment, level='error'
                )
                return 'invalid'
            return 'completed'

        if authoritative_status in ('FAILED', 'CANCELED', 'CANCELLED'):
            payment.status = (
                Payment.Status.CANCELLED
                if authoritative_status in ('CANCELED', 'CANCELLED')
                else Payment.Status.FAILED
            )
            payment.save(update_fields=('status', 'updated_at'))
            return 'cancelled' if payment.status == Payment.Status.CANCELLED else 'failed'
        if authoritative_status != 'PENDING':
            _log_esewa_diagnostic(
                'unrecognized_authoritative_status', payment,
                status_type=type(authoritative_status).__name__,
            )
        return 'pending'


def _process_esewa_callback(request):
    """Verify callback data and eSewa status, then atomically apply the result."""
    payload = _decode_verified_esewa_data(request.GET.get('data', ''))
    if payload is None or payload.get('status') not in (
        'COMPLETE', 'PENDING', 'FAILED', 'CANCELED', 'CANCELLED'
    ):
        return 'invalid'
    try:
        transaction_reference = uuid.UUID(payload.get('transaction_uuid', ''))
    except (ValueError, TypeError, AttributeError):
        return 'invalid'

    payment = Payment.objects.select_related('service_request').filter(
        transaction_reference=transaction_reference,
        method=Payment.Method.ESEWA,
        service_request__customer=request.user,
    ).first()
    if not payment or not _payment_matches_esewa_callback(payment, payload):
        return 'invalid'
    if payment.status == Payment.Status.COMPLETED:
        return 'completed'

    status_result = _fetch_esewa_transaction_status(payment)
    if not _status_matches_payment(payment, status_result):
        return 'unavailable'
    authoritative_status = status_result.get('status')
    # A signed browser response and eSewa's server response must agree before
    # any terminal state transition. In particular, redirects alone do not pay.
    if authoritative_status != payload.get('status'):
        return 'pending'
    gateway_reference = status_result.get('ref_id', '')
    if not isinstance(gateway_reference, str):
        gateway_reference = ''
    return _apply_esewa_verification(
        payment.pk, authoritative_status, gateway_reference
    )


def _recover_esewa_payment(payment):
    """Reconcile an active attempt using eSewa's server-side status API."""
    result = _fetch_esewa_transaction_status(payment)
    if not _status_matches_payment(payment, result):
        return 'unavailable'

    authoritative_status = result.get('status')
    gateway_reference = result.get('ref_id', '')
    if not isinstance(gateway_reference, str):
        gateway_reference = ''

    if authoritative_status == 'COMPLETE':
        return _apply_esewa_verification(
            payment.pk, authoritative_status, gateway_reference
        )

    # eSewa reports an expired/nonexistent transaction as NOT_FOUND. Only
    # terminal responses with matching transaction, product and amount can
    # release the active-attempt guard for a fresh checkout.
    if authoritative_status == 'NOT_FOUND':
        authoritative_status = 'FAILED'
    if authoritative_status in ('FAILED', 'CANCELED', 'CANCELLED'):
        return _apply_esewa_verification(
            payment.pk, authoritative_status, gateway_reference
        )
    if authoritative_status != 'PENDING':
        _log_esewa_diagnostic(
            'unrecognized_authoritative_status', payment,
            status_type=type(authoritative_status).__name__,
        )
    return 'pending'


@login_required
def dashboard_view(request):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    services = ServiceListing.objects.filter(is_active=True)

    history = ServiceRequest.objects.filter(
        customer=request.user
    ).select_related('servicer', 'service').prefetch_related('payments').order_by('-request_date')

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

    payment_method = request.POST.get('payment_method')
    esewa_redirect_context = None
    khalti_payment_id = None

    # Reconcile a prior active eSewa attempt before applying the duplicate-
    # attempt guard. The completion helper takes locks in its established
    # Payment-then-ServiceRequest order; the creation transaction below
    # rechecks the active-attempt guard under the booking lock to serialize
    # concurrent retries.
    if payment_method == Payment.Method.ESEWA:
        with transaction.atomic():
            service_request = get_object_or_404(
                ServiceRequest.objects.select_for_update(),
                id=request_id,
                customer=request.user,
                status='QUOTED',
            )
            active_payment = Payment.objects.filter(
                service_request=service_request,
                method=Payment.Method.ESEWA,
                status__in=(Payment.Status.PENDING, Payment.Status.INITIATED),
            ).first()
            active_payment_id = active_payment.pk if active_payment else None

        if active_payment_id:
            recovery_outcome = _recover_esewa_payment(active_payment)
            current_status = Payment.objects.filter(pk=active_payment_id).values_list(
                'status', flat=True
            ).first()

            if recovery_outcome == 'completed' or current_status == Payment.Status.COMPLETED:
                messages.success(
                    request,
                    'Your eSewa payment was verified and the quotation accepted.',
                )
                return redirect('customer_dashboard')

            if current_status not in (Payment.Status.FAILED, Payment.Status.CANCELLED):
                if recovery_outcome == 'pending':
                    messages.info(
                        request,
                        'The previous eSewa payment is still pending. No new attempt was started.',
                    )
                else:
                    messages.error(
                        request,
                        'We could not verify the previous eSewa payment. No new attempt was started.',
                    )
                return redirect('customer_dashboard')

    with transaction.atomic():
        service_request = get_object_or_404(
            ServiceRequest.objects.select_for_update(),
            id=request_id,
            customer=request.user,
            status='QUOTED'
        )

        if payment_method not in Payment.Method.values:
            messages.error(request, 'Choose a payment method to accept this quotation.')
            return redirect('customer_dashboard')

        if payment_method == Payment.Method.ESEWA:
            quoted_amount = service_request.quote_amount
            if (
                quoted_amount is None
                or not quoted_amount.is_finite()
                or quoted_amount <= Decimal('0.00')
            ):
                messages.error(request, 'This quotation does not have a valid payment amount.')
                return redirect('customer_dashboard')

            if (
                not settings.ESEWA_SECRET_KEY
                or not settings.ESEWA_PRODUCT_CODE
                or not settings.ESEWA_EPAY_URL
            ):
                messages.error(request, 'eSewa sandbox payments are not configured yet.')
                return redirect('customer_dashboard')

            active_payment = Payment.objects.filter(
                service_request=service_request,
                method=Payment.Method.ESEWA,
                status__in=(Payment.Status.PENDING, Payment.Status.INITIATED),
            ).exists()
            if active_payment:
                messages.info(
                    request,
                    'An eSewa payment attempt is already pending for this quotation.',
                )
                return redirect('customer_dashboard')

            if active_payment_id:
                messages.info(
                    request,
                    'The previous eSewa attempt was confirmed as incomplete. Starting a new attempt.',
                )

            payment = Payment.objects.create(
                service_request=service_request,
                method=Payment.Method.ESEWA,
                status=Payment.Status.PENDING,
            )
            amount = format(payment.amount, '.2f')
            transaction_uuid = str(payment.transaction_reference)
            product_code = settings.ESEWA_PRODUCT_CODE
            signed_field_names = 'total_amount,transaction_uuid,product_code'
            signature_payload = (
                f'total_amount={amount},'
                f'transaction_uuid={transaction_uuid},'
                f'product_code={product_code}'
            )
            signature = base64.b64encode(
                hmac.new(
                    settings.ESEWA_SECRET_KEY.encode('utf-8'),
                    signature_payload.encode('utf-8'),
                    hashlib.sha256,
                ).digest()
            ).decode('ascii')
            esewa_redirect_context = {
                'esewa_epay_url': settings.ESEWA_EPAY_URL,
                'amount': amount,
                'tax_amount': '0',
                'total_amount': amount,
                'transaction_uuid': transaction_uuid,
                'product_code': product_code,
                'product_service_charge': '0',
                'product_delivery_charge': '0',
                'success_url': request.build_absolute_uri(
                    reverse('esewa_payment_success')
                    + '?' + urllib.parse.urlencode({'transaction_uuid': transaction_uuid})
                ),
                'failure_url': request.build_absolute_uri(
                    reverse('esewa_payment_failure')
                    + '?' + urllib.parse.urlencode({'transaction_uuid': transaction_uuid})
                ),
                'signed_field_names': signed_field_names,
                'signature': signature,
            }
        elif payment_method == Payment.Method.KHALTI:
            messages.info(
                request,
                'Khalti payments are not currently available. Choose eSewa or Cash on Delivery.',
            )
            return redirect('customer_dashboard')
        else:
            Payment.objects.create(
                service_request=service_request,
                method=Payment.Method.CASH,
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

    if esewa_redirect_context:
        return render(request, 'customers/esewa_redirect.html', esewa_redirect_context)

    if khalti_payment_id:
        try:
            return_url = request.build_absolute_uri(reverse('khalti_payment_return'))
            website_url = request.build_absolute_uri('/')
        except DisallowedHost:
            _mark_khalti_initiation_failed(khalti_payment_id)
            messages.error(request, 'We could not start Khalti payment. Please try again later.')
            return redirect('customer_dashboard')

        payment = Payment.objects.select_related(
            'service_request__service'
        ).get(pk=khalti_payment_id)
        initiation = _send_khalti_initiation(
            payment, initiate_url, return_url, website_url
        )
        if initiation is None:
            _mark_khalti_initiation_failed(khalti_payment_id)
            messages.error(request, 'We could not start Khalti payment. Please try again later.')
            return redirect('customer_dashboard')

        pidx, payment_url = initiation
        try:
            with transaction.atomic():
                payment = Payment.objects.select_for_update().get(
                    pk=khalti_payment_id,
                    method=Payment.Method.KHALTI,
                    status=Payment.Status.PENDING,
                )
                service_request = ServiceRequest.objects.select_for_update().get(
                    pk=payment.service_request_id
                )
                payment.gateway_transaction_reference = pidx
                if service_request.status == 'QUOTED':
                    payment.status = Payment.Status.INITIATED
                else:
                    # The quote changed while Khalti was creating the session;
                    # keep the session from being used for an unquoted request.
                    payment.status = Payment.Status.CANCELLED
                payment.save(update_fields=(
                    'gateway_transaction_reference', 'status', 'updated_at'
                ))
        except (Payment.DoesNotExist, IntegrityError):
            _mark_khalti_initiation_failed(khalti_payment_id)
            messages.error(request, 'We could not start Khalti payment. Please try again later.')
            return redirect('customer_dashboard')

        if payment.status != Payment.Status.INITIATED:
            messages.error(request, 'This quotation changed before Khalti checkout could start.')
            return redirect('customer_dashboard')
        return redirect(payment_url)

    messages.success(
        request,
        'Quotation accepted. Cash payment is recorded as unpaid until collection.',
    )
    return redirect('customer_dashboard')


@login_required
@require_GET
def esewa_payment_success(request):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    outcome = _process_esewa_callback(request)
    if outcome == 'completed':
        messages.success(request, 'Your eSewa payment was verified and the quotation accepted.')
    elif outcome == 'cancelled':
        messages.warning(request, 'The eSewa payment was cancelled. Your quotation remains unaccepted.')
    elif outcome == 'failed':
        messages.error(request, 'The eSewa payment failed. Your quotation remains unaccepted.')
    elif outcome == 'pending':
        messages.info(request, 'The eSewa payment is still pending verification. Your quotation remains unaccepted.')
    elif outcome == 'unavailable':
        messages.error(request, 'We could not verify the eSewa payment right now. Your quotation remains unaccepted; please try again later.')
    else:
        messages.error(request, 'The eSewa response could not be verified. Your quotation remains unaccepted.')
    return redirect('customer_dashboard')


@login_required
@require_GET
def esewa_payment_failure(request):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    # The failure URL is not proof of failure or success. Process it only when
    # it carries the same verifiable signed response, then confirm through the
    # server-to-server status endpoint just like the success callback.
    outcome = _process_esewa_callback(request)
    if outcome == 'cancelled':
        messages.warning(request, 'The eSewa payment was cancelled. Your quotation remains unaccepted.')
    elif outcome == 'failed':
        messages.error(request, 'The eSewa payment failed. Your quotation remains unaccepted.')
    elif outcome == 'completed':
        messages.success(request, 'Your eSewa payment was verified and the quotation accepted.')
    elif outcome == 'pending':
        messages.info(request, 'The eSewa payment is still pending verification. Your quotation remains unaccepted.')
    elif outcome == 'unavailable':
        messages.error(request, 'We could not verify the eSewa payment right now. Your quotation remains unaccepted; please try again later.')
    else:
        messages.warning(request, 'The eSewa return could not be verified. Your quotation remains unaccepted.')
    return redirect('customer_dashboard')


@login_required
@require_GET
def khalti_payment_return(request):
    if request.user.role != 'CUSTOMER':
        return redirect('home')

    outcome = _process_khalti_callback(request)
    if outcome == 'completed':
        messages.success(request, 'Your Khalti payment was verified and the quotation accepted.')
    elif outcome == 'cancelled':
        messages.warning(request, 'The Khalti payment was cancelled. Your quotation remains unaccepted.')
    elif outcome == 'failed':
        messages.error(request, 'The Khalti payment was not completed. Your quotation remains unaccepted.')
    elif outcome == 'pending':
        messages.info(request, 'The Khalti payment is still pending. Your quotation remains unaccepted.')
    elif outcome == 'unavailable':
        messages.error(request, 'We could not verify the Khalti payment right now. Your quotation remains unaccepted; please try again later.')
    else:
        messages.error(request, 'The Khalti payment could not be verified. Your quotation remains unaccepted.')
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
