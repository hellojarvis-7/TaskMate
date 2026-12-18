import string

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class PasswordRulesValidator:
    def validate(self, password, user=None):
        errors = []
        if len(password) > 8:
            errors.append(ValidationError(
                _('Password must be no more than 8 characters.'),
                code='password_too_long',
            ))
        if not any(character.isdigit() for character in password):
            errors.append(ValidationError(
                _('Password must include at least one number.'),
                code='password_missing_number',
            ))
        if not any(character in string.punctuation for character in password):
            errors.append(ValidationError(
                _('Password must include at least one special character.'),
                code='password_missing_special',
            ))
        if errors:
            raise ValidationError(errors)

    def get_help_text(self):
        return _(
            'Password must be no more than 8 characters and include a number '
            'and a special character.'
        )
