from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Avg, Sum, Q, F, Max, Min
from django.db.models.functions import TruncDate, TruncMonth
from django.http import HttpResponse, FileResponse, JsonResponse
from django.utils import timezone
from django.core.mail import send_mail, EmailMessage
from django.template.loader import render_to_string
from django.conf import settings
from apps.applications.models import Application, Speciality, News, FAQ, Document
from apps.accounts.models import User, UserProfile
from apps.applications.utils import generate_enrollment_order
from apps.applications.utils import generate_enrollment_order, generate_excel_report
import csv
import json
from datetime import datetime, timedelta
import os



def index(request):
    """Главная страница для всех пользователей"""
    specialities = Speciality.objects.filter(is_active=True)[:6]
    news_list = News.objects.all()[:5]
    faq_list = FAQ.objects.all()[:6]
    
    total_budget_places = Speciality.objects.aggregate(total=Sum('budget_places'))['total'] or 0
    
    stats = {
        'total_students': User.objects.filter(role='applicant').count(),
        'total_specialities': Speciality.objects.filter(is_active=True).count(),
        'budget_places': total_budget_places,
        'graduates_employed': 92,
    }
    
    context = {
        'specialities': specialities,
        'news_list': news_list,
        'faq_list': faq_list,
        'stats': stats,
    }
    return render(request, 'dashboard/index.html', context)

@login_required
def dashboard_home(request):
    """Личная панель управления в зависимости от роли"""
    user_role = request.user.role
    
    if user_role == 'applicant':
        return redirect('applications:my_applications')
    elif user_role == 'operator':
        return redirect('dashboard:operator_panel')
    elif user_role == 'curator':
        return redirect('dashboard:curator_panel')
    elif user_role == 'admin':
        return redirect('dashboard:admin_panel')
    else:
        return redirect('dashboard:index')
    
# ==================== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ====================

def calculate_avg_processing_time():
    """Расчет среднего времени обработки заявки (от подачи до решения)"""
    reviewed_apps = Application.objects.filter(
        status__in=['reviewed', 'approved', 'enrolled', 'rejected'],
        created_at__isnull=False,
        updated_at__isnull=False
    )
    total_seconds = 0
    count = 0
    for app in reviewed_apps:
        delta = app.updated_at - app.created_at
        total_seconds += delta.total_seconds()
        count += 1
    if count > 0:
        avg_hours = total_seconds / count / 3600
        return round(avg_hours, 1)
    return 0

def calculate_completion_rate():
    """Расчет процента заполненных профилей абитуриентов"""
    total_users = User.objects.filter(role='applicant').count()
    if total_users == 0:
        return 0
    completed_profiles = UserProfile.objects.filter(
        passport_series__isnull=False,
        passport_series__gt=''
    ).count()
    return round(completed_profiles / total_users * 100, 1)

def get_notifications(request):
    """API для получения уведомлений"""
    notifications = []
    
    # Просроченные заявки (более 7 дней в статусе submitted)
    old_applications = Application.objects.filter(
        status='submitted',
        created_at__lte=timezone.now() - timedelta(days=7)
    )
    for app in old_applications:
        notifications.append({
            'type': 'warning',
            'message': f'Заявка {app.application_number} ожидает проверки более 7 дней',
            'url': f'/dashboard/operator/review/{app.id}/'
        })
    
    # Специальности с высоким конкурсом
    for spec in Speciality.objects.annotate(count=Count('applications')):
        if spec.count > spec.budget_places * 2 and spec.budget_places > 0:
            notifications.append({
                'type': 'info',
                'message': f'На специальность "{spec.name}" высокий конкурс {spec.count}:{spec.budget_places}',
                'url': f'/dashboard/specialities/{spec.id}/'
            })
    
    return JsonResponse(notifications, safe=False)

@login_required
def search_applications_api(request):
    """API для поиска заявлений (AJAX)"""
    if request.user.role not in ['operator', 'curator', 'admin']:
        return JsonResponse({'error': 'Access denied'}, status=403)
    
    query = request.GET.get('q', '').strip()
    if len(query) < 2:
        return JsonResponse({'results': []})
    
    try:
        applications = Application.objects.filter(
            Q(application_number__icontains=query) |
            Q(applicant__email__icontains=query) |
            Q(applicant__profile__last_name__icontains=query) |
            Q(applicant__profile__first_name__icontains=query)
        ).select_related('applicant__profile', 'speciality')[:20]
        
        results = []
        for app in applications:
            results.append({
                'id': app.id,
                'number': app.application_number,
                'name': f"{app.applicant.profile.last_name} {app.applicant.profile.first_name}",
                'speciality': app.speciality.name,
                'status': app.get_status_display(),
                'score': app.total_score,
                'url': f'/applications/{app.id}/'
            })
        return JsonResponse({'results': results})
    except Exception as e:
        return JsonResponse({'results': [], 'error': str(e)})

def export_stats_json(request):
    """Экспорт статистики в JSON"""
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Access denied'}, status=403)
    
    data = {
        'total_users': User.objects.count(),
        'total_applications': Application.objects.count(),
        'applications_by_status': list(Application.objects.values('status').annotate(count=Count('id'))),
        'applications_by_speciality': list(Speciality.objects.annotate(
            count=Count('applications')
        ).values('name', 'count')),
    }
    return JsonResponse(data)

# ==================== ПАНЕЛЬ ОПЕРАТОРА ====================
@login_required
def operator_panel(request):
    if request.user.role != 'operator':
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:index')
    
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    
    # Статистика
    stats = {
        'total_applications': Application.objects.count(),
        'pending_review': Application.objects.filter(status='submitted').count(),
        'reviewed_today': Application.objects.filter(
            status='reviewed',
            updated_at__date=today
        ).count(),
        'avg_processing_time': calculate_avg_processing_time(),
    }
    
    # Заявки на проверку
    pending_applications = Application.objects.filter(
        status='submitted'
    ).select_related('applicant', 'applicant__profile', 'speciality').order_by('created_at')
    
    # Последние проверенные
    recent_reviewed = Application.objects.filter(
        status__in=['reviewed', 'rejected', 'approved'],
        updated_at__date__gte=week_ago
    ).select_related('applicant', 'speciality').order_by('-updated_at')[:10]
    
    # Статистика по дням для графика
    daily_data = Application.objects.filter(
        created_at__date__gte=week_ago
    ).annotate(
        date=TruncDate('created_at')
    ).values('date').annotate(
        count=Count('id')
    ).order_by('date')
    
    daily_stats = [{'date': d['date'].strftime('%d.%m'), 'count': d['count']} for d in daily_data]
    
    context = {
        'stats': stats,
        'pending_applications': pending_applications,
        'recent_reviewed': recent_reviewed,
        'daily_stats': daily_stats,
    }
    return render(request, 'dashboard/operator_panel.html', context)

@login_required
def review_application(request, application_id):
    if request.user.role not in ['operator', 'curator', 'admin']:
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:index')
    
    application = get_object_or_404(Application, id=application_id)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        comment = request.POST.get('comment', '')
        
        if action == 'approve':
            # Оператор одобряет - статус становится "На проверке" (reviewed)
            application.status = 'reviewed'
            messages.success(request, f'Заявка {application.application_number} одобрена и отправлена куратору на верификацию')
        elif action == 'reject':
            application.status = 'rejected'
            messages.warning(request, f'Заявка {application.application_number} отклонена')
        elif action == 'request_changes':
            application.status = 'draft'
            messages.info(request, f'Запрошены изменения по заявке {application.application_number}')
        
        if comment:
            application.comments = comment
        
        application.save()
        return redirect('dashboard:operator_panel')
    
    return render(request, 'dashboard/review_application.html', {'application': application})

@login_required
def curator_panel(request):
    if request.user.role != 'curator' and request.user.role != 'admin':
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:index')
    
    today = timezone.now().date()
    
    stats = {
        'pending_verification': Application.objects.filter(status='reviewed').count(),
        'approved_total': Application.objects.filter(status='approved').count(),
        'enrolled_total': Application.objects.filter(status='enrolled').count(),
        'rejected_total': Application.objects.filter(status='rejected').count(),
        'enrolled_this_week': Application.objects.filter(
            status='enrolled',
            updated_at__date__gte=today - timedelta(days=7)
        ).count(),
    }
    
    pending_applications = Application.objects.filter(
        status='reviewed'
    ).select_related('applicant', 'applicant__profile', 'speciality')
    
    specialities = Speciality.objects.annotate(
        total_applications=Count('applications'),
        enrolled_count=Count('applications', filter=Q(applications__status='enrolled')),
        approved_count=Count('applications', filter=Q(applications__status='approved')),
        avg_score=Avg('applications__total_score')
    )
    
    top_applicants = Application.objects.filter(
        status__in=['approved', 'enrolled']
    ).select_related('applicant__profile', 'speciality').order_by('-total_score')[:10]
    
    recent_enrollments = Application.objects.filter(
        status='enrolled'
    ).select_related('applicant__profile', 'speciality').order_by('-updated_at')[:10]
    
    context = {
        'stats': stats,
        'pending_applications': pending_applications,
        'specialities': specialities,
        'top_applicants': top_applicants,
        'recent_enrollments': recent_enrollments,
    }
    return render(request, 'dashboard/curator_panel.html', context)

def send_enrollment_notification(application, pdf_path):
    """Отправка уведомления о зачислении с PDF-приказом"""
    
    # Проверяем, настроен ли email
    if settings.EMAIL_BACKEND == 'django.core.mail.backends.console.EmailBackend':
        print(f"📧 [ТЕСТОВЫЙ РЕЖИМ] Письмо для {application.applicant.email}")
        print(f"   Тема: Приказ о зачислении в Колледж Будущего № {application.application_number}")
        print(f"   PDF: {pdf_path}")
        return
    
    subject = f'Приказ о зачислении в Колледж Будущего № {application.application_number}'
    
    # HTML-письмо
    html_message = render_to_string('emails/enrollment_notification.html', {
        'applicant': application.applicant,
        'application': application,
        'speciality': application.speciality,
    })
    
    # Создаем email
    email = EmailMessage(
        subject=subject,
        body=html_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[application.applicant.email],
    )
    email.content_subtype = 'html'
    
    # Прикрепляем PDF
    pdf_full_path = os.path.join(settings.MEDIA_ROOT, pdf_path)
    if os.path.exists(pdf_full_path):
        email.attach_file(pdf_full_path)
        print(f"✅ PDF прикреплен: {pdf_full_path}")
    
    try:
        email.send()
        print(f"✅ Email отправлен на {application.applicant.email}")
    except Exception as e:
        print(f"❌ Ошибка отправки email: {e}")
        print(f"   Письмо не отправлено, но PDF приказ создан: {pdf_full_path}")

@login_required
def verify_application(request, application_id):
    if request.user.role not in ['curator', 'admin']:
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:index')
    
    application = get_object_or_404(Application, id=application_id)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        comment = request.POST.get('comment', '')
        
        if action == 'enroll':
            # Проверка лимита мест
            enrolled_count = Application.objects.filter(
                speciality=application.speciality,
                status='enrolled'
            ).count()
            
            if enrolled_count < application.speciality.budget_places:
                application.status = 'enrolled'
                application.save()
                
                # Генерируем приказ о зачислении
                try:
                    from apps.applications.utils import generate_enrollment_order
                    pdf_path = generate_enrollment_order(application)
                    application.order_pdf = pdf_path
                    application.save()
                    
                    # Отправляем уведомление абитуриенту
                    send_enrollment_notification(application, pdf_path)
                    
                    messages.success(request, f'✅ Абитуриент ЗАЧИСЛЕН на {application.speciality.name}! Приказ сформирован и отправлен на email.')
                except Exception as e:
                    messages.warning(request, f'Абитуриент зачислен, но ошибка при создании приказа: {e}')
            else:
                application.status = 'approved'
                application.save()
                messages.warning(request, f'⚠️ Бюджетные места закончены! Статус изменен на "Одобрено" (лист ожидания).')
                
        elif action == 'approve':
            application.status = 'approved'
            application.save()
            messages.success(request, 'Заявка одобрена (абитуриент в листе ожидания)')
            
        elif action == 'reject':
            application.status = 'rejected'
            application.save()
            messages.warning(request, 'Заявка отклонена')
        
        if comment:
            application.comments = comment
            application.save()
        
        return redirect('dashboard:curator_panel')
    
    # Получаем позицию в рейтинге
    position = application.get_position_in_rating()
    
    context = {
        'application': application,
        'position': position,
    }
    return render(request, 'dashboard/verify_application.html', context)

@login_required
def download_order_pdf(request, application_id):
    """Скачивание приказа о зачислении"""
    application = get_object_or_404(Application, id=application_id)
    
    # Проверка прав
    if request.user.role not in ['admin', 'curator'] and application.applicant != request.user:
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:index')
    
    if application.status != 'enrolled' or not application.order_pdf:
        messages.error(request, 'Приказ не найден')
        return redirect('dashboard:index')
    
    pdf_path = os.path.join(settings.MEDIA_ROOT, application.order_pdf)
    if os.path.exists(pdf_path):
        return FileResponse(open(pdf_path, 'rb'), content_type='application/pdf', filename=f'order_{application.application_number}.pdf')
    else:
        messages.error(request, 'Файл приказа не найден')
        return redirect('dashboard:index')
    
@login_required
def download_excel_report(request):
    """Скачивание Excel-отчета со всеми заявлениями"""
    if request.user.role not in ['admin', 'curator', 'operator']:
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:index')
    
    applications = Application.objects.all().select_related('applicant', 'speciality')
    file_path = generate_excel_report(applications)
    
    full_path = os.path.join(settings.MEDIA_ROOT, file_path)
    if os.path.exists(full_path):
        return FileResponse(open(full_path, 'rb'), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', filename='applications_report.xlsx')
    else:
        messages.error(request, 'Ошибка при создании отчета')
        return redirect('dashboard:admin_panel')

@login_required
def enrollment_lists(request):
    if request.user.role not in ['curator', 'admin']:
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:index')
    
    speciality_id = request.GET.get('speciality_id')
    if speciality_id:
        speciality = get_object_or_404(Speciality, id=speciality_id)
        applications = Application.objects.filter(
            speciality=speciality,
            status__in=['approved', 'enrolled']
        ).order_by('-total_score')
        
        # Добавляем позиции
        for idx, app in enumerate(applications, 1):
            app.rank = idx
    else:
        speciality = None
        applications = []
    
    specialities = Speciality.objects.all()
    
    context = {
        'specialities': specialities,
        'current_speciality': speciality,
        'applications': applications,
    }
    return render(request, 'dashboard/enrollment_lists.html', context)

# ==================== ПАНЕЛЬ АДМИНИСТРАТОРА ====================
@login_required
def admin_panel(request):
    if request.user.role != 'admin':
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:index')
    
    today = timezone.now().date()
    
    stats = {
        'total_users': User.objects.count(),
        'total_applicants': User.objects.filter(role='applicant').count(),
        'total_operators': User.objects.filter(role='operator').count(),
        'total_curators': User.objects.filter(role='curator').count(),
        'total_applications': Application.objects.count(),
        'total_documents': Document.objects.count(),
        'applications_today': Application.objects.filter(created_at__date=today).count(),
        'applications_this_week': Application.objects.filter(
            created_at__date__gte=today - timedelta(days=7)
        ).count(),
    }
    
    status_stats = Application.objects.values('status').annotate(count=Count('id'))
    
    speciality_stats = Speciality.objects.annotate(
        applications_count=Count('applications'),
        enrolled_count=Count('applications', filter=Q(applications__status='enrolled')),
        avg_score=Avg('applications__total_score')
    )
    
    recent_applications = Application.objects.select_related(
        'applicant', 'applicant__profile', 'speciality'
    ).order_by('-created_at')[:10]
    
    top_applicants = Application.objects.select_related(
        'applicant__profile', 'speciality'
    ).order_by('-total_score')[:5]
    
    daily_data = Application.objects.filter(
        created_at__date__gte=today - timedelta(days=30)
    ).annotate(
        date=TruncDate('created_at')
    ).values('date').annotate(
        count=Count('id')
    ).order_by('date')
    
    daily_stats = [{'date': d['date'].strftime('%d.%m'), 'count': d['count']} for d in daily_data]
    
    context = {
        'stats': stats,
        'status_stats': status_stats,
        'speciality_stats': speciality_stats,
        'recent_applications': recent_applications,
        'top_applicants': top_applicants,
        'daily_stats': daily_stats,
    }
    return render(request, 'dashboard/admin_panel.html', context)

@login_required
def manage_users(request):
    if request.user.role != 'admin':
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:index')
    
    users = User.objects.all().select_related('profile')
    
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        action = request.POST.get('action')
        user_obj = get_object_or_404(User, id=user_id)
        
        if action == 'change_role':
            new_role = request.POST.get('role')
            user_obj.role = new_role
            user_obj.save()
            messages.success(request, f'Роль пользователя {user_obj.email} изменена на {user_obj.get_role_display()}')
        elif action == 'delete':
            user_obj.delete()
            messages.success(request, f'Пользователь {user_obj.email} удален')
        
        return redirect('dashboard:manage_users')
    
    context = {'users': users}
    return render(request, 'dashboard/manage_users.html', context)

@login_required
def manage_specialities(request):
    if request.user.role != 'admin':
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:index')
    
    specialities = Speciality.objects.all()
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'create':
            Speciality.objects.create(
                code=request.POST.get('code'),
                name=request.POST.get('name'),
                budget_places=int(request.POST.get('budget_places', 0)),
                paid_places=int(request.POST.get('paid_places', 0)),
                tuition_fee=float(request.POST.get('tuition_fee', 0)),
                duration=int(request.POST.get('duration', 4)),
                description=request.POST.get('description', '')
            )
            messages.success(request, 'Специальность создана')
        elif action == 'edit':
            speciality = get_object_or_404(Speciality, id=request.POST.get('speciality_id'))
            speciality.code = request.POST.get('code')
            speciality.name = request.POST.get('name')
            speciality.budget_places = int(request.POST.get('budget_places', 0))
            speciality.paid_places = int(request.POST.get('paid_places', 0))
            speciality.tuition_fee = float(request.POST.get('tuition_fee', 0))
            speciality.duration = int(request.POST.get('duration', 4))
            speciality.description = request.POST.get('description', '')
            speciality.save()
            messages.success(request, 'Специальность обновлена')
        elif action == 'delete':
            speciality = get_object_or_404(Speciality, id=request.POST.get('speciality_id'))
            speciality.delete()
            messages.success(request, 'Специальность удалена')
        
        return redirect('dashboard:manage_specialities')
    
    context = {'specialities': specialities}
    return render(request, 'dashboard/manage_specialities.html', context)

@login_required
def system_stats(request):
    if request.user.role != 'admin':
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:index')
    
    from django.db.models import Min, Max
    
    # Подробная статистика
    stats = {
        'total_users': User.objects.count(),
        'users_by_role': User.objects.values('role').annotate(count=Count('id')),
        'total_applications': Application.objects.count(),
        'applications_by_status': Application.objects.values('status').annotate(count=Count('id')),
        'applications_by_speciality': Application.objects.values(
            'speciality__name', 
            'speciality__code'
        ).annotate(
            count=Count('id'),
            avg_score=Avg('total_score'),
            min_score=Min('total_score'),
            max_score=Max('total_score')
        ),
        'total_documents': 0,  # TODO: подсчитать документы
    }
    
    # Подсчет документов
    from apps.applications.models import Document
    stats['total_documents'] = Document.objects.count()
    
    # Расчет процента зачисления
    total_enrolled = Application.objects.filter(status='enrolled').count()
    total_apps = stats['total_applications']
    stats['enrollment_rate'] = round((total_enrolled / total_apps * 100) if total_apps > 0 else 0, 1)
    
    return render(request, 'dashboard/system_stats.html', {'stats': stats})
# Остальные функции (speciality_list, speciality_detail, about, contacts и т.д.)
def speciality_list(request):
    specialities = Speciality.objects.filter(is_active=True)
    
    degree = request.GET.get('degree')
    study_form = request.GET.get('study_form')
    
    if degree:
        specialities = specialities.filter(degree=degree)
    if study_form:
        specialities = specialities.filter(study_form=study_form)
    
    context = {
        'specialities': specialities,
        'current_degree': degree,
        'current_form': study_form,
    }
    return render(request, 'dashboard/specialities.html', context)

def speciality_detail(request, speciality_id):
    speciality = get_object_or_404(Speciality, id=speciality_id, is_active=True)
    
    applications = Application.objects.filter(
        speciality=speciality,
        status__in=['submitted', 'reviewed', 'approved', 'enrolled']
    ).order_by('-total_score')[:10]
    
    context = {
        'speciality': speciality,
        'applications': applications,
    }
    return render(request, 'dashboard/speciality_detail.html', context)

def about(request):
    return render(request, 'dashboard/about.html')

def contacts(request):
    return render(request, 'dashboard/contacts.html')