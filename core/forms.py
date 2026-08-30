from django import forms
from django.contrib.auth.models import User
from .models import Profile, Report, PlatformSetting


class ProfileForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=50,
        required=True,
        widget=forms.TextInput(attrs={
            'placeholder': 'Your first name',
            'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red'
        })
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'placeholder': 'name@example.com',
            'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red'
        })
    )

    class Meta:
        model = Profile
        fields = [
            'photo',
            'age',
            'gender',
            'location',
            'looking_for',
            'bio',
            'interests',
            'whatsapp_number',
            'allow_contact_sharing'
        ]
        widgets = {
            'age': forms.NumberInput(attrs={
                'min': '18',
                'max': '120',
                'placeholder': 'Age (18+)',
                'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red'
            }),
            'gender': forms.Select(attrs={
                'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red'
            }),
            'location': forms.TextInput(attrs={
                'placeholder': 'City, Country (e.g. Lagos, Nigeria)',
                'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red'
            }),
            'looking_for': forms.Select(attrs={
                'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red'
            }),
            'bio': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'Tell others what you are about...',
                'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red resize-none'
            }),
            'interests': forms.TextInput(attrs={
                'placeholder': 'Music, Tech, Travel, Fitness',
                'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red'
            }),
            'whatsapp_number': forms.TextInput(attrs={
                'placeholder': '+234 800 000 0000',
                'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red'
            }),
            'photo': forms.FileInput(attrs={
                'class': 'w-full text-xs font-bold text-black file:mr-4 file:py-2.5 file:px-4 file:rounded-xl file:border-2 file:border-black file:text-xs file:font-black file:uppercase file:bg-brand-gray/30 hover:file:bg-brand-gray/60 file:cursor-pointer'
            }),
            'allow_contact_sharing': forms.CheckboxInput(attrs={
                'class': 'w-5 h-5 rounded border-2 border-black text-brand-red focus:ring-brand-red'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['email'].initial = self.instance.user.email

    def clean_age(self):
        age = self.cleaned_data.get('age')
        if age is not None and age < 18:
            raise forms.ValidationError("You must be at least 18 years old to use MATCHORA.")
        return age

    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.first_name = self.cleaned_data['first_name']
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            profile.save()
        return profile


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ['reason', 'details']
        widgets = {
            'reason': forms.Select(attrs={
                'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red'
            }),
            'details': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Provide specific details regarding this incident...',
                'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red resize-none'
            }),
        }


class PlatformSettingForm(forms.ModelForm):
    class Meta:
        model = PlatformSetting
        fields = ['unlock_fee']
        widgets = {
            'unlock_fee': forms.NumberInput(attrs={
                'step': '100.00',
                'class': 'w-full bg-white border-2 border-black rounded-2xl px-4 py-3 font-bold text-sm focus:outline-none focus:ring-2 focus:ring-brand-red'
            })
        }