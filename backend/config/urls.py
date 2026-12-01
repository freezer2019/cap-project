from django.contrib import admin
from django.urls import include, path
from core import views

urlpatterns = [path('admin/', admin.site.urls), path('api/', include(views.router.urls)), path('api/login/', views.login_view), path('api/logout/', views.logout_view), path('api/me/', views.me_view), path('api/csrf/', views.csrf_view), path('api/day/', views.day_view), path('api/my-tasks/', views.my_tasks_view), path('api/password-reset/', views.password_reset_view), path('api/password-reset/confirm/', views.password_reset_confirm_view)]
