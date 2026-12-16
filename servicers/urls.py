
from django.urls import path
from . import views

urlpatterns = [
    # Provider pages
    path('dashboard/', views.dashboard_view, name='servicer_dashboard'),
    path('profile/', views.provider_profile_view, name='provider_profile'),
    path('portfolio/', views.provider_portfolio_view, name='provider_portfolio'),
    path('jobs/', views.provider_jobs_view, name='provider_jobs'),
    path('open-requests/', views.provider_open_requests_view, name='provider_open_requests'),
    path('reviews/', views.provider_reviews_view, name='provider_reviews'),
    path('location/', views.provider_location_view, name='provider_location'),

    # Job actions
    path('job/<int:job_id>/quote/', views.send_quote, name='send_quote'),
    path('job/<int:job_id>/claim/', views.claim_open_request, name='claim_open_request'),
    path('job/<int:job_id>/complete/', views.complete_job, name='complete_job'),
    path('payment/<int:payment_id>/confirm-cash/', views.confirm_cash_payment, name='confirm_cash_payment'),

    # Location action
    path('location/save/', views.save_provider_location, name='save_provider_location'),

    # Profile actions
    path('profile/edit/', views.edit_provider_profile, name='edit_provider_profile'),

    # Portfolio action
    path('portfolio/upload/', views.upload_portfolio_image, name='upload_portfolio_image'),
]
