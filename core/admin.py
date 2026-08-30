from django.contrib import admin
from django.utils.html import format_html
from .models import Profile, MatchUnlock, Report, PlatformSetting, UnlockHistory


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = (
        'photo_preview',
        'user', 
        'age', 
        'gender', 
        'location', 
        'looking_for', 
        'calculated_unlock_fee',
        'whatsapp_number', 
        'is_verified', 
        'allow_contact_sharing',
        'created_at'
    )
    list_filter = ('gender', 'looking_for', 'is_verified', 'allow_contact_sharing', 'location')
    search_fields = ('user__username', 'user__email', 'location', 'whatsapp_number', 'bio', 'interests')
    list_editable = ('is_verified', 'allow_contact_sharing')
    readonly_fields = ('created_at', 'photo_preview_large')
    actions = ['approve_verification', 'revoke_verification']

    def calculated_unlock_fee(self, obj):
        return f"₦{obj.get_unlock_fee():,.2f}"
    calculated_unlock_fee.short_description = "Unlock Fee"

    def photo_preview(self, obj):
        if obj.photo and hasattr(obj.photo, 'url'):
            return format_html('<img src="{}" style="width: 35px; height: 35px; border-radius: 50%; object-fit: cover; border: 1px solid #000;" />', obj.photo.url)
        return format_html('<span style="color: #999;">No Photo</span>')
    photo_preview.short_description = "Photo"

    def photo_preview_large(self, obj):
        if obj.photo and hasattr(obj.photo, 'url'):
            return format_html('<img src="{}" style="max-width: 200px; max-height: 200px; border-radius: 10px; border: 2px solid #000;" />', obj.photo.url)
        return "No Photo"
    photo_preview_large.short_description = "Current Photo Preview"

    @admin.action(description="Mark selected profiles as Verified")
    def approve_verification(self, request, queryset):
        updated = queryset.update(is_verified=True)
        self.message_user(request, f"{updated} profiles marked as verified.")

    @admin.action(description="Revoke verification from selected profiles")
    def revoke_verification(self, request, queryset):
        updated = queryset.update(is_verified=False)
        self.message_user(request, f"Verification revoked for {updated} profiles.")


@admin.register(MatchUnlock)
class MatchUnlockAdmin(admin.ModelAdmin):
    list_display = (
        'reference', 
        'buyer', 
        'target_user', 
        'formatted_amount', 
        'is_successful', 
        'created_at'
    )
    list_filter = ('is_successful', 'created_at')
    search_fields = ('reference', 'buyer__username', 'target_user__username')
    readonly_fields = ('reference', 'buyer', 'target_user', 'amount_paid', 'created_at')
    ordering = ('-created_at',)

    def formatted_amount(self, obj):
        return f"₦{obj.amount_paid:,.2f}"
    formatted_amount.short_description = "Amount Paid"


@admin.register(UnlockHistory)
class UnlockHistoryAdmin(admin.ModelAdmin):
    list_display = (
        'user', 
        'unlocked_user', 
        'formatted_amount', 
        'unlocked_at'
    )
    list_filter = ('unlocked_at',)
    search_fields = ('user__username', 'unlocked_user__username')
    readonly_fields = ('user', 'unlocked_user', 'amount', 'unlocked_at')
    ordering = ('-unlocked_at',)

    def formatted_amount(self, obj):
        return f"₦{obj.amount:,.2f}"
    formatted_amount.short_description = "Amount"


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = (
        'reported_user', 
        'reporter', 
        'reason', 
        'is_resolved', 
        'created_at'
    )
    list_filter = ('is_resolved', 'reason', 'created_at')
    search_fields = ('reported_user__username', 'reporter__username', 'details')
    list_editable = ('is_resolved',)
    actions = ['mark_as_resolved']

    @admin.action(description="Mark selected reports as Resolved")
    def mark_as_resolved(self, request, queryset):
        updated = queryset.update(is_resolved=True)
        self.message_user(request, f"{updated} reports marked as resolved.")


@admin.register(PlatformSetting)
class PlatformSettingAdmin(admin.ModelAdmin):
    list_display = ('id', 'formatted_unlock_fee', 'updated_at')
    readonly_fields = ('updated_at',)

    def formatted_unlock_fee(self, obj):
        return f"₦{obj.unlock_fee:,.2f}"
    formatted_unlock_fee.short_description = "Default Fallback Fee"

    def has_add_permission(self, request):
        # Prevent creating multiple setting instances (singleton rule)
        if self.model.objects.exists():
            return False
        return super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        # Prevent deletion of core configuration
        return False