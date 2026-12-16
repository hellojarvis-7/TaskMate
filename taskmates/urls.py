
from django.contrib import admin
from django.urls import path, include
from django.views.generic import TemplateView
from django.conf import settings
from django.conf.urls.static import static
from . import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('admin-analytics/', views.admin_analytics_api, name='admin_analytics_api'),
    path('users/', include('users.urls')),
    path('chatbot/', include('chatbot.urls')),
    path('customers/', include('customers.urls')),
    path('servicers/', include('servicers.urls')),
    path('notifications/', include('notifications.urls')),
    path('about/', TemplateView.as_view(template_name='about.html'), name='about_us'),
    path('contact/', views.contact_view, name='contact_us'),
    path('', TemplateView.as_view(template_name='landing.html'), name='home'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
