
from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User
from services.models import ServiceListing
from servicers.models import ProviderProfile


class CustomUserCreationForm(UserCreationForm):

    offered_services = forms.ModelMultipleChoiceField(
        queryset=ServiceListing.objects.filter(is_active=True),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Services You Provide'
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
            'username',
            'email',
            'role',
            'phone_number'
        )

    def save(self, commit=True):
        user = super().save(commit=commit)

        if commit and user.role == 'SERVICER':
            profile, created = ProviderProfile.objects.get_or_create(
                user=user
            )
            profile.offered_services.set(
                self.cleaned_data['offered_services']
            )

            user.is_approved = False
            user.save(update_fields=['is_approved'])

        return user
