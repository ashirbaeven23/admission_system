from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from .models import User
from .forms import UserRegistrationForm
from apps.applications.models import Application

def register(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.role = 'applicant'
            user.save()
            
            login(request, user)
            messages.success(request, 'Регистрация успешна! Теперь заполните заявление.')
            return redirect('applications:create')
    else:
        form = UserRegistrationForm()
    
    return render(request, 'accounts/register.html', {'form': form})

@login_required
def profile(request):
    # Получаем все заявления абитуриента
    applications = Application.objects.filter(applicant=request.user)
    
    # Для каждого заявления считаем позицию в рейтинге
    applications_with_rating = []
    for app in applications:
        # Считаем количество абитуриентов с баллами выше
        higher_scores = Application.objects.filter(
            speciality=app.speciality,
            status__in=['submitted', 'reviewed', 'approved', 'enrolled'],
            total_score__gt=app.total_score
        ).count()
        
        position = higher_scores + 1
        
        # Общее количество абитуриентов на эту специальность
        total_applicants = Application.objects.filter(
            speciality=app.speciality,
            status__in=['submitted', 'reviewed', 'approved', 'enrolled']
        ).count()
        
        # Вычисляем процент
        percent = round((position / total_applicants) * 100) if total_applicants > 0 else 0
        
        applications_with_rating.append({
            'application': app,
            'position': position,
            'total': total_applicants,
            'percent': percent,
        })
    
    # Находим лучшее заявление (с наивысшей позицией)
    best_application = None
    best_position = None
    if applications_with_rating:
        best_application = min(applications_with_rating, key=lambda x: x['position'])
        best_position = best_application['position']
    
    context = {
        'applications_with_rating': applications_with_rating,
        'best_application': best_application,
        'best_position': best_position,
    }
    return render(request, 'accounts/profile.html', context)