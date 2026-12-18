
import csv
from django.urls import reverse
from django.utils.html import format_html
from django.contrib import admin
from django.http import HttpResponse
from .models import Payment, Review, ServiceRequest, ServiceRequestPhoto


@admin.action(description='Export Selected Requests as CSV')
def export_as_csv(modeladmin, request, queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="service_requests.csv"'
    writer = csv.writer(response)
    writer.writerow(['ID', 'Customer', 'Servicer', 'Service', 'Status', 'Request Date'])

    for obj in queryset:
        writer.writerow([
            obj.id,
            obj.customer.username if obj.customer else '',
            obj.servicer.username if obj.servicer else '',
            obj.service.name if obj.service else '',
            obj.status,
            obj.request_date
        ])

    return response


class ServiceRequestPhotoInline(admin.TabularInline):
    model = ServiceRequestPhoto
    extra = 0


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'customer',
        'servicer',
        'service',
        'status',
        'scheduled_date',
        'request_date',
    )
    list_filter = ('status', 'service')
    search_fields = (
        '=id',
        'customer__username',
        'servicer__username',
        'service__name',
    )
    list_select_related = ('customer', 'servicer', 'service')
    date_hierarchy = 'request_date'
    actions = (export_as_csv,)
    inlines = (ServiceRequestPhotoInline,)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'service_request',
        'customer',
        'provider',
        'method',
        'status',
        'bill',
        'completed_at',
        'amount',
        'created_at',
    )
    list_filter = ('status', 'completed_at')
    search_fields = (
        '=service_request__id',
        'service_request__customer__username',
        'service_request__servicer__username',
        'service_request__service__name',
        '=transaction_reference',
        '=gateway_transaction_reference',
    )
    list_select_related = (
        'service_request',
        'service_request__customer',
        'service_request__servicer',
        'service_request__service',
    )
    date_hierarchy = 'created_at'
    readonly_fields = (
        'service_request',
        'method',
        'status',
        'amount',
        'currency',
        'transaction_reference',
        'bill',
        'created_at',
        'updated_at',
        'completed_at',
    )
    fieldsets = (
        ('Booking and payment', {
            'fields': ('service_request', 'method', 'status', 'amount', 'currency'),
        }),
        ('Transaction details', {
            'fields': ('transaction_reference', 'bill'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'completed_at'),
        }),
    )

    @admin.display(description='Bill')
    def bill(self, obj):
        if obj.status != Payment.Status.COMPLETED or obj.service_request.status != 'COMPLETED':
            return '—'
        return format_html('<a href="{}">KS-{}</a>', reverse('booking_bill', args=[obj.service_request_id]), obj.pk)

    @admin.display(description='Customer')
    def customer(self, obj):
        return obj.service_request.customer

    @admin.display(description='Provider')
    def provider(self, obj):
        return obj.service_request.servicer or 'Unassigned'

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ServiceRequestPhoto)
class ServiceRequestPhotoAdmin(admin.ModelAdmin):
    list_display = ('id', 'service_request', 'uploaded_at')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('service_request', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = (
        'service_request__customer__username',
        'service_request__servicer__username',
        'service_request__service__name',
        'feedback',
    )
    list_select_related = (
        'service_request',
        'service_request__customer',
        'service_request__servicer',
        'service_request__service',
    )
    date_hierarchy = 'created_at'
