from django.db import models
from django.db.models import UniqueConstraint
from django.core.validators import MinValueValidator, MaxValueValidator, FileExtensionValidator
from django.conf import settings
from django.utils import timezone
import secrets

class Speciality(models.Model):
    STUDY_FORMS = [
        ('full_time', 'Очная'),
        ('part_time', 'Заочная'),
        ('evening', 'Очно-заочная'),
    ]
    
    DEGREE_TYPES = [
        ('bachelor', 'Бакалавриат'),
        ('specialist', 'Специалитет'),
        ('master', 'Магистратура'),
    ]
    
    code = models.CharField(max_length=20, unique=True, verbose_name='Код специальности')
    name = models.CharField(max_length=200, verbose_name='Название специальности')
    degree = models.CharField(max_length=20, choices=DEGREE_TYPES, default='bachelor', verbose_name='Уровень образования')
    study_form = models.CharField(max_length=20, choices=STUDY_FORMS, default='full_time', verbose_name='Форма обучения')
    duration = models.IntegerField(default=4, verbose_name='Срок обучения (лет)')
    
    budget_places = models.IntegerField(verbose_name='Бюджетные места')
    paid_places = models.IntegerField(verbose_name='Платные места')
    tuition_fee = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Стоимость обучения (в год)')
    
    passing_score_2024 = models.IntegerField(default=0, verbose_name='Проходной балл 2024')
    passing_score_2025 = models.IntegerField(default=0, verbose_name='Проходной балл 2025')
    
    description = models.TextField(blank=True, verbose_name='Описание')
    curriculum = models.TextField(blank=True, verbose_name='Учебный план (ключевые дисциплины)')
    career_opportunities = models.TextField(blank=True, verbose_name='Карьерные перспективы')
    
    is_active = models.BooleanField(default=True, verbose_name='Набор открыт')
    sort_order = models.IntegerField(default=0, verbose_name='Порядок сортировки')
    
    class Meta:
        verbose_name = 'Специальность'
        verbose_name_plural = 'Специальности'
        ordering = ['sort_order', 'code']
    
    def __str__(self):
        return f"{self.code} - {self.name}"
    # ✅ Кастомные get_*_display удалены. Django автоматически создаёт их для полей с choices.

class Application(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Черновик'),
        ('submitted', 'Подано'),
        ('reviewed', 'На проверке'),
        ('approved', 'Одобрено'),
        ('enrolled', 'Зачислен'),
        ('rejected', 'Отклонено'),
    ]
    
    # ✅ Заменён прямой импорт User на settings.AUTH_USER_MODEL (предотвращает циклические импорты)
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='applications', verbose_name='Абитуриент')
    speciality = models.ForeignKey(Speciality, on_delete=models.CASCADE, related_name='applications', verbose_name='Специальность')
    
    application_number = models.CharField(max_length=20, unique=True, editable=False, verbose_name='Номер заявления')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft', verbose_name='Статус')
    order_pdf = models.CharField(max_length=255, blank=True, null=True, verbose_name='Приказ о зачислении')
    math_score = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(100)], verbose_name='Баллы математика')
    russian_score = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(100)], verbose_name='Баллы русский язык')
    profile_score = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(100)], verbose_name='Баллы профильный предмет')
    total_score = models.IntegerField(editable=False, verbose_name='Суммарный балл')
    
    individual_achievements = models.IntegerField(default=0, validators=[MinValueValidator(0), MaxValueValidator(10)], verbose_name='Индивидуальные достижения')
    
    comments = models.TextField(blank=True, verbose_name='Комментарии')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Заявление'
        verbose_name_plural = 'Заявления'
        # ✅ unique_together заменён на современный UniqueConstraint
        constraints = [
            UniqueConstraint(fields=['applicant', 'speciality'], name='unique_applicant_speciality')
        ]
        ordering = ['-total_score']
    
    def save(self, *args, **kwargs):
        self.total_score = self.math_score + self.russian_score + self.profile_score + self.individual_achievements
        if not self.application_number:
            year = timezone.now().strftime('%Y')
            # ✅ Безопасная генерация с проверкой на коллизии
            for _ in range(10):
                num = f"AB-{year}-{secrets.randbelow(90000) + 10000}"
                if not Application.objects.filter(application_number=num).exists():
                    self.application_number = num
                    break
            else:
                raise ValueError("Не удалось сгенерировать уникальный номер заявления")
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.application_number} - {self.applicant.email}"
    # ✅ Методы get_position_in_rating/get_total_applicants удалены. 
    # Ранжирование должно делаться в View через order_by('-total_score') 
    # и выводиться в шаблоне через {{ forloop.counter }} (избегает N+1 запросов).
    def get_position_in_rating(self):
        """Получить позицию в рейтинге по специальности (для совместимости)"""
        # Считаем, сколько заявок с более высоким баллом уже поданы
        higher = Application.objects.filter(
            speciality=self.speciality,
            status__in=['submitted', 'reviewed', 'approved', 'enrolled'],
            total_score__gt=self.total_score
        ).count()
        return higher + 1

class Document(models.Model):
    DOCUMENT_TYPES = [
        ('passport', 'Паспорт'),
        ('education', 'Документ об образовании'),
        ('photo', 'Фотография'),
        ('snils', 'СНИЛС'),
        ('benefits', 'Документ о льготах'),
        ('other', 'Прочее'),
    ]
    
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name='documents', verbose_name='Заявление')
    document_type = models.CharField(max_length=20, choices=DOCUMENT_TYPES, verbose_name='Тип документа')
    file = models.FileField(
        upload_to='documents/%Y/%m/%d/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'jpg', 'png', 'jpeg'])],
        verbose_name='Файл'
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Документ'
        verbose_name_plural = 'Документы'
    
    def __str__(self):
        return f"{self.get_document_type_display()} - {self.application.application_number}"

class News(models.Model):
    title = models.CharField(max_length=200, verbose_name='Заголовок')
    content = models.TextField(verbose_name='Содержание')
    image = models.ImageField(upload_to='news/%Y/%m/', blank=True, null=True, verbose_name='Изображение')
    is_important = models.BooleanField(default=False, verbose_name='Важная новость')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Новость'
        verbose_name_plural = 'Новости'
        ordering = ['-is_important', '-created_at']
    
    def __str__(self):
        return self.title

class FAQ(models.Model):
    question = models.CharField(max_length=300, verbose_name='Вопрос')
    answer = models.TextField(verbose_name='Ответ')
    sort_order = models.IntegerField(default=0, verbose_name='Порядок')
    
    class Meta:
        verbose_name = 'Вопрос-ответ'
        verbose_name_plural = 'Вопросы-ответы'
        ordering = ['sort_order']
    
    def __str__(self):
        return self.question