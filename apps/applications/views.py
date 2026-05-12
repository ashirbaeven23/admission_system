from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Application, Document, Speciality
from .forms import ApplicationForm, DocumentForm
from apps.accounts.models import UserProfile

@login_required
def create_application(request):
    if request.user.role != 'applicant':
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:home')
    
    # Проверяем, есть ли уже профиль, если нет - создаем пустой
    profile, created = UserProfile.objects.get_or_create(user=request.user)
    
    if request.method == 'POST':
        form = ApplicationForm(request.POST)
        if form.is_valid():
            # Сохраняем паспортные данные в профиль
            profile.last_name = form.cleaned_data.get('last_name', '')
            profile.first_name = form.cleaned_data.get('first_name', '')
            profile.patronymic = form.cleaned_data.get('patronymic', '')
            profile.passport_series = form.cleaned_data.get('passport_series', '')
            profile.passport_number = form.cleaned_data.get('passport_number', '')
            profile.passport_issued_by = form.cleaned_data.get('passport_issued_by', '')
            profile.passport_issued_date = form.cleaned_data.get('passport_issued_date')
            profile.snils = form.cleaned_data.get('snils', '')
            profile.birth_date = form.cleaned_data.get('birth_date')
            profile.birth_place = form.cleaned_data.get('birth_place', '')
            profile.address = form.cleaned_data.get('address', '')
            profile.save()
            
            # Сохраняем заявление
            application = form.save(commit=False)
            application.applicant = request.user
            application.save()
            
            messages.success(request, 'Заявление успешно создано! Теперь загрузите документы.')
            return redirect('applications:upload_documents', application_id=application.id)
    else:
        # Предзаполняем форму данными из профиля, если они есть
        initial_data = {}
        if profile.passport_series:
            initial_data = {
                'last_name': profile.last_name,
                'first_name': profile.first_name,
                'patronymic': profile.patronymic,
                'passport_series': profile.passport_series,
                'passport_number': profile.passport_number,
                'passport_issued_by': profile.passport_issued_by,
                'passport_issued_date': profile.passport_issued_date,
                'snils': profile.snils,
                'birth_date': profile.birth_date,
                'birth_place': profile.birth_place,
                'address': profile.address,
            }
        form = ApplicationForm(initial=initial_data)
    
    return render(request, 'applications/create.html', {'form': form})

@login_required
def upload_documents(request, application_id):
    application = get_object_or_404(Application, id=application_id, applicant=request.user)
    
    if request.method == 'POST':
        form = DocumentForm(request.POST, request.FILES)
        if form.is_valid():
            document = form.save(commit=False)
            document.application = application
            document.save()
            messages.success(request, 'Документ загружен')
            return redirect('applications:upload_documents', application_id=application.id)
    else:
        form = DocumentForm()
    
    documents = application.documents.all()
    return render(request, 'applications/upload_documents.html', {
        'application': application,
        'form': form,
        'documents': documents
    })

@login_required
def my_applications(request):
    applications = Application.objects.filter(applicant=request.user).select_related('speciality')
    return render(request, 'applications/my_applications.html', {'applications': applications})

@login_required
def rating_list(request, speciality_id=None):
    specialities = Speciality.objects.filter(is_active=True)
    
    # Получаем ID из GET параметра
    if not speciality_id and request.GET.get('speciality'):
        speciality_id = request.GET.get('speciality')
    
    if speciality_id:
        try:
            current_speciality = Speciality.objects.get(id=speciality_id, is_active=True)
            applications = Application.objects.filter(
                speciality=current_speciality,
                status__in=['submitted', 'reviewed', 'approved', 'enrolled']
            ).select_related('applicant', 'applicant__profile').order_by('-total_score')
        except Speciality.DoesNotExist:
            current_speciality = None
            applications = []
    else:
        current_speciality = None
        applications = []
    
    # Добавляем позицию в рейтинге
    ranked_applications = []
    for idx, app in enumerate(applications, 1):
        ranked_applications.append({
            'position': idx,
            'application': app
        })
    
    context = {
        'specialities': specialities,
        'current_speciality': current_speciality,
        'applications': ranked_applications,
    }
    return render(request, 'applications/rating.html', context)

@login_required
def application_detail(request, application_id):
    application = get_object_or_404(Application, id=application_id)
    
    if request.user.role == 'applicant' and application.applicant != request.user:
        messages.error(request, 'Доступ запрещен')
        return redirect('dashboard:home')
    
    return render(request, 'applications/detail.html', {'application': application})
@login_required
def submit_application(request, application_id):
    application = get_object_or_404(Application, id=application_id, applicant=request.user)
    
    if application.status == 'draft':
        application.status = 'submitted'
        application.save()
        messages.success(request, f'Заявление {application.application_number} отправлено на проверку!')
    else:
        messages.warning(request, 'Заявление уже было отправлено')
    
    return redirect('applications:my_applications')