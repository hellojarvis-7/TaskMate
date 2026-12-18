from django import forms

from users.models import User


class CustomerProfileForm(forms.ModelForm):
    phone_number = forms.RegexField(
        regex=r'\A[0-9]{10}\Z',
        required=False,
        min_length=10,
        max_length=10,
        error_messages={
            'invalid': 'Enter exactly 10 digits.',
            'min_length': 'Enter exactly 10 digits.',
            'max_length': 'Enter exactly 10 digits.',
        },
        widget=forms.TextInput(attrs={
            'autocomplete': 'tel',
            'inputmode': 'numeric',
            'maxlength': '10',
            'minlength': '10',
            'pattern': '[0-9]{10}',
            'placeholder': '10-digit phone number',
        }),
        label='Phone number',
    )

    class Meta:
        model = User
        fields = (
            'first_name',
            'last_name',
            'email',
            'phone_number',
            'location_address',
        )
        widgets = {
            'first_name': forms.TextInput(attrs={
                'autocomplete': 'given-name',
                'placeholder': 'First name',
            }),
            'last_name': forms.TextInput(attrs={
                'autocomplete': 'family-name',
                'placeholder': 'Last name',
            }),
            'email': forms.EmailInput(attrs={
                'autocomplete': 'email',
                'placeholder': 'Email address',
            }),
            'location_address': forms.Textarea(attrs={
                'autocomplete': 'street-address',
                'rows': 2,
                'placeholder': 'Your address',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')
