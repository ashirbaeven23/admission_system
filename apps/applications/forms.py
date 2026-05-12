from django import forms
from .models import Application, Document

class ApplicationForm(forms.ModelForm):
    # Личные данные
    last_name = forms.CharField(max_length=100, label='Фамилия', widget=forms.TextInput(attrs={'class': 'form-control'}))
    first_name = forms.CharField(max_length=100, label='Имя', widget=forms.TextInput(attrs={'class': 'form-control'}))
    patronymic = forms.CharField(max_length=100, required=False, label='Отчество', widget=forms.TextInput(attrs={'class': 'form-control'}))
    
    # Паспортные данные
    passport_series = forms.CharField(max_length=4, label='Серия паспорта', widget=forms.TextInput(attrs={'class': 'form-control'}))
    passport_number = forms.CharField(max_length=6, label='Номер паспорта', widget=forms.TextInput(attrs={'class': 'form-control'}))
    passport_issued_by = forms.CharField(max_length=200, label='Кем выдан', widget=forms.TextInput(attrs={'class': 'form-control'}))
    passport_issued_date = forms.DateField(label='Дата выдачи', widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}))
    snils = forms.CharField(max_length=14, required=False, label='СНИЛС', widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '123-456-789 01'}))
    birth_date = forms.DateField(label='Дата рождения', widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}))
    birth_place = forms.CharField(max_length=200, label='Место рождения', widget=forms.TextInput(attrs={'class': 'form-control'}))
    address = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}), label='Адрес проживания')
    
    class Meta:
        model = Application
        fields = ['speciality', 'math_score', 'russian_score', 'profile_score', 'individual_achievements']
        widgets = {
            'speciality': forms.Select(attrs={'class': 'form-select'}),
            'math_score': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 100}),
            'russian_score': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 100}),
            'profile_score': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 100}),
            'individual_achievements': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 10}),
        }
    
    def clean(self):
        cleaned_data = super().clean()
        speciality = cleaned_data.get('speciality')
        if speciality and self.instance and Application.objects.filter(
            applicant=self.instance.applicant if self.instance.pk else None,
            speciality=speciality,
            status__in=['submitted', 'reviewed', 'approved', 'enrolled']
        ).exists():
            raise forms.ValidationError("Вы уже подали заявление на эту специальность")
        return cleaned_data

class DocumentForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['document_type', 'file']
        widgets = {
            'document_type': forms.Select(attrs={'class': 'form-select'}),
            'file': forms.FileInput(attrs={'class': 'form-control'}),
        }