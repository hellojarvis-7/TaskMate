
from django.db import models
from django.conf import settings


class ProviderProfile(models.Model):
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


class ProviderPortfolioImage(models.Model):
    profile = models.ForeignKey(
        ProviderProfile,
        on_delete=models.CASCADE,
        related_name='portfolio_images'
    )

    image = models.ImageField(
        upload_to='provider_portfolio/'
    )

    caption = models.CharField(
        max_length=255,
        blank=True
    )

    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Portfolio image - {self.profile.user.username}"
