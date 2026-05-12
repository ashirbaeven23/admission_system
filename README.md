echo "# Admission System - Электронная приёмная комиссия" >> README.md
echo "" >> README.md
echo "## Описание проекта" >> README.md
echo "Дипломный проект - автоматизация приёма документов в колледж." >> README.md
echo "" >> README.md
echo "## Технологии" >> README.md
echo "- Python 3.12" >> README.md
echo "- Django 4.2" >> README.md
echo "- Bootstrap 5.3" >> README.md
echo "- SQLite" >> README.md
echo "" >> README.md
echo "## Установка" >> README.md
echo '```bash' >> README.md
echo "git clone https://github.com/ashirbaeven23/admission_system.git" >> README.md
echo "cd admission_system" >> README.md
echo "python -m venv venv" >> README.md
echo "venv\Scripts\activate" >> README.md
echo "pip install -r requirements.txt" >> README.md
echo "python manage.py migrate" >> README.md
echo "python manage.py runserver" >> README.md
echo '```' >> README.md

git add README.md
git commit -m "Add README.md"
git push