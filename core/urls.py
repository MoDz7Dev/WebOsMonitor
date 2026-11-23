from django.urls import path

from core import views

urlpatterns = [
    path('', views.index_view, name='index'),
    path('api/simulate/cpu/', views.simulate_cpu_view, name='simulate_cpu'),
    path('api/simulate/ram/', views.simulate_ram_view, name='simulate_ram'),
    path('api/batch/execute/', views.batch_execute_view, name='batch_execute'),
]