
from django.urls import path
from . import views

urlpatterns = [
    # Provider pages
    path('dashboard/', views.dashboard_view, name='servicer_dashboard'),
    path('profile/', views.provider_profile_view, name='provider_profile'),
    path('payments/', views.provider_payments, name='provider_payments'),
    path('jobs/', views.provider_jobs_view, name='provider_jobs'),
    path('reviews/', views.provider_reviews_view, name='provider_reviews'),
    path('location/', views.provider_location_view, name='provider_location'),
    path(
        'documents/<str:document_type>/<int:document_id>/',
        views.provider_document_file,
        name='provider_document_file',
    ),

    # Job actions
    path('job/<int:job_id>/quote/', views.send_quote, name='send_quote'),
    path('job/<int:job_id>/complete/', views.complete_job, name='complete_job'),

    # Location action
    path('location/save/', views.save_provider_location, name='save_provider_location'),

    # Profile actions
    path('profile/edit/', views.edit_provider_profile, name='edit_provider_profile'),
]
