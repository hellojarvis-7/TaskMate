
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from .storage import private_document_storage


def service_document_upload_path(instance, filename):
    return (
        f'provider-verification/{instance.provider.user_id}/services/'
        f'{instance.service_id}/{filename}'
    )


def general_document_upload_path(instance, filename):
    return (
        f'provider-verification/{instance.provider.user_id}/general/'
        f'{instance.document_type}/{filename}'
    )


class ProviderProfile(models.Model):
    class ApplicationStatus(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PENDING = 'PENDING', 'Pending review'
        APPROVED = 'APPROVED', 'Approved'
        CHANGES_REQUESTED = 'CHANGES', 'Changes requested'
        REJECTED = 'REJECTED', 'Rejected'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='provider_profile'
    )

    offered_services = models.ManyToManyField(
        'services.ServiceListing',
        blank=True,
        related_name='providers'
    )

    professional_title = models.CharField(
        max_length=150,
        blank=True
    )

    bio = models.TextField(blank=True)

    years_experience = models.PositiveSmallIntegerField(default=0)

    skills = models.TextField(
        blank=True,
        help_text='List your skills and specializations.'
    )

    service_area = models.CharField(
        max_length=255,
        blank=True
    )
    city = models.CharField(max_length=100, blank=True)
    company_name = models.CharField(max_length=150, blank=True)
    business_registration_number = models.CharField(max_length=100, blank=True)
    company_address = models.CharField(max_length=255, blank=True)
    company_email = models.EmailField(blank=True)
    company_phone_number = models.CharField(max_length=20, blank=True)
    company_website = models.URLField(blank=True)
    company_description = models.TextField(blank=True)
    company_logo = models.ImageField(
        upload_to='provider_companies/',
        null=True,
        blank=True,
    )
    application_status = models.CharField(
        max_length=10,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.DRAFT,
    )
    application_rejection_reason = models.TextField(
        blank=True,
        verbose_name='Administrator feedback',
    )
    application_submitted_at = models.DateTimeField(null=True, blank=True)
    application_reviewed_at = models.DateTimeField(null=True, blank=True)
    application_reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_provider_applications',
    )
    service_radius_km = models.PositiveSmallIntegerField(null=True, blank=True)
    working_days = models.JSONField(
        default=list,
        blank=True
    )

    working_start_time = models.TimeField(
        null=True,
        blank=True
    )

    working_end_time = models.TimeField(
        null=True,
        blank=True
    )

    profile_photo = models.ImageField(
        upload_to='provider_profiles/',
        null=True,
        blank=True
    )

    def __str__(self):
        return f"Provider Profile - {self.user.username}"

    def clean(self):
        super().clean()
        if (
            self.application_status in (
                self.ApplicationStatus.REJECTED,
                self.ApplicationStatus.CHANGES_REQUESTED,
            )
            and not self.application_rejection_reason.strip()
        ):
            raise ValidationError({
                'application_rejection_reason':
                    'Provide feedback when rejecting or requesting changes.'
            })


class ProviderServiceDocument(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PENDING = 'PENDING', 'Pending review'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    provider = models.ForeignKey(
        ProviderProfile,
        on_delete=models.CASCADE,
        related_name='service_documents',
    )
    service = models.ForeignKey(
        'services.ServiceListing',
        on_delete=models.PROTECT,
        related_name='provider_documents',
    )
    document = models.FileField(
        upload_to=service_document_upload_path,
        storage=private_document_storage,
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    rejection_reason = models.TextField(blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_provider_service_documents',
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('provider', 'service'),
                name='unique_provider_service_document',
            ),
        ]

    def clean(self):
        super().clean()
        if self.status == self.Status.REJECTED and not self.rejection_reason.strip():
            raise ValidationError({
                'rejection_reason': 'Provide a reason when rejecting this service.'
            })

    def __str__(self):
        return f"{self.provider.user.username} - {self.service.name}"


class ProviderVerificationDocument(models.Model):
    class DocumentType(models.TextChoices):
        IDENTITY = 'IDENTITY', 'Identity verification'
        BUSINESS = 'BUSINESS', 'Business registration'
        OTHER = 'OTHER', 'Other supporting document'

    provider = models.ForeignKey(
        ProviderProfile,
        on_delete=models.CASCADE,
        related_name='verification_documents',
    )
    document_type = models.CharField(max_length=10, choices=DocumentType.choices)
    document = models.FileField(
        upload_to=general_document_upload_path,
        storage=private_document_storage,
    )
    uploaded_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('provider', 'document_type'),
                name='unique_provider_verification_document',
            ),
        ]

    def __str__(self):
        return f"{self.provider.user.username} - {self.get_document_type_display()}"


class ProviderVerificationReview(models.Model):
    profile = models.ForeignKey(
        ProviderProfile,
        on_delete=models.CASCADE,
        related_name='verification_reviews',
    )
    service_document = models.ForeignKey(
        ProviderServiceDocument,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='review_history',
    )
    service_name = models.CharField(max_length=150, blank=True)
    status = models.CharField(
        max_length=10,
        choices=ProviderProfile.ApplicationStatus.choices,
    )
    comment = models.TextField(blank=True)
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='provider_verification_reviews',
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        target = self.service_name or 'Application'
        return f"{target} - {self.get_status_display()}"
