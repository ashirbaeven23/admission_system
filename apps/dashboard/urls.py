from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    # Главные страницы
    path('', views.index, name='index'),
    path('dashboard/', views.dashboard_home, name='dashboard_home'),
    path('home/', views.index, name='home'),
    # Панель оператора
    path('operator/', views.operator_panel, name='operator_panel'),
    path('operator/review/<int:application_id>/', views.review_application, name='review_application'),
    
    # Панель куратора
    path('curator/', views.curator_panel, name='curator_panel'),
    path('curator/verify/<int:application_id>/', views.verify_application, name='verify_application'),
    path('curator/enrollment-lists/', views.enrollment_lists, name='enrollment_lists'),
    
    # Панель администратора
    path('admin-panel/', views.admin_panel, name='admin_panel'),
    path('admin/users/', views.manage_users, name='manage_users'),
    path('admin/specialities/', views.manage_specialities, name='manage_specialities'),
    path('admin/stats/', views.system_stats, name='system_stats'),
    
    # Скачивание отчетов
    path('download/order/<int:application_id>/', views.download_order_pdf, name='download_order_pdf'),
    path('download/excel/', views.download_excel_report, name='download_excel_report'),
    
    # Общие страницы
    path('specialities/', views.speciality_list, name='specialities'),
    path('specialities/<int:speciality_id>/', views.speciality_detail, name='speciality_detail'),
    path('about/', views.about, name='about'),
    path('contacts/', views.contacts, name='contacts'),
    path('api/search/', views.search_applications_api, name='api_search'),
]