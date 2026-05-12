from django.core.management.base import BaseCommand
from django.contrib.auth.hashers import make_password
from apps.accounts.models import User

class Command(BaseCommand):
    help = 'Добавляет пользователей с разными ролями'
    
    def handle(self, *args, **options):
        # Создание оператора
        if not User.objects.filter(email='operator@college.ru').exists():
            operator = User.objects.create(
                email='operator@college.ru',
                username='operator',
                phone='+79001234567',
                role='operator',
                password=make_password('operator123'),
                is_verified=True
            )
            self.stdout.write(self.style.SUCCESS('✅ Оператор создан: operator@college.ru / operator123'))
        else:
            self.stdout.write(self.style.WARNING('⚠️ Оператор уже существует'))
        
        # Создание куратора
        if not User.objects.filter(email='curator@college.ru').exists():
            curator = User.objects.create(
                email='curator@college.ru',
                username='curator',
                phone='+79007654321',
                role='curator',
                password=make_password('curator123'),
                is_verified=True
            )
            self.stdout.write(self.style.SUCCESS('✅ Куратор создан: curator@college.ru / curator123'))
        else:
            self.stdout.write(self.style.WARNING('⚠️ Куратор уже существует'))
        
        # Создание администратора (если нет)
        if not User.objects.filter(is_superuser=True).exists():
            admin = User.objects.create_superuser(
                email='admin@college.ru',
                username='admin',
                phone='+79009998877',
                role='admin',
                password='admin123'
            )
            self.stdout.write(self.style.SUCCESS('✅ Администратор создан: admin@college.ru / admin123'))
        
        # Создание тестового абитуриента
        if not User.objects.filter(email='applicant@college.ru').exists():
            applicant = User.objects.create(
                email='applicant@college.ru',
                username='applicant',
                phone='+79001112233',
                role='applicant',
                password=make_password('applicant123'),
                is_verified=True
            )
            self.stdout.write(self.style.SUCCESS('✅ Абитуриент создан: applicant@college.ru / applicant123'))
        
        self.stdout.write(self.style.SUCCESS('\n📊 Статистика:'))
        self.stdout.write(f'  Абитуриенты: {User.objects.filter(role="applicant").count()}')
        self.stdout.write(f'  Операторы: {User.objects.filter(role="operator").count()}')
        self.stdout.write(f'  Кураторы: {User.objects.filter(role="curator").count()}')
        self.stdout.write(f'  Администраторы: {User.objects.filter(role="admin").count()}')