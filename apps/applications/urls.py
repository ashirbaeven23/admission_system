from django.urls import path
from . import views

app_name = 'applications'

urlpatterns = [
    path('create/', views.create_application, name='create'),
    path('upload/<int:application_id>/', views.upload_documents, name='upload_documents'),
    path('submit/<int:application_id>/', views.submit_application, name='submit_application'),
    path('my/', views.my_applications, name='my_applications'),
    path('rating/', views.rating_list, name='rating_list'),
    path('rating/<int:speciality_id>/', views.rating_list, name='rating_detail'),
    path('<int:application_id>/', views.application_detail, name='detail'),
]