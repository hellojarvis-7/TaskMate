from pathlib import Path

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


MAX_VERIFICATION_DOCUMENT_SIZE = 5 * 1024 * 1024
MAX_PROFILE_IMAGE_SIZE = 2 * 1024 * 1024
ALLOWED_DOCUMENT_EXTENSIONS = {'.pdf', '.jpg', '.jpeg', '.png'}


def validate_verification_document(upload):
    extension = Path(upload.name).suffix.lower()
    if extension not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise ValidationError('Upload a PDF, JPG, JPEG, or PNG file.')
    if upload.size > MAX_VERIFICATION_DOCUMENT_SIZE:
        raise ValidationError('Each verification document must be 5 MB or smaller.')

    header = upload.read(8)
    upload.seek(0)
    if extension == '.pdf':
        valid_content = header.startswith(b'%PDF-')
    else:
        try:
            with Image.open(upload) as image:
                image.verify()
            valid_content = True
        except (UnidentifiedImageError, OSError, ValueError):
            valid_content = False
        finally:
            upload.seek(0)

    if not valid_content:
        raise ValidationError('The file contents do not match the selected file type.')


def validate_profile_image(upload):
    if upload.size > MAX_PROFILE_IMAGE_SIZE:
        raise ValidationError('Images must be 2 MB or smaller.')
    if Path(upload.name).suffix.lower() not in {'.jpg', '.jpeg', '.png'}:
        raise ValidationError('Upload a JPG, JPEG, or PNG image.')
