from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from servicers.models import ProviderProfile, ProviderServiceDocument
from .models import Category, ServiceListing


class ServiceCatalogueAdminTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username='catalogue-admin',
            email='catalogue-admin@example.com',
            password='test-password',
        )
        self.client.force_login(self.admin)

    def test_services_app_has_separate_manage_and_add_actions(self):
        response = self.client.get(
            reverse('admin:app_list', kwargs={'app_label': 'services'})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Manage categories')
        self.assertContains(response, 'Add category')
        self.assertContains(response, 'Manage services')
        self.assertContains(response, 'Add service')

    def test_admin_can_add_a_service_category(self):
        add_url = reverse('admin:services_category_add')
        response = self.client.get(add_url)
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            add_url,
            {
                'name': 'Home Cleaning',
                'description': 'Cleaning and household upkeep.',
                '_save': 'Save',
            },
        )

        self.assertRedirects(
            response,
            reverse('admin:services_category_changelist'),
        )
        self.assertTrue(
            Category.objects.filter(
                name='Home Cleaning',
                description='Cleaning and household upkeep.',
            ).exists()
        )

    def test_category_list_shows_service_count_and_add_category_action(self):
        category = Category.objects.create(name='Plumbing')
        ServiceListing.objects.create(
            category=category,
            name='Tap repair',
            description='Repair leaking taps.',
        )

        response = self.client.get(reverse('admin:services_category_changelist'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Service categories')
        self.assertContains(response, 'Add category')
        self.assertEqual(
            response.content.decode().count(
                'href="/admin/services/category/add/"'
            ),
            1,
        )
        self.assertEqual(
            response.context['cl'].result_list[0]._service_count,
            1,
        )

    def test_unverified_provider_service_cannot_be_activated_from_catalogue(self):
        provider = get_user_model().objects.create_user(
            username='catalogue-provider',
            password='test-password',
            role='SERVICER',
        )
        category = Category.objects.create(name='Provider services')
        service = ServiceListing.objects.create(
            category=category,
            name='Provider submitted service',
            description='Awaiting verification.',
            is_active=False,
            is_provider_submitted=True,
        )
        ProviderProfile.objects.create(user=provider)

        response = self.client.get(
            reverse('admin:services_servicelisting_change', args=(service.pk,))
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            'is_active',
            response.context['adminform'].form.fields,
        )

    def test_verified_provider_service_can_be_managed_after_both_reviews(self):
        provider = get_user_model().objects.create_user(
            username='verified-catalogue-provider',
            password='test-password',
            role='SERVICER',
        )
        profile = ProviderProfile.objects.create(
            user=provider,
            application_status=ProviderProfile.ApplicationStatus.APPROVED,
        )
        category = Category.objects.create(name='Verified services')
        service = ServiceListing.objects.create(
            category=category,
            name='Verified provider service',
            description='Approved for the catalogue.',
            is_active=True,
            is_provider_submitted=True,
        )
        ProviderServiceDocument.objects.create(
            provider=profile,
            service=service,
            document='provider-verification/verified.pdf',
            status=ProviderServiceDocument.Status.APPROVED,
        )

        response = self.client.get(
            reverse('admin:services_servicelisting_change', args=(service.pk,))
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            'is_active',
            response.context['adminform'].form.fields,
        )
