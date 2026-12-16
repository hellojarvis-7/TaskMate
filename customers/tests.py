import base64
import hashlib
import hmac
import io
import json
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from urllib.error import HTTPError

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from customers.models import Payment, ServiceRequest
from notifications.models import Notification
from services.models import Category, ServiceListing
from users.models import User


@override_settings(ESEWA_SECRET_KEY='test-secret', ESEWA_PRODUCT_CODE='EPAYTEST')
class EsewaPaymentVerificationTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username='payment-customer', password='test-password', role='CUSTOMER'
        )
        self.provider = User.objects.create_user(
            username='payment-provider', password='test-password', role='SERVICER'
        )
        category = Category.objects.create(name='Test category')
        service = ServiceListing.objects.create(
            category=category, name='Test service', description='Test description'
        )
        self.service_request = ServiceRequest.objects.create(
            customer=self.customer,
            servicer=self.provider,
            service=service,
            status='QUOTED',
            scheduled_date=timezone.now() + timedelta(days=1),
            address='Test address',
            quote_amount=Decimal('1250.00'),
        )
        self.payment = Payment.objects.create(
            service_request=self.service_request,
            method=Payment.Method.ESEWA,
        )
        self.client.force_login(self.customer)

    def callback_data(self, **overrides):
        fields = {
            'transaction_code': '000ABCD',
            'status': 'COMPLETE',
            'total_amount': '1250.0',
            'transaction_uuid': str(self.payment.transaction_reference),
            'product_code': 'EPAYTEST',
            'signed_field_names': (
                'transaction_code,status,total_amount,transaction_uuid,product_code'
            ),
        }
        fields.update(overrides)
        signed_payload = ','.join(
            f'{name}={fields[name]}'
            for name in fields['signed_field_names'].split(',')
        )
        fields['signature'] = base64.b64encode(
            hmac.new(b'test-secret', signed_payload.encode(), hashlib.sha256).digest()
        ).decode()
        return base64.urlsafe_b64encode(json.dumps(fields).encode()).decode().rstrip('=')

    def esewa_status(self, payment, status, **overrides):
        return {
            'status': status,
            'total_amount': format(payment.amount, '.2f'),
            'transaction_uuid': str(payment.transaction_reference),
            'product_code': 'EPAYTEST',
            **overrides,
        }

    def retry_esewa(self, service_request=None):
        return self.client.post(
            reverse('accept_quote', args=[(service_request or self.service_request).pk]),
            {'payment_method': Payment.Method.ESEWA},
        )

    @patch('customers.views._fetch_esewa_transaction_status')
    def test_retry_recovers_authoritative_completion_without_new_payment(self, status_check):
        self.payment.status = Payment.Status.INITIATED
        self.payment.save(update_fields=('status', 'updated_at'))
        status_check.return_value = self.esewa_status(
            self.payment, 'COMPLETE', ref_id='recovered-reference'
        )

        response = self.retry_esewa()

        self.payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Payment.objects.filter(service_request=self.service_request).count(), 1)
        self.assertEqual(self.payment.status, Payment.Status.COMPLETED)
        self.assertEqual(self.payment.gateway_transaction_reference, 'recovered-reference')
        self.assertEqual(self.service_request.status, 'ACCEPTED')
        self.assertEqual(Notification.objects.filter(recipient=self.provider).count(), 1)
        status_check.assert_called_once()

    @patch('customers.views._fetch_esewa_transaction_status')
    def test_pending_or_unavailable_retry_does_not_create_another_payment(self, status_check):
        status_check.side_effect = [
            self.esewa_status(self.payment, 'PENDING'),
            None,
            self.esewa_status(self.payment, 'COMPLETE', total_amount='1251.00'),
        ]

        first_response = self.retry_esewa()
        second_response = self.retry_esewa()
        third_response = self.retry_esewa()

        self.payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(second_response.status_code, 302)
        self.assertEqual(third_response.status_code, 302)
        self.assertEqual(Payment.objects.filter(service_request=self.service_request).count(), 1)
        self.assertEqual(self.payment.status, Payment.Status.PENDING)
        self.assertEqual(self.service_request.status, 'QUOTED')
        self.assertFalse(Notification.objects.filter(recipient=self.provider).exists())
        self.assertEqual(status_check.call_count, 3)

    @patch('customers.views._fetch_esewa_transaction_status')
    def test_authoritative_terminal_lookup_allows_a_new_attempt(self, status_check):
        second_request = ServiceRequest.objects.create(
            customer=self.customer,
            servicer=self.provider,
            service=self.service_request.service,
            status='QUOTED',
            scheduled_date=timezone.now() + timedelta(days=2),
            address='Second test address',
            quote_amount=Decimal('1250.00'),
        )
        second_payment = Payment.objects.create(
            service_request=second_request,
            method=Payment.Method.ESEWA,
        )
        status_by_uuid = {
            str(self.payment.transaction_reference): 'FAILED',
            str(second_payment.transaction_reference): 'NOT_FOUND',
        }
        status_check.side_effect = lambda payment: self.esewa_status(
            payment, status_by_uuid[str(payment.transaction_reference)]
        )

        for service_request, old_payment in (
            (self.service_request, self.payment),
            (second_request, second_payment),
        ):
            with self.subTest(status=status_by_uuid[str(old_payment.transaction_reference)]):
                response = self.retry_esewa(service_request)
                old_payment.refresh_from_db()
                self.assertEqual(response.status_code, 200)
                self.assertEqual(old_payment.status, Payment.Status.FAILED)
                self.assertEqual(
                    Payment.objects.filter(service_request=service_request).count(), 2
                )
                new_attempt = Payment.objects.filter(
                    service_request=service_request,
                    method=Payment.Method.ESEWA,
                    status=Payment.Status.PENDING,
                ).exclude(pk=old_payment.pk).first()
                self.assertIsNotNone(new_attempt)

        self.service_request.refresh_from_db()
        second_request.refresh_from_db()
        self.assertEqual(self.service_request.status, 'QUOTED')
        self.assertEqual(second_request.status, 'QUOTED')
        self.assertFalse(Notification.objects.filter(recipient=self.provider).exists())

    @patch('customers.views._fetch_esewa_transaction_status')
    def test_late_completion_callback_cannot_complete_retried_payment_twice(self, status_check):
        status_check.return_value = self.esewa_status(self.payment, 'FAILED')
        self.retry_esewa()
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.FAILED)

        status_check.return_value = self.esewa_status(
            self.payment, 'COMPLETE', ref_id='late-reference'
        )
        self.client.get(
            reverse('esewa_payment_success'),
            {'data': self.callback_data()},
        )

        self.payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.FAILED)
        self.assertEqual(self.service_request.status, 'QUOTED')
        self.assertEqual(Notification.objects.filter(recipient=self.provider).count(), 0)

    @patch('customers.views._fetch_esewa_transaction_status')
    def test_verified_complete_marks_payment_and_booking_once(self, status_check):
        status_check.return_value = {
            'status': 'COMPLETE',
            'total_amount': '1250.00',
            'transaction_uuid': str(self.payment.transaction_reference),
            'product_code': 'EPAYTEST',
            'ref_id': 'gateway-reference-1',
        }
        response_url = reverse('esewa_payment_success')

        first_response = self.client.get(response_url, {'data': self.callback_data()})
        second_response = self.client.get(response_url, {'data': self.callback_data()})

        self.payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(second_response.status_code, 302)
        self.assertEqual(self.payment.status, Payment.Status.COMPLETED)
        self.assertIsNotNone(self.payment.completed_at)
        self.assertEqual(self.payment.gateway_transaction_reference, 'gateway-reference-1')
        self.assertEqual(self.service_request.status, 'ACCEPTED')
        self.assertEqual(Notification.objects.filter(recipient=self.provider).count(), 1)
        self.assertEqual(status_check.call_count, 1)

    @patch('customers.views._fetch_esewa_transaction_status')
    def test_invalid_signature_does_not_confirm(self, status_check):
        encoded = self.callback_data()
        tampered = base64.urlsafe_b64decode(encoded + '=' * (-len(encoded) % 4))
        payload = json.loads(tampered)
        payload['total_amount'] = '1.00'
        bad_data = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip('=')

        self.client.get(reverse('esewa_payment_success'), {'data': bad_data})

        self.payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)
        self.assertEqual(self.service_request.status, 'QUOTED')
        status_check.assert_not_called()

    @patch('customers.views._fetch_esewa_transaction_status')
    def test_signed_callback_amount_mismatch_does_not_confirm(self, status_check):
        self.client.get(
            reverse('esewa_payment_success'),
            {'data': self.callback_data(total_amount='1251.00')},
        )

        self.payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)
        self.assertEqual(self.service_request.status, 'QUOTED')
        status_check.assert_not_called()

    @patch('customers.views._fetch_esewa_transaction_status')
    def test_status_amount_mismatch_does_not_confirm(self, status_check):
        status_check.return_value = {
            'status': 'COMPLETE',
            'total_amount': '1251.00',
            'transaction_uuid': str(self.payment.transaction_reference),
            'product_code': 'EPAYTEST',
        }

        self.client.get(
            reverse('esewa_payment_success'), {'data': self.callback_data()}
        )

        self.payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)
        self.assertEqual(self.service_request.status, 'QUOTED')
        self.assertFalse(Notification.objects.filter(recipient=self.provider).exists())

    @patch('customers.views._fetch_esewa_transaction_status')
    def test_pending_or_unavailable_status_does_not_confirm(self, status_check):
        status_check.return_value = {
            'status': 'PENDING',
            'total_amount': '1250.00',
            'transaction_uuid': str(self.payment.transaction_reference),
            'product_code': 'EPAYTEST',
        }
        self.client.get(reverse('esewa_payment_success'), {'data': self.callback_data()})
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)

        status_check.return_value = None
        self.client.get(reverse('esewa_payment_success'), {'data': self.callback_data()})
        self.payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)
        self.assertEqual(self.service_request.status, 'QUOTED')

    @patch('customers.views._fetch_esewa_transaction_status')
    def test_authoritative_failure_and_cancellation_never_accept_booking(self, status_check):
        failure_response = {
            'status': 'FAILED',
            'total_amount': '1250.00',
            'transaction_uuid': str(self.payment.transaction_reference),
            'product_code': 'EPAYTEST',
        }
        status_check.return_value = failure_response
        self.client.get(
            reverse('esewa_payment_success'),
            {'data': self.callback_data(status='FAILED')},
        )
        self.payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.FAILED)
        self.assertEqual(self.service_request.status, 'QUOTED')

        cancelled_payment = Payment.objects.create(
            service_request=self.service_request,
            method=Payment.Method.ESEWA,
        )
        status_check.return_value = {
            **failure_response,
            'status': 'CANCELED',
            'transaction_uuid': str(cancelled_payment.transaction_reference),
        }
        self.client.get(
            reverse('esewa_payment_success'),
            {
                'data': self.callback_data(
                    status='CANCELED',
                    transaction_uuid=str(cancelled_payment.transaction_reference),
                )
            },
        )
        cancelled_payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(cancelled_payment.status, Payment.Status.CANCELLED)
        self.assertEqual(self.service_request.status, 'QUOTED')


class MockGatewayResponse:
    def __init__(self, payload, status=200):
        self.payload = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self, limit=-1):
        return self.payload if limit < 0 else self.payload[:limit]


@override_settings(
    KHALTI_SECRET_KEY='khalti-test-secret',
    KHALTI_API_BASE_URL='https://dev.khalti.com/api/v2/',
)
class KhaltiPaymentFlowTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username='khalti-customer', password='test-password', role='CUSTOMER'
        )
        self.other_customer = User.objects.create_user(
            username='other-customer', password='test-password', role='CUSTOMER'
        )
        self.provider = User.objects.create_user(
            username='khalti-provider', password='test-password', role='SERVICER'
        )
        category = Category.objects.create(name='Khalti test category')
        service = ServiceListing.objects.create(
            category=category,
            name='Khalti test service',
            description='Test description',
        )
        self.service_request = ServiceRequest.objects.create(
            customer=self.customer,
            servicer=self.provider,
            service=service,
            status='QUOTED',
            scheduled_date=timezone.now() + timedelta(days=1),
            address='Test address',
            quote_amount=Decimal('1250.25'),
        )
        self.client.force_login(self.customer)

    def make_payment(self, pidx='test-pidx-123'):
        payment = Payment.objects.create(
            service_request=self.service_request,
            method=Payment.Method.KHALTI,
            status=Payment.Status.INITIATED,
        )
        payment.gateway_transaction_reference = pidx
        payment.save(update_fields=('gateway_transaction_reference', 'updated_at'))
        return payment

    def callback(self, payment, **overrides):
        query = {
            'purchase_order_id': str(payment.transaction_reference),
            'pidx': payment.gateway_transaction_reference,
            # These are untrusted and intentionally not used as proof.
            'status': 'Completed',
            'total_amount': '1',
        }
        query.update(overrides)
        return self.client.get(reverse('khalti_payment_return'), query)

    @patch('customers.views.urllib.request.urlopen')
    def test_khalti_is_unavailable_from_customer_quote_acceptance(self, urlopen):
        response = self.client.post(
            reverse('accept_quote', args=[self.service_request.pk]),
            {'payment_method': Payment.Method.KHALTI},
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Payment.objects.filter(
            service_request=self.service_request,
            method=Payment.Method.KHALTI,
        ).exists())
        self.service_request.refresh_from_db()
        self.assertEqual(self.service_request.status, 'QUOTED')
        urlopen.assert_not_called()

        dashboard = self.client.get(reverse('customer_dashboard'))
        self.assertEqual(dashboard.status_code, 200)
        self.assertNotContains(dashboard, 'value="KHALTI"')
        self.assertContains(dashboard, 'Online payment (sandbox)')
        self.assertContains(dashboard, 'Cash on Delivery (COD)')
        self.assertContains(dashboard, 'Pay the provider after service completion')

    @patch('customers.views.urllib.request.urlopen')
    def test_matching_completed_lookup_accepts_and_notifies(self, urlopen):
        payment = self.make_payment()
        urlopen.return_value = MockGatewayResponse({
            'pidx': 'test-pidx-123',
            'total_amount': 125025,
            'status': 'Completed',
            'transaction_id': 'khalti-transaction-1',
        })

        response = self.callback(payment)

        payment.refresh_from_db()
        self.service_request.refresh_from_db()
        request_sent = urlopen.call_args.args[0]
        self.assertEqual(response.status_code, 302)
        self.assertEqual(request_sent.full_url, 'https://dev.khalti.com/api/v2/epayment/lookup/')
        self.assertEqual(request_sent.get_header('Authorization'), 'Key khalti-test-secret')
        self.assertEqual(json.loads(request_sent.data.decode()), {'pidx': 'test-pidx-123'})
        self.assertEqual(payment.status, Payment.Status.COMPLETED)
        self.assertIsNotNone(payment.completed_at)
        self.assertEqual(payment.gateway_transaction_reference, 'test-pidx-123')
        self.assertEqual(self.service_request.status, 'ACCEPTED')
        self.assertEqual(Notification.objects.filter(recipient=self.provider).count(), 1)

    @patch('customers.views.urllib.request.urlopen')
    def test_lookup_pidx_and_amount_mismatches_do_not_confirm(self, urlopen):
        for field, value in (
            ('pidx', 'different-pidx'),
            ('total_amount', 125026),
        ):
            with self.subTest(field=field):
                payment = self.make_payment(pidx=f'pidx-{field}')
                response_payload = {
                    'pidx': payment.gateway_transaction_reference,
                    'total_amount': 125025,
                    'status': 'Completed',
                }
                response_payload[field] = value
                urlopen.return_value = MockGatewayResponse(response_payload)

                self.callback(payment)

                payment.refresh_from_db()
                self.service_request.refresh_from_db()
                self.assertEqual(payment.status, Payment.Status.INITIATED)
                self.assertEqual(self.service_request.status, 'QUOTED')
                self.assertFalse(Notification.objects.filter(recipient=self.provider).exists())

        payment = self.make_payment(pidx='pidx-callback-mismatch')
        urlopen.reset_mock()
        self.callback(payment, pidx='untrusted-other-pidx')
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.INITIATED)
        urlopen.assert_not_called()

    @patch('customers.views.urllib.request.urlopen')
    def test_pending_cancelled_expired_and_failed_statuses(self, urlopen):
        expected = {
            'Pending': Payment.Status.INITIATED,
            'Initiated': Payment.Status.INITIATED,
            'User canceled': Payment.Status.CANCELLED,
            'Expired': Payment.Status.FAILED,
            'Failed': Payment.Status.FAILED,
        }
        for index, (status, expected_status) in enumerate(expected.items()):
            with self.subTest(status=status):
                payment = self.make_payment(pidx=f'pidx-status-{index}')
                response_payload = {
                    'pidx': payment.gateway_transaction_reference,
                    'total_amount': 125025,
                    'status': status,
                    'transaction_id': None,
                }
                if status in ('User canceled', 'Expired'):
                    urlopen.side_effect = HTTPError(
                        'https://dev.khalti.com/api/v2/epayment/lookup/',
                        400,
                        'gateway status',
                        {},
                        io.BytesIO(json.dumps(response_payload).encode()),
                    )
                    urlopen.return_value = None
                else:
                    urlopen.side_effect = None
                    urlopen.return_value = MockGatewayResponse(response_payload)

                self.callback(payment)

                payment.refresh_from_db()
                self.service_request.refresh_from_db()
                self.assertEqual(payment.status, expected_status)
                self.assertEqual(self.service_request.status, 'QUOTED')
                self.assertFalse(Notification.objects.filter(recipient=self.provider).exists())

    @patch('customers.views.urllib.request.urlopen')
    def test_lookup_api_errors_and_malformed_response_do_not_confirm(self, urlopen):
        for bad_response in (
            TimeoutError('private timeout detail'),
            HTTPError(
                'https://dev.khalti.com/api/v2/epayment/lookup/',
                503,
                'unavailable',
                {},
                io.BytesIO(b'private gateway response'),
            ),
            MockGatewayResponse(b'{not-json'),
            MockGatewayResponse(['not', 'an', 'object']),
        ):
            with self.subTest(response=type(bad_response).__name__):
                payment = self.make_payment(pidx=f'pidx-bad-{Payment.objects.count()}')
                if isinstance(bad_response, BaseException):
                    urlopen.side_effect = bad_response
                    urlopen.return_value = None
                else:
                    urlopen.side_effect = None
                    urlopen.return_value = bad_response

                self.callback(payment)

                payment.refresh_from_db()
                self.service_request.refresh_from_db()
                self.assertEqual(payment.status, Payment.Status.INITIATED)
                self.assertEqual(self.service_request.status, 'QUOTED')
                self.assertFalse(Notification.objects.filter(recipient=self.provider).exists())

    @patch('customers.views.urllib.request.urlopen')
    def test_repeated_completed_callback_does_not_duplicate_notification(self, urlopen):
        payment = self.make_payment()
        urlopen.return_value = MockGatewayResponse({
            'pidx': 'test-pidx-123',
            'total_amount': 125025,
            'status': 'Completed',
            'transaction_id': 'khalti-transaction-1',
        })

        self.callback(payment)
        self.callback(payment)

        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.COMPLETED)
        self.assertEqual(Notification.objects.filter(recipient=self.provider).count(), 1)
        self.assertEqual(urlopen.call_count, 1)

    @patch('customers.views.urllib.request.urlopen')
    def test_customer_cannot_verify_another_customers_payment(self, urlopen):
        payment = self.make_payment()
        self.client.force_login(self.other_customer)

        response = self.callback(payment)

        payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(payment.status, Payment.Status.INITIATED)
        self.assertEqual(self.service_request.status, 'QUOTED')
        urlopen.assert_not_called()
