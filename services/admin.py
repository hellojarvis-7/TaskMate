
from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html

from .models import Category, ServiceListing


class ServiceCatalogueAdmin(admin.ModelAdmin):
    change_list_template = 'admin/services/change_list.html'

    def changelist_view(self, request, extra_context=None):
        context = dict(extra_context or {})
        context['title'] = (
            'Service categories'
            if self.model is Category
            else 'Service catalogue'
        )
        return super().changelist_view(request, extra_context=context)


@admin.register(Category)
class CategoryAdmin(ServiceCatalogueAdmin):
    list_display = ('name', 'service_count', 'description_summary', 'has_image')
    list_display_links = ('name',)
    search_fields = ('name', 'description')
    ordering = ('name',)
    list_per_page = 25
    fields = ('name', 'description', 'image')

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _service_count=Count('services', distinct=True),
        )

    @admin.display(description='Services', ordering='_service_count')
    def service_count(self, obj):
        return obj._service_count

    @admin.display(description='Description')
    def description_summary(self, obj):
        if not obj.description:
            return '—'
        return obj.description[:90] + ('…' if len(obj.description) > 90 else '')

    @admin.display(description='Image', boolean=True)
    def has_image(self, obj):
        return bool(obj.image)


@admin.register(ServiceListing)
class ServiceListingAdmin(ServiceCatalogueAdmin):
    list_display = (
        'name',
        'category',
        'service_source',
        'is_active',
    )
    list_filter = ('category', 'is_active', 'is_provider_submitted')
    search_fields = ('name', 'description', 'category__name')
    list_select_related = ('category',)
    ordering = ('category__name', 'name')
    list_per_page = 25
    fields = (
        'name',
        'category',
        'description',
        'is_active',
        'is_provider_submitted',
    )
    readonly_fields = ('is_provider_submitted',)

    @admin.display(description='Source', ordering='is_provider_submitted')
    def service_source(self, obj):
        if obj.is_provider_submitted:
            return format_html(
                '<span class="ks-service-source ks-service-source-provider">'
                'Provider-submitted</span>'
            )
        return format_html(
            '<span class="ks-service-source ks-service-source-catalogue">'
            'Catalogue</span>'
        )

    def get_readonly_fields(self, request, obj=None):
        readonly_fields = list(super().get_readonly_fields(request, obj))
        if obj and obj.is_provider_submitted:
            from servicers.models import ProviderProfile, ProviderServiceDocument

            can_activate = ProviderServiceDocument.objects.filter(
                service=obj,
                status=ProviderServiceDocument.Status.APPROVED,
                provider__application_status=ProviderProfile.ApplicationStatus.APPROVED,
            ).exists()
            if not can_activate:
                readonly_fields.append('is_active')
        return readonly_fields
