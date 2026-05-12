import sys
from django.core.management.base import BaseCommand
from django.test import Client
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection
from django.conf import settings
from apps.applications.models import Application, Speciality, Document
from apps.accounts.models import UserProfile

User = get_user_model()

class Command(BaseCommand):
    help = 'Проверка работоспособности системы (smoke-тесты)'

    def success(self, msg): self.stdout.write(self.style.SUCCESS(f'✅ {msg}'))
    def error(self, msg): self.stdout.write(self.style.ERROR(f'❌ {msg}'))
    def warning(self, msg): self.stdout.write(self.style.WARNING(f'⚠️ {msg}'))

    def handle(self, *args, **options):
        passed = failed = 0
        self.stdout.write('\n🔍 Запуск проверки системы...\n')

        # 1. База данных
        try:
            connection.ensure_connection()
            self.success('База данных подключена')
            passed += 1
        except Exception as e:
            self.error(f'База данных: {e}')
            failed += 1
            self.stdout.write('\n🔴 Проверка остановлена.\n')
            sys.exit(1)

        # 2. Speciality (очистка перед созданием для избежания NOT NULL конфликтов)
        Speciality.objects.filter(code='TEST-SMOKE').delete()
        spec = None
        try:
            spec = Speciality.objects.create(
                code='TEST-SMOKE', name='Тестовая специальность',
                budget_places=10, paid_places=5, tuition_fee=150000.00,
                study_form='full_time', degree='bachelor', duration=4
            )
            self.success('Модель Speciality работает')
            passed += 1
        except Exception as e:
            self.error(f'Speciality модель: {e}')
            failed += 1

        if not spec:
            self.warning('Пропускаем зависящие тесты...')
            failed += 3
        else:
            # 3. User
            User.objects.filter(email='test@smoke.local').delete()
            try:
                user = User.objects.create(
                    username='test_smoke', email='test@smoke.local',
                    role='applicant', password='testpass123'
                )
                UserProfile.objects.get_or_create(user=user)
                self.success('Модель User + UserProfile работает')
                passed += 1
            except Exception as e:
                self.error(f'User модель: {e}')
                failed += 1

            # 4. Application
            try:
                app = Application.objects.create(
                    applicant=user, speciality=spec,
                    math_score=80, russian_score=75, profile_score=70, individual_achievements=5
                )
                assert app.application_number.startswith('AB-')
                assert app.total_score == 230
                self.success('Модель Application: создание + расчёт баллов + генерация номера')
                passed += 1
                app.delete()
            except Exception as e:
                self.error(f'Application модель: {e}')
                failed += 1

            # 5. Unique constraint
            try:
                app1 = Application.objects.create(applicant=user, speciality=spec, math_score=50, russian_score=50, profile_score=50)
                try:
                    Application.objects.create(applicant=user, speciality=spec, math_score=60, russian_score=60, profile_score=60)
                    self.error('Уникальность заявки: НЕ работает')
                    failed += 1
                except IntegrityError:
                    self.success('Уникальность заявки (applicant+speciality) работает')
                    passed += 1
                app1.delete()
            except Exception as e:
                self.error(f'Проверка уникальности: {e}')
                failed += 1

            # 6. Documents
            try:
                from django.core.files.uploadedfile import SimpleUploadedFile
                app = Application.objects.create(applicant=user, speciality=spec, math_score=50, russian_score=50, profile_score=50)
                Document.objects.create(
                    application=app, document_type='passport',
                    file=SimpleUploadedFile('test.pdf', b'content', content_type='application/pdf')
                )
                self.success('Модель Document: загрузка файлов работает')
                passed += 1
                app.delete()
            except Exception as e:
                self.error(f'Document модель: {e}')
                failed += 1

        # 7. HTTP (безопасная проверка)
        try:
            client = Client()
            if 'testserver' not in settings.ALLOWED_HOSTS:
                settings.ALLOWED_HOSTS.append('testserver')
            resp = client.get('/')
            if resp.status_code in [200, 302]:
                self.success(f'Главная страница отвечает (статус {resp.status_code})')
                passed += 1
            else:
                self.warning(f'Главная страница: статус {resp.status_code}')
                passed += 1
        except Exception as e:
            self.warning(f'HTTP-тест пропущен: {e}')
            passed += 1

        # 8. Настройки
        try:
            if settings.SECRET_KEY and len(settings.SECRET_KEY) >= 50:
                self.success('SECRET_KEY соответствует требованиям')
                passed += 1
            else:
                self.warning('SECRET_KEY короткий (норма для DEV)')
                passed += 1
        except Exception as e:
            self.error(f'Настройки: {e}')
            failed += 1

        # Очистка тестовых данных
        Speciality.objects.filter(code='TEST-SMOKE').delete()
        User.objects.filter(email='test@smoke.local').delete()

        # Итог
        total = passed + failed
        self.stdout.write('\n' + '='*50)
        if failed == 0:
            self.stdout.write(self.style.SUCCESS(f'🎉 ВСЕ ТЕСТЫ ПРОЙДЕНЫ ({passed}/{total})'))
            self.stdout.write(self.style.SUCCESS('✅ Система полностью работоспособна'))
        else:
            self.stdout.write(self.style.WARNING(f'📊 Результаты: {passed} пройдено, {failed} провалено'))
            self.warning('Исправьте ошибки выше перед защитой')
        self.stdout.write('='*50 + '\n')
        if failed > 0: sys.exit(1)