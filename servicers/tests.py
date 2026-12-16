from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from customers.models import Payment, ServiceRequest
from services.models import Category, ServiceListing
from users.models import User


class CashCollectionConfirmationTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username='cod-customer', password='test-password', role='CUSTOMER'
        )
        self.provider = User.objects.create_user(
            username='cod-provider',
            password='test-password',
            role='SERVICER',
            is_approved=True,
        )
        category = Category.objects.create(name='COD test category')
        service = ServiceListing.objects.create(
            category=category,
            name='COD test service',
            description='Test description',
        )
        self.service_request = ServiceRequest.objects.create(
            customer=self.customer,
            servicer=self.provider,
            service=service,
            status='ACCEPTED',
            scheduled_date=timezone.now() + timedelta(days=1),
            address='Test address',
            quote_amount=Decimal('125.00'),
        )
        self.payment = Payment.objects.create(
            service_request=self.service_request,
            method=Payment.Method.CASH,
        )
        self.client.force_login(self.provider)

    def confirm_url(self):
        return reverse('confirm_cash_payment', args=[self.payment.pk])

    def test_cash_collection_is_blocked_until_service_is_completed(self):
        response = self.client.post(self.confirm_url())

        self.assertEqual(response.status_code, 404)
        self.payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)
        self.assertIsNone(self.payment.completed_at)
        self.assertEqual(self.service_request.status, 'ACCEPTED')

    def test_completed_service_allows_cash_confirmation_once(self):
        self.service_request.status = 'COMPLETED'
        self.service_request.save(update_fields=('status',))

        response = self.client.post(self.confirm_url())

        self.assertEqual(response.status_code, 302)
        self.payment.refresh_from_db()
        self.service_request.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.COMPLETED)
        self.assertIsNotNone(self.payment.completed_at)
        self.assertEqual(self.service_request.status, 'COMPLETED')

        duplicate_response = self.client.post(self.confirm_url())
        self.assertEqual(duplicate_response.status_code, 404)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.COMPLETED)
