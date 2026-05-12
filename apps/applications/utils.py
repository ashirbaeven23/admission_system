import os
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from django.conf import settings



# Регистрируем русский шрифт из системной папки Windows
def register_russian_font():
    """Регистрация шрифта с поддержкой кириллицы"""
    
    # Список возможных путей к шрифтам в Windows
    font_paths = [
        "C:/Windows/Fonts/arial.ttf",           # Arial
        "C:/Windows/Fonts/ariali.ttf",          # Arial Italic
        "C:/Windows/Fonts/arialb.ttf",          # Arial Bold
        "C:/Windows/Fonts/times.ttf",           # Times New Roman
        "C:/Windows/Fonts/timesbd.ttf",         # Times New Roman Bold
        "C:/Windows/Fonts/calibri.ttf",         # Calibri
        "C:/Windows/Fonts/consola.ttf",         # Consolas
    ]
    
    for font_path in font_paths:
        if os.path.exists(font_path):
            try:
                pdfmetrics.registerFont(TTFont('RussianFont', font_path))
                print(f"✅ Шрифт загружен: {font_path}")
                return 'RussianFont'
            except Exception as e:
                print(f"⚠️ Ошибка загрузки {font_path}: {e}")
                continue
    
    print("❌ Русский шрифт не найден! Буквы будут отображаться квадратами.")
    print("   Проверьте наличие шрифтов в C:/Windows/Fonts/")
    return 'Helvetica'

# Регистрируем шрифт при загрузке модуля
RUSSIAN_FONT = register_russian_font()

def get_month_name(month):
    """Возвращает название месяца на русском"""
    months = [
        'января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
        'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'
    ]
    return months[month - 1]

def generate_enrollment_order(application):
    """Генерация приказа о зачислении в формате PDF с русским текстом"""
    
    # Создаем директорию
    orders_dir = os.path.join(settings.MEDIA_ROOT, 'orders')
    os.makedirs(orders_dir, exist_ok=True)
    
    # Имя файла
    filename = f"order_{application.application_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = os.path.join(orders_dir, filename)
    
    # Создаем PDF документ
    doc = SimpleDocTemplate(
        filepath, 
        pagesize=A4, 
        topMargin=20*mm, 
        bottomMargin=20*mm,
        leftMargin=25*mm,
        rightMargin=20*mm
    )
    
    styles = getSampleStyleSheet()
    
    # Стиль для заголовка
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Normal'],
        fontName=RUSSIAN_FONT,
        fontSize=16,
        alignment=TA_CENTER,
        spaceAfter=20,
        leading=20
    )
    
    # Стиль для обычного текста
    body_style = ParagraphStyle(
        'BodyStyle',
        parent=styles['Normal'],
        fontName=RUSSIAN_FONT,
        fontSize=11,
        alignment=TA_JUSTIFY,
        spaceAfter=10,
        leading=14
    )
    
    # Стиль для подписей
    signature_style = ParagraphStyle(
        'SignatureStyle',
        parent=styles['Normal'],
        fontName=RUSSIAN_FONT,
        fontSize=10,
        spaceBefore=20,
        leading=12
    )
    
    story = []
    
    # Шапка документа
    story.append(Paragraph("МИНИСТЕРСТВО ОБРАЗОВАНИЯ И НАУКИ РФ", body_style))
    story.append(Paragraph("ФЕДЕРАЛЬНОЕ ГОСУДАРСТВЕННОЕ БЮДЖЕТНОЕ", body_style))
    story.append(Paragraph("ОБРАЗОВАТЕЛЬНОЕ УЧРЕЖДЕНИЕ", body_style))
    story.append(Spacer(1, 5))
    story.append(Paragraph("«КОЛЛЕДЖ БУДУЩЕГО»", title_style))
    story.append(Spacer(1, 30))
    
    # Заголовок приказа
    story.append(Paragraph("ПРИКАЗ", title_style))
    story.append(Spacer(1, 10))
    story.append(Paragraph(f"№ {application.application_number}", body_style))
    story.append(Paragraph(f"от «{datetime.now().strftime('%d')}» {get_month_name(datetime.now().month)} {datetime.now().strftime('%Y')} г.", body_style))
    story.append(Spacer(1, 20))
    
    story.append(Paragraph("О зачислении в состав обучающихся", title_style))
    story.append(Spacer(1, 25))
    
    # Основной текст
    story.append(Paragraph("На основании решения Приемной комиссии (протокол № 1 от 01 августа 2026 года) ПРИКАЗЫВАЮ:", body_style))
    story.append(Spacer(1, 15))
    
    # Формируем ФИО
    full_name = f"{application.applicant.profile.last_name} {application.applicant.profile.first_name}"
    if application.applicant.profile.patronymic:
        full_name += f" {application.applicant.profile.patronymic}"
    
    # Паспортные данные
    passport = f"{application.applicant.profile.passport_series} {application.applicant.profile.passport_number}"
    
    # Информация о студенте
    story.append(Paragraph("1. Зачислить с 01 сентября 2026 года в число студентов Колледжа Будущего:", body_style))
    story.append(Spacer(1, 5))
    story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;<b>{full_name}</b>", body_style))
    story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;Паспорт: {passport}", body_style))
    story.append(Spacer(1, 5))
    story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;на <b>бюджетную</b> форму обучения", body_style))
    story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;по специальности <b>{application.speciality.code} {application.speciality.name}</b>", body_style))
    story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;срок освоения образовательной программы: <b>{application.speciality.duration} года</b>", body_style))
    story.append(Spacer(1, 20))
    
    # Основание
    story.append(Paragraph("2. Основание зачисления:", body_style))
    story.append(Paragraph(f"   - Заявление о приеме № {application.application_number} от {application.created_at.strftime('%d.%m.%Y')}", body_style))
    story.append(Paragraph(f"   - Результаты вступительных испытаний: {application.total_score} баллов", body_style))
    story.append(Paragraph("   - Наличие оригинала документа об образовании", body_style))
    story.append(Spacer(1, 25))
    
    # Подписи
    story.append(Paragraph("Директор колледжа", body_style))
    story.append(Spacer(1, 20))
    story.append(Paragraph("__________________ /Иванов И.И./", signature_style))
    story.append(Spacer(1, 15))
    story.append(Paragraph("Главный бухгалтер", body_style))
    story.append(Spacer(1, 20))
    story.append(Paragraph("__________________ /Петрова П.П./", signature_style))
    
    # Строим PDF
    try:
        doc.build(story)
        print(f"✅ PDF успешно создан: {filepath}")
    except Exception as e:
        print(f"❌ Ошибка создания PDF: {e}")
        return None
    
    return f'orders/{filename}'

def generate_excel_report(applications):
    """Генерация Excel-отчета со списком заявлений"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    
    wb = Workbook()
    ws = wb.active
    ws.title = "Заявления абитуриентов"
    
    # Заголовки
    headers = ['№', 'Номер заявления', 'ФИО', 'Email', 'Специальность', 
               'Математика', 'Русский язык', 'Профильный предмет', 'Итого', 'Статус', 'Дата подачи']
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col)
        cell.value = header
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        cell.alignment = Alignment(horizontal="center")
    
    # Данные
    for idx, app in enumerate(applications, 1):
        full_name = f"{app.applicant.profile.last_name} {app.applicant.profile.first_name}"
        row = [
            idx,
            app.application_number,
            full_name,
            app.applicant.email,
            app.speciality.name,
            app.math_score,
            app.russian_score,
            app.profile_score,
            app.total_score,
            app.get_status_display(),
            app.created_at.strftime('%d.%m.%Y')
        ]
        ws.append(row)
    
    # Настройка ширины колонок
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 40)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Сохраняем файл
    reports_dir = os.path.join(settings.MEDIA_ROOT, 'reports')
    os.makedirs(reports_dir, exist_ok=True)
    
    filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    filepath = os.path.join(reports_dir, filename)
    wb.save(filepath)
    
    print(f"✅ Excel отчет создан: {filepath}")
    return f'reports/{filename}'