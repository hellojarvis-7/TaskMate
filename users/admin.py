from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.db.models import Q
from .models import User

class CustomUserAdmin(UserAdmin):
    model = User
    list_display = (
        'username',
        'email',
        'role',
        'is_active',
        'is_blocked',
        'is_staff',
    )
    list_filter = ('role', 'is_active', 'is_blocked', 'is_staff')
    search_fields = ('username', 'email', 'phone_number')
    ordering = ('username',)
    fieldsets = UserAdmin.fieldsets + (
        ('KaamSathi Info', {
            'fields': (
                'role',
                'is_blocked',
                'phone_number',
                'location_address',
                'profile_picture',
            ),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).exclude(
            Q(role='ADMIN') | Q(is_staff=True) | Q(is_superuser=True)
        )

admin.site.register(User, CustomUserAdmin)
