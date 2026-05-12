from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', TemplateView.as_view(template_name='index.html'), name='index'),
    path('home/', TemplateView.as_view(template_name='dashboard/index.html'), name='home'),
    path('accounts/', include('apps.accounts.urls')),
    path('applications/', include('apps.applications.urls')),
    path('dashboard/', include('apps.dashboard.urls')),
]

# Раздача медиа/статических файлов только в DEBUG
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)