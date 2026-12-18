from django.db import migrations


def sync_approved_documents(apps, schema_editor):
    db = schema_editor.connection.alias
    Document = apps.get_model('servicers', 'ProviderServiceDocument')
    Review = apps.get_model('servicers', 'ProviderVerificationReview')
    pending = Document.objects.using(db).select_related('provider', 'service').filter(
        provider__application_status='APPROVED',
        provider__application_reviewed_at__isnull=False,
        status='PENDING',
    ).exclude(document='')
    for doc in pending:
        profile = doc.provider
        if doc.submitted_at and doc.submitted_at > profile.application_reviewed_at:
            continue
        if not profile.offered_services.filter(pk=doc.service_id).exists():
            continue
        updated = Document.objects.using(db).filter(pk=doc.pk, status='PENDING').update(
            status='APPROVED', reviewed_by_id=profile.application_reviewed_by_id,
            reviewed_at=profile.application_reviewed_at, rejection_reason='',
        )
        if not updated:
            continue
        if doc.service.is_provider_submitted:
            doc.service.is_active = True
            doc.service.save(using=db, update_fields=['is_active'])
        Review.objects.using(db).create(
            profile_id=profile.pk, service_document_id=doc.pk, service_name=doc.service.name,
            reviewer_id=profile.application_reviewed_by_id, status='APPROVED',
            comment='Automatically synchronized with previous application approval.',
        )


class Migration(migrations.Migration):
    dependencies = [
        ('servicers', '0008_alter_providerprofile_application_rejection_reason'),
        ('services', '0003_servicelisting_is_provider_submitted'),
    ]
    operations = [migrations.RunPython(sync_approved_documents, migrations.RunPython.noop)]
