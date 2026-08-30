from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import views

urlpatterns = [
    # Public & Authentication Routes
    path('', views.home_view, name='home'),
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Profile Management
    path('profile/edit/', views.edit_profile_view, name='edit_profile'),

    # Match Discovery & Feed
    path('matches/', views.matches_view, name='matches'),

    # Payment Integration (Paystack Contact Unlock)
    path('unlock/<int:target_user_id>/', views.initialize_payment, name='unlock_contact'),
    path('unlock-initialize/<int:target_user_id>/', views.initialize_payment, name='initialize_payment'),
    path('payment/callback/', views.payment_callback, name='payment_callback'),

    # Moderation & Reporting
    path('report/<int:target_user_id>/', views.report_user_view, name='report_user'),

    # Informational Pages
    path('how-it-works/', views.how_it_works_view, name='how_it_works'),
    path('terms/', views.terms_view, name='terms'),
    path('privacy/', views.privacy_view, name='privacy'),
    path('product/', views.product_view, name='product'),
    path('coming-soon/', views.coming_soon_view, name='coming_soon'),
    # Private Admin Dashboard
    path('dashboard/', views.custom_admin_dashboard, name='custom_admin'),
]

# Serve user-uploaded media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)