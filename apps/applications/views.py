from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from .models import Application, Document, Speciality
from .forms import ApplicationForm, DocumentForm
from apps.accounts.models import UserProfile


@login_required
def create_application(request):
    if request.user.role != 'applicant':
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:home')

    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = ApplicationForm(request.POST)
        if form.is_valid():
            # 1. Обновляем профиль абитуриента
            profile_fields = [
                'last_name', 'first_name', 'patronymic', 'passport_series',
                'passport_number', 'passport_issued_by', 'passport_issued_date',
                'snils', 'birth_date', 'birth_place', 'address'
            ]
            for field in profile_fields:
                setattr(profile, field, form.cleaned_data.get(field))
            profile.save()

            # 2. Сохраняем заявление в транзакции
            with transaction.atomic():
                application = form.save(commit=False)
                application.applicant = request.user
                application.save()

            messages.success(request, f'Заявление {application.application_number} успешно создано! Загрузите документы.')
            return redirect('applications:upload_documents', application_id=application.id)
    else:
        initial = {
            f: getattr(profile, f) 
            for f in ['last_name', 'first_name', 'patronymic', 'passport_series', 
                      'passport_number', 'passport_issued_by', 'passport_issued_date',
                      'snils', 'birth_date', 'birth_place', 'address'] 
            if getattr(profile, f, None)
        }
        form = ApplicationForm(initial=initial)

    return render(request, 'applications/create.html', {'form': form})


@login_required
def upload_documents(request, application_id):
    application = get_object_or_404(Application, id=application_id, applicant=request.user)
    if application.status != 'draft':
        messages.warning(request, 'Заявление уже отправлено или обрабатывается')
        return redirect('applications:my_applications')

    required_types = {'passport', 'education', 'photo'}
    uploaded_types = set(application.documents.values_list('document_type', flat=True))

    if request.method == 'POST':
        form = DocumentForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.application = application
            doc.save()

            # 🔄 Авто-отправка при наличии всех обязательных документов
            if required_types.issubset(uploaded_types | {doc.document_type}) and application.status == 'draft':
                application.status = 'submitted'
                application.save(update_fields=['status', 'updated_at'])
                messages.success(request, '✅ Все документы загружены. Заявление автоматически отправлено!')
            else:
                messages.success(request, 'Документ загружен')
                
            return redirect('applications:upload_documents', application_id=application.id)
    else:
        form = DocumentForm()

    return render(request, 'applications/upload_documents.html', {
        'application': application,
        'form': form,
        'documents': application.documents.all(),
        'required_types': required_types,
        'uploaded_count': len(uploaded_types & required_types),
    })



@login_required
def my_applications(request):
    applications = Application.objects.filter(applicant=request.user).select_related('speciality').order_by('-created_at')
    return render(request, 'applications/my_applications.html', {'applications': applications})


@login_required
def rating_list(request, speciality_id=None):
    specialities = Speciality.objects.filter(is_active=True)
    
    if not speciality_id:
        speciality_id = request.GET.get('speciality')
        
    current_speciality = None
    applications = []
    
    if speciality_id:
        current_speciality = get_object_or_404(Speciality, id=speciality_id, is_active=True)
        # ✅ Оптимизированный запрос без N+1
        applications = Application.objects.filter(
            speciality=current_speciality,
            status__in=['submitted', 'reviewed', 'approved', 'enrolled']
        ).select_related('applicant', 'speciality').order_by('-total_score')

    return render(request, 'applications/rating.html', {
        'specialities': specialities,
        'current_speciality': current_speciality,
        'applications': applications,  # В шаблоне используйте {{ forloop.counter }}
    })


@login_required
def application_detail(request, application_id):
    application = get_object_or_404(Application, id=application_id)
    
    if request.user.role == 'applicant' and application.applicant != request.user:
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:home')
        
    # Для админов/операторов доступ разрешён (можно добавить проверку группы)
    return render(request, 'applications/detail.html', {'application': application})


@login_required
def submit_application(request, application_id):
    application = get_object_or_404(Application, id=application_id, applicant=request.user)
    if application.status != 'draft':
        messages.warning(request, 'Заявление уже отправлено')
        return redirect('applications:my_applications')
        
    application.status = 'submitted'
    application.save(update_fields=['status', 'updated_at'])
    messages.success(request, 'Заявление успешно отправлено на проверку!')
    return redirect('applications:my_applications')

# 👇 НОВАЯ ФУНКЦИЯ: Панель оператора/админа
@login_required
def staff_applications_list(request):
    if getattr(request.user, 'role', None) not in ['operator', 'admin']:
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:home')

    status_filter = request.GET.get('status', '')
    spec_filter = request.GET.get('speciality', '')

    qs = Application.objects.select_related('applicant', 'speciality').prefetch_related('documents').order_by('-created_at')

    if status_filter:
        qs = qs.filter(status=status_filter)
    if spec_filter:
        qs = qs.filter(speciality_id=spec_filter)

    context = {
        'applications': qs,
        'statuses': Application.STATUS_CHOICES,
        'specialities': Speciality.objects.filter(is_active=True),
        'status_filter': status_filter,
        'spec_filter': spec_filter,
    }
    return render(request, 'applications/staff_applications.html', context)