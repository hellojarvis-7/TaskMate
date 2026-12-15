
from django.contrib import admin
from .models import ProviderProfile, ProviderPortfolioImage


class ProviderPortfolioImageInline(admin.TabularInline):
    model = ProviderPortfolioImage
    extra = 1


@admin.register(ProviderProfile)
class ProviderProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'professional_title',
        'years_experience',
        'service_area',
    )

    search_fields = (
        'user__username',
        'user__email',
        'professional_title',
    )

    filter_horizontal = ('offered_services',)

    inlines = [ProviderPortfolioImageInline]
