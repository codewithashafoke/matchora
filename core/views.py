import json
import requests
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.conf import settings
from django.http import JsonResponse, HttpResponseBadRequest
from django.db.models import Sum, Q, Count
from decimal import Decimal

from .models import *
from .forms import ProfileForm, ReportForm, PlatformSettingForm


# -----------------------------------------------------------------------------
# HELPERS
# -----------------------------------------------------------------------------
def get_unlock_fee(profile=None):
    """Fetches unlock price based on profile looking_for choice or fallback setting."""
    if profile and hasattr(profile, 'get_unlock_fee'):
        return profile.get_unlock_fee()
    setting = PlatformSetting.objects.first()
    return setting.unlock_fee if setting else Decimal('7000.00')


def is_admin(user):
    return user.is_authenticated and user.is_staff


# -----------------------------------------------------------------------------
# PUBLIC & AUTH VIEWS
# -----------------------------------------------------------------------------
def home_view(request):
    """Homepage view."""
    if request.user.is_authenticated:
        return redirect('matches')
    return render(request, 'core/index.html')


def signup_view(request):
    """User registration view supporting email as primary identifier."""
    if request.user.is_authenticated:
        return redirect('matches')

    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        full_name = request.POST.get('full_name', '').strip()
        password = request.POST.get('password1') or request.POST.get('password')
        username = request.POST.get('username', '').strip()

        if not username:
            username = email.split('@')[0] if '@' in email else email

        if not email or not password:
            messages.error(request, "Please fill in all required fields.")
            return render(request, 'core/signup.html')

        if User.objects.filter(Q(email__iexact=email) | Q(username__iexact=username)).exists():
            messages.error(request, "An account with this email or username already exists.")
            return render(request, 'core/signup.html')

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=full_name
        )
        
        location = request.POST.get('location')
        profile, _ = Profile.objects.get_or_create(user=user)
        if location:
            profile.location = location
            profile.save()

        login(request, user)
        messages.success(request, "Account created! Please complete your profile.")
        return redirect('edit_profile')

    return render(request, 'core/signup.html')


def login_view(request):
    """User login view supporting authentication by username OR email address."""
    if request.user.is_authenticated:
        return redirect('matches')

    if request.method == 'POST':
        login_input = request.POST.get('username', '').strip()
        password = request.POST.get('password')

        user = None

        if '@' in login_input:
            try:
                user_obj = User.objects.get(email__iexact=login_input)
                user = authenticate(request, username=user_obj.username, password=password)
            except User.DoesNotExist:
                user = None
        else:
            user = authenticate(request, username=login_input, password=password)

        if user is not None:
            login(request, user)
            return redirect('matches')
        else:
            messages.error(request, "Invalid username/email or password.")

    return render(request, 'core/login.html')


def logout_view(request):
    """User logout view."""
    logout(request)
    return redirect('home')


# -----------------------------------------------------------------------------
# PROFILE VIEWS
# -----------------------------------------------------------------------------
@login_required
def edit_profile_view(request):
    """Create or update profile details using ProfileForm with 18+ validation."""
    profile, _ = Profile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully!")
            return redirect('matches')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{error}")
    else:
        form = ProfileForm(instance=profile)

    return render(request, 'core/edit_profile.html', {
        'form': form,
        'profile': profile,
        'gender_choices': Profile.GENDER_CHOICES,
        'goal_choices': Profile.GOAL_CHOICES,
        'goal_prices': Profile.GOAL_PRICES,
    })


# -----------------------------------------------------------------------------
# MATCHING & FEED VIEWS
# -----------------------------------------------------------------------------
@login_required
def matches_view(request):
    """Recommends compatible profiles and filters based on user criteria and goals."""
    user_profile = getattr(request.user, 'profile', None)

    if not user_profile or not user_profile.age:
        messages.warning(request, "Please complete your profile details first.")
        return redirect('edit_profile')

    target_profiles = Profile.objects.exclude(user=request.user).select_related('user')

    gender_filter = request.GET.get('gender')
    looking_for_filter = request.GET.get('looking_for') or request.GET.get('goal')
    min_age = request.GET.get('min_age')
    max_age = request.GET.get('max_age')
    search_query = request.GET.get('q') or request.GET.get('location')

    if gender_filter:
        target_profiles = target_profiles.filter(gender=gender_filter)
    else:
        if user_profile.gender == 'M':
            target_profiles = target_profiles.filter(gender='F')
        elif user_profile.gender == 'F':
            target_profiles = target_profiles.filter(gender='M')

    if looking_for_filter:
        target_profiles = target_profiles.filter(looking_for=looking_for_filter)

    if min_age:
        target_profiles = target_profiles.filter(age__gte=min_age)

    if max_age:
        target_profiles = target_profiles.filter(age__lte=max_age)

    if search_query:
        target_profiles = target_profiles.filter(
            Q(location__icontains=search_query) |
            Q(bio__icontains=search_query) |
            Q(interests__icontains=search_query)
        )

    unlocked_match_ids = set(
        MatchUnlock.objects.filter(
            buyer=request.user, 
            is_successful=True
        ).values_list('target_user_id', flat=True)
    )
    unlocked_history_ids = set(
        UnlockHistory.objects.filter(
            user=request.user
        ).values_list('unlocked_user_id', flat=True)
    )
    unlocked_user_ids = unlocked_match_ids.union(unlocked_history_ids)

    matches_list = []
    for profile in target_profiles:
        profile.unlocked_by_user = profile.user.id in unlocked_user_ids
        profile.match_percentage = user_profile.calculate_match_percentage(profile)
        profile.dynamic_unlock_fee = profile.get_unlock_fee()
        matches_list.append(profile)

    return render(request, 'core/matches.html', {
        'matches': matches_list,
        'unlock_fee': user_profile.get_unlock_fee(),
        'gender_choices': Profile.GENDER_CHOICES,
        'goal_choices': Profile.GOAL_CHOICES,
        'selected_goal': looking_for_filter,
        'bank_name': getattr(settings, 'BANK_NAME', 'OPAY'),
        'account_number': getattr(settings, 'ACCOUNT_NUMBER', '8080491341'),
        'account_name': getattr(settings, 'ACCOUNT_NAME', 'UMOKE DAVID FAVOR'),
        'whatsapp_number': getattr(settings, 'WHATSAPP_NUMBER', '2347045248818'),
        'whatsapp_link': getattr(settings, 'WHATSAPP_LINK', 'https://wa.me/2347045248818'),
    })


# -----------------------------------------------------------------------------
# PAYMENTS (PAYSTACK HOSTED CHECKOUT & MANUAL TRANSFERS)
# -----------------------------------------------------------------------------
@login_required
def initialize_payment(request, target_user_id):
    """Initializes Paystack hosted checkout page to unlock profile contacts with goal-specific price."""
    target_user = get_object_or_404(User, id=target_user_id)
    target_profile = getattr(target_user, 'profile', None)

    # Determine dynamic fee based on target user's preference
    unlock_fee = target_profile.get_unlock_fee() if target_profile else Decimal('7000.00')

    # Check if target profile is already unlocked
    existing = MatchUnlock.objects.filter(
        buyer=request.user, 
        target_user=target_user, 
        is_successful=True
    ).first()
    
    if existing:
        messages.info(request, "You have already unlocked this user's contact.")
        return redirect('matches')

    # Generate reference key
    reference = f"MATCHORA_{request.user.id}_{target_user.id}_{int(request.user.id + target_user.id)}"

    # Record or update local payment history tracking
    unlock_record, created = MatchUnlock.objects.get_or_create(
        buyer=request.user,
        target_user=target_user,
        defaults={'amount_paid': unlock_fee, 'reference': reference}
    )

    if not created and not unlock_record.is_successful:
        unlock_record.reference = reference
        unlock_record.amount_paid = unlock_fee
        unlock_record.save()

    secret_key = getattr(settings, 'PAYSTACK_SECRET_KEY', None)
    if not secret_key or secret_key.startswith('sk_test_dummy'):
        messages.error(request, "Paystack API key missing or unconfigured in settings.py.")
        return redirect('matches')

    paystack_url = "https://api.paystack.co/transaction/initialize"
    headers = {
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/json",
    }
    
    # Send transaction payload to Paystack API
    payload = {
        "email": request.user.email or f"user_{request.user.id}@matchora.com",
        "amount": int(unlock_fee * 100),  # Convert to Kobo
        "reference": reference,
        "callback_url": request.build_absolute_uri('/payment/callback/'),
        "metadata": {
            "buyer_id": request.user.id,
            "target_user_id": target_user.id,
            "full_name": request.user.get_full_name() or request.user.username,
            "looking_for": target_profile.looking_for if target_profile else "default"
        }
    }

    try:
        response = requests.post(paystack_url, headers=headers, json=payload, timeout=10)
        res_data = response.json()

        if res_data.get('status'):
            # Redirect user to Paystack's official hosted checkout page
            return redirect(res_data['data']['authorization_url'])
        else:
            messages.error(request, f"Paystack error: {res_data.get('message', 'Unable to initiate gateway.')}")
    except Exception as e:
        messages.error(request, f"Gateway connection error: {str(e)}")

    return redirect('matches')


@login_required
def payment_callback(request):
    """Callback target verifying Paystack transaction status."""
    reference = request.GET.get('reference')
    if not reference:
        return HttpResponseBadRequest("No reference parameter supplied.")

    unlock_record = get_object_or_404(MatchUnlock, reference=reference)

    secret_key = getattr(settings, 'PAYSTACK_SECRET_KEY', '')
    paystack_url = f"https://api.paystack.co/transaction/verify/{reference}"
    headers = {
        "Authorization": f"Bearer {secret_key}",
    }

    try:
        response = requests.get(paystack_url, headers=headers, timeout=10)
        res_data = response.json()

        if res_data.get('status') and res_data['data']['status'] == 'success':
            # Mark MatchUnlock record as successful
            unlock_record.is_successful = True
            unlock_record.save()

            # Record in UnlockHistory model if present
            UnlockHistory.objects.get_or_create(
                user=request.user,
                unlocked_user=unlock_record.target_user,
                defaults={'amount': unlock_record.amount_paid}
            )

            messages.success(request, f"Successfully unlocked {unlock_record.target_user.username}'s contact information!")
        else:
            messages.error(request, "Payment verification was unsuccessful or cancelled.")
    except Exception as e:
        messages.error(request, f"Verification failed: {str(e)}")

    return redirect('matches')


# -----------------------------------------------------------------------------
# REPORTING
# -----------------------------------------------------------------------------
@login_required
def report_user_view(request, target_user_id):
    """Allows users to report scams or fake profiles using ReportForm."""
    target_user = get_object_or_404(User, id=target_user_id)

    if request.method == 'POST':
        form = ReportForm(request.POST)
        if form.is_valid():
            report = form.save(commit=False)
            report.reporter = request.user
            report.reported_user = target_user
            report.save()
            messages.success(request, "Thank you. Your report has been submitted for admin review.")
            return redirect('matches')
    else:
        form = ReportForm()

    return render(request, 'core/report.html', {
        'form': form,
        'target_user': target_user,
        'reasons': Report.REPORT_REASONS
    })


# -----------------------------------------------------------------------------
# ADMIN DASHBOARD
# -----------------------------------------------------------------------------
@user_passes_test(is_admin)
def custom_admin_dashboard(request):
    """Private dashboard for business management, verification, reports, and prices."""
    profiles = Profile.objects.select_related('user').all().order_by('-created_at')
    payments = MatchUnlock.objects.filter(is_successful=True).order_by('-created_at')
    reports = Report.objects.filter(is_resolved=False).order_by('-created_at')
    setting, _ = PlatformSetting.objects.get_or_create(id=1)

    total_earnings = payments.aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0.00

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'update_fee':
            setting_form = PlatformSettingForm(request.POST, instance=setting)
            if setting_form.is_valid():
                setting_form.save()
                messages.success(request, "Unlock fee updated successfully.")
            else:
                messages.error(request, "Invalid fee value submitted.")

        elif action == 'verify_user':
            profile_id = request.POST.get('profile_id')
            profile = get_object_or_404(Profile, id=profile_id)
            profile.is_verified = True
            profile.save()
            messages.success(request, f"Profile verified for {profile.user.username}.")

        elif action == 'delete_user':
            user_id = request.POST.get('user_id')
            user_to_delete = get_object_or_404(User, id=user_id)
            username = user_to_delete.username
            user_to_delete.delete()
            messages.success(request, f"User {username} removed completely.")

        elif action == 'resolve_report':
            report_id = request.POST.get('report_id')
            report = get_object_or_404(Report, id=report_id)
            report.is_resolved = True
            report.save()
            messages.success(request, "Report marked as resolved.")

        return redirect('custom_admin')

    setting_form = PlatformSettingForm(instance=setting)

    return render(request, 'core/admin_dashboard.html', {
        'profiles': profiles,
        'payments': payments,
        'reports': reports,
        'setting': setting,
        'setting_form': setting_form,
        'total_earnings': total_earnings,
        'goal_prices': Profile.GOAL_PRICES,
    })


# -----------------------------------------------------------------------------
# STATIC & INFORMATIONAL VIEWS
# -----------------------------------------------------------------------------
def how_it_works_view(request):
    """How It Works informational page."""
    return render(request, 'core/how_it_works.html', {
        'goal_prices': Profile.GOAL_PRICES
    })


def terms_view(request):
    """Terms and Conditions page view."""
    return render(request, 'core/terms.html')


def privacy_view(request):
    """Privacy Policy page view."""
    return render(request, 'core/privacy.html')


@login_required
def product_view(request):
    """
    Dedicated view for the PRODUCT tab showing categories/products 
    grouped by relationship goals with explicit per-category pricing.
    """
    user_profile = getattr(request.user, 'profile', None)

    # Define relationship goal categories along with their respective fees in NGN
    PRODUCT_CATEGORIES = [
        ('serious_relationship', 'SERIOUS RELATIONSHIP', 'fa-heart', 'Find committed long-term partners for life and marriage.', Profile.GOAL_PRICES.get('serious_relationship', 7000)),
        ('hookup', 'HOOKUP', 'fa-fire', 'Casual, fast-paced adult encounters.', Profile.GOAL_PRICES.get('hookup', 5000)),
        ('fwb', 'FWB (Friends with Benefits)', 'fa-handshake', 'Casual companionship without the commitment.', Profile.GOAL_PRICES.get('fwb', 7000)),
        ('friends', 'FRIENDS', 'fa-users', 'Expand your social circle and make new friends.', Profile.GOAL_PRICES.get('friends', 5000)),
        ('bestie', 'BESTIE', 'fa-face-smile-beam', 'Find a close confidant and best friend.', Profile.GOAL_PRICES.get('bestie', 7000)),
        ('meet_and_have_fun', 'MEET AND HAVE FUN', 'fa-martini-glass-citrus', 'Hang out, party, and go on fun dates.', Profile.GOAL_PRICES.get('meet_and_have_fun', 8000)),
        ('sugar_mummy_daddy', 'SUGAR MUMMY/DADDY', 'fa-gem', 'Mutually beneficial relationships and mentorship.', Profile.GOAL_PRICES.get('sugar_mummy_daddy', 27000)),
    ]

    selected_category = request.GET.get('category')
    gender_filter = request.GET.get('gender')
    location_filter = request.GET.get('q')

    # Base queryset excluding logged-in user
    base_qs = Profile.objects.exclude(user=request.user)

    if gender_filter:
        base_qs = base_qs.filter(gender=gender_filter)
    if location_filter:
        base_qs = base_qs.filter(
            Q(location__icontains=location_filter) |
            Q(bio__icontains=location_filter)
        )

    # Calculate count of available profiles per relationship type
    category_counts = {}
    for key, label, icon, desc, price in PRODUCT_CATEGORIES:
        category_counts[key] = base_qs.filter(looking_for=key).count()

    # Get profiles for active category or default to first category
    active_category = selected_category if selected_category else PRODUCT_CATEGORIES[0][0]
    category_profiles = base_qs.filter(looking_for=active_category)

    # Fetch IDs unlocked by current user
    unlocked_match_ids = set(
        MatchUnlock.objects.filter(buyer=request.user, is_successful=True).values_list('target_user_id', flat=True)
    )
    unlocked_history_ids = set(
        UnlockHistory.objects.filter(user=request.user).values_list('unlocked_user_id', flat=True)
    )
    unlocked_user_ids = unlocked_match_ids.union(unlocked_history_ids)

    # Process match percentages and unlock statuses
    matches = []
    for profile in category_profiles:
        profile.unlocked_by_user = profile.user.id in unlocked_user_ids
        profile.dynamic_unlock_fee = profile.get_unlock_fee()
        
        # Calculate dynamic match score
        score = 75
        if user_profile and profile.location and user_profile.location and profile.location.lower() == user_profile.location.lower():
            score += 15
        if user_profile and profile.gender != user_profile.gender:
            score += 10
        profile.match_percentage = min(score, 99)
        
        matches.append(profile)

    context = {
        'product_categories': [
            {
                'key': key,
                'label': label,
                'icon': icon,
                'description': desc,
                'price': price,
                'count': category_counts.get(key, 0)
            }
            for key, label, icon, desc, price in PRODUCT_CATEGORIES
        ],
        'active_category': active_category,
        'matches': matches,
        'gender_choices': getattr(Profile, 'GENDER_CHOICES', []),
        'bank_name': getattr(settings, 'BANK_NAME', 'MONIEPOINT'),
        'account_number': getattr(settings, 'ACCOUNT_NUMBER', '5655221537'),
        'account_name': getattr(settings, 'ACCOUNT_NAME', 'UMOKE DAVID FAVOR'),
        'whatsapp_number': getattr(settings, 'WHATSAPP_NUMBER', '2347045248818'),
        'whatsapp_link': getattr(settings, 'WHATSAPP_LINK', 'https://wa.me/2347045248818'),
    }

    return render(request, 'product.html', context)

def coming_soon_view(request):
    """View to display the Coming Soon landing page."""
    return render(request, 'core/coming_soon.html')