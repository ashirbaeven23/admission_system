from django.contrib import admin
from .models import Speciality, Application, Document, News, FAQ

@admin.register(Speciality)
class SpecialityAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'degree', 'budget_places', 'tuition_fee', 'is_active')
    list_filter = ('degree', 'study_form', 'is_active')
    search_fields = ('code', 'name')
    fieldsets = (
        ('Основная информация', {
            'fields': ('code', 'name', 'degree', 'study_form', 'duration', 'is_active', 'sort_order')
        }),
        ('Приемная кампания', {
            'fields': ('budget_places', 'paid_places', 'tuition_fee', 'passing_score_2024', 'passing_score_2025')
        }),
        ('Описание', {
            'fields': ('description', 'curriculum', 'career_opportunities')
        }),
    )

@admin.register(News)
class NewsAdmin(admin.ModelAdmin):
    list_display = ('title', 'is_important', 'created_at')
    list_filter = ('is_important',)
    search_fields = ('title',)

@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ('question', 'sort_order')
    search_fields = ('question',)

@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ('application_number', 'applicant', 'speciality', 'total_score', 'status')
    list_filter = ('status', 'speciality')
    search_fields = ('application_number', 'applicant__email')

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('application', 'document_type', 'uploaded_at')