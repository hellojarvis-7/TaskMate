
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from decimal import Decimal
import uuid
from services.models import ServiceListing


class ServiceRequest(models.Model):
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('QUOTED', 'Quotation Sent'),
        ('ACCEPTED', 'Accepted'),
        ('REJECTED', 'Rejected'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='requests_made'
    )
    servicer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='jobs_assigned'
    )
    service = models.ForeignKey(ServiceListing, on_delete=models.CASCADE)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING'
    )
    request_date = models.DateTimeField(auto_now_add=True)
    scheduled_date = models.DateTimeField()
    address = models.TextField()
    share_booking_location = models.BooleanField(default=False)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    notes = models.TextField(blank=True)

    # Provider quotation details
    quote_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )
    quote_explanation = models.TextField(blank=True)

    @property
    def current_payment(self):
        # A legacy pending cash choice is unpaid, not proof of a cash handoff.
        payments = list(self.payments.all())
        for status in (Payment.Status.COMPLETED, Payment.Status.INITIATED, Payment.Status.PENDING):
            for payment in payments:
                if payment.status == status and not (
                    status == Payment.Status.PENDING and payment.method == Payment.Method.CASH
                ):
                    return payment
        return None

    def __str__(self):
        return f"Req #{self.id} - {self.service.name} by {self.customer.username}"


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = 'CASH', 'Cash'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        INITIATED = 'INITIATED', 'Initiated'
        COMPLETED = 'COMPLETED', 'Completed'
        FAILED = 'FAILED', 'Failed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    service_request = models.ForeignKey(
        ServiceRequest,
        on_delete=models.PROTECT,
        related_name='payments',
    )
    method = models.CharField(max_length=10, choices=Method.choices, default=Method.CASH)
    bill_details = models.JSONField(default=dict, blank=True, editable=False)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        editable=False,
    )
    currency = models.CharField(
        max_length=3,
        choices=(('NPR', 'Nepalese Rupee'),),
        default='NPR',
        editable=False,
    )
    transaction_reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )
    gateway_transaction_reference = models.CharField(
        max_length=255,
        blank=True,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ('-created_at',)
        indexes = [
            models.Index(
                fields=('service_request', 'status'),
                name='pay_req_status_idx',
            ),
            models.Index(
                fields=('status', 'created_at'),
                name='pay_status_time_idx',
            ),
        ]
        constraints = [
            models.CheckConstraint(
                check=models.Q(amount__gt=Decimal('0.00')),
                name='pay_amount_positive',
            ),
            models.CheckConstraint(
                check=models.Q(currency='NPR'),
                name='pay_currency_npr',
            ),
            models.UniqueConstraint(
                fields=('service_request',),
                condition=models.Q(status='COMPLETED'),
                name='pay_one_complete_req',
            ),
            models.UniqueConstraint(
                fields=('method', 'gateway_transaction_reference'),
                condition=(
                    models.Q(gateway_transaction_reference__isnull=False)
                    & ~models.Q(gateway_transaction_reference='')
                ),
                name='pay_gateway_ref_unique',
            ),
        ]

    def save(self, *args, **kwargs):
        if self._state.adding:
            if not self.service_request_id:
                raise ValidationError({
                    'service_request': 'A service request is required to create a payment.'
                })
            try:
                quoted_amount = ServiceRequest.objects.values_list(
                    'quote_amount', flat=True
                ).get(pk=self.service_request_id)
            except ServiceRequest.DoesNotExist as exc:
                raise ValidationError({
                    'service_request': 'The service request does not exist.'
                }) from exc
            if (
                quoted_amount is None
                or not quoted_amount.is_finite()
                or quoted_amount <= Decimal('0.00')
            ):
                raise ValidationError({
                    'service_request': 'A positive provider quote is required to create a payment.'
                })
            # Snapshot the persisted quote; never accept a client-supplied amount.
            self.amount = quoted_amount

        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.get_method_display()} payment for request #{self.service_request_id}'


class ServiceRequestPhoto(models.Model):
    service_request = models.ForeignKey(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name='photos'
    )
    image = models.ImageField(upload_to='service_requests/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Photo for Request #{self.service_request.id}"


class Review(models.Model):
    service_request = models.OneToOneField(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name='review'
    )
    rating = models.IntegerField(choices=[(i, i) for i in range(1, 6)])
    feedback = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.rating} Stars by {self.service_request.customer.username}"
