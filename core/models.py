from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User

class Profile(models.Model):
    GENDER_CHOICES = (
        ('M', 'Male'),
        ('F', 'Female'),
    )
    
    GOAL_CHOICES = (
        ('serious_relationship', 'SERIOUS RELATIONSHIP'),
        ('hookup', 'HOOKUP'),
        ('fwb', 'FWB (friends with benefits)'),
        ('friends', 'FRIENDS'),
        ('bestie', 'BESTIE'),
        ('meet_and_have_fun', 'MEET AND HAVE FUN'),
        ('sugar_mummy_daddy', 'SUGAR MUMMY/DADDY'),
    )

    # Dynamic pricing mapping in Naira (NGN) based on relationship goal
    GOAL_PRICES = {
        'serious_relationship': Decimal('7000.00'),
        'hookup': Decimal('5000.00'),
        'fwb': Decimal('7000.00'),
        'friends': Decimal('5000.00'),
        'bestie': Decimal('7000.00'),
        'meet_and_have_fun': Decimal('8000.00'),
        'sugar_mummy_daddy': Decimal('27000.00'),
    }

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    age = models.PositiveIntegerField(null=True, blank=True)
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES)
    location = models.CharField(max_length=100, blank=True, null=True)
    photo = models.ImageField(upload_to='profiles/', default='profiles/default.png', blank=True)
    looking_for = models.CharField(max_length=30, choices=GOAL_CHOICES, default='serious_relationship')
    bio = models.TextField(max_length=300, blank=True, null=True)
    interests = models.CharField(
        max_length=255, 
        blank=True, 
        null=True, 
        help_text="Comma-separated interests (e.g. Music, Travel, Tech)"
    )
    whatsapp_number = models.CharField(max_length=20, blank=True, null=True)
    allow_contact_sharing = models.BooleanField(default=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} ({self.location or 'No Location'})"

    def get_unlock_fee(self):
        """Returns the unlock fee in Naira based on the profile's relationship preference."""
        return self.GOAL_PRICES.get(self.looking_for, Decimal('7000.00'))

    def calculate_match_percentage(self, target_profile):
        """Calculates match score based on shared interests and goals."""
        score = 50  # Base compatibility score
        if self.looking_for == target_profile.looking_for:
            score += 25

        if self.interests and target_profile.interests:
            my_interests = set([i.strip().lower() for i in self.interests.split(',') if i.strip()])
            target_interests = set([i.strip().lower() for i in target_profile.interests.split(',') if i.strip()])
            shared = my_interests.intersection(target_interests)

            if shared:
                score += min(len(shared) * 10, 25)

        return min(score, 99)


class MatchUnlock(models.Model):
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='purchased_contacts')
    target_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='unlocked_by')
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=7000.00)
    is_successful = models.BooleanField(default=False)
    reference = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('buyer', 'target_user')

    def __str__(self):
        return f"{self.buyer.username} -> {self.target_user.username} (Unlocked: {self.is_successful})"


class Report(models.Model):
    REPORT_REASONS = (
        ('fake', 'Fake Profile / Scam'),
        ('harassment', 'Harassment or Inappropriate behavior'),
        ('impersonation', 'Impersonating someone else'),
        ('other', 'Other'),
    )

    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name='filed_reports')
    reported_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reports_against')
    reason = models.CharField(max_length=20, choices=REPORT_REASONS)
    details = models.TextField(blank=True, null=True)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Report against {self.reported_user.username} by {self.reporter.username}"


class PlatformSetting(models.Model):
    """Allows admin to dynamically set a global fallback unlock fee."""
    unlock_fee = models.DecimalField(max_digits=10, decimal_places=2, default=7000.00, help_text="Global fallback fee in NGN to unlock contacts")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Default Fallback Fee: ₦{self.unlock_fee}"


class UnlockHistory(models.Model):
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name='unlock_history'
    )
    unlocked_user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name='unlocked_by_history'
    )
    amount = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=7000.00
    )
    unlocked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Unlock History"
        verbose_name_plural = "Unlock Histories"
        unique_together = ('user', 'unlocked_user')
        ordering = ['-unlocked_at']

    def __str__(self):
        return f"{self.user.username} unlocked {self.unlocked_user.username}"