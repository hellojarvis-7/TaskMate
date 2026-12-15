
from django import forms

from .models import ProviderProfile, ProviderPortfolioImage
from services.models import ServiceListing


class ProviderProfileForm(forms.ModelForm):

    offered_services = forms.ModelMultipleChoiceField(
        queryset=ServiceListing.objects.filter(is_active=True),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Services You Provide'
    )
    working_days = forms.MultipleChoiceField(
        choices=[
            ('Monday', 'Monday'),
            ('Tuesday', 'Tuesday'),
            ('Wednesday', 'Wednesday'),
            ('Thursday', 'Thursday'),
            ('Friday', 'Friday'),
            ('Saturday', 'Saturday'),
            ('Sunday', 'Sunday'),
        ],
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Working Days'
    )

    class Meta:
        model = ProviderProfile
        fields = [
            'professional_title',
            'bio',
            'years_experience',
            'skills',
            'service_area',
            'profile_photo',
            'offered_services',
            'working_days',
            'working_start_time',
            'working_end_time',
        ]

        widgets = {
            'professional_title': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Example: Professional Electrician'
                }
            ),
            'bio': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 5,
                    'placeholder': 'Tell customers about yourself and your work...'
                }
            ),
            'years_experience': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'min': 0
                }
            ),
            'skills': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Example: Wiring, installation, troubleshooting'
                }
            ),
            'service_area': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Example: Bhaktapur, Kathmandu'
                }
            ),
           'working_start_time': forms.TimeInput(
                attrs={
                    'class': 'form-control',
                    'type': 'time'
                }
            ),
            'working_end_time': forms.TimeInput(
                attrs={
                    'class': 'form-control',
                    'type': 'time'
                }
            ),
        }


class ProviderPortfolioImageForm(forms.ModelForm):

    class Meta:
        model = ProviderPortfolioImage
        fields = ['image', 'caption']

        widgets = {
            'image': forms.ClearableFileInput(
                attrs={'class': 'form-control'}
            ),
            'caption': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Describe this completed work'
                }
            ),
        }
