# users/urls.py
from django.urls import path, reverse_lazy
from . import views
from django.contrib.auth import views as auth_views
from django.core.mail import send_mail
from django.http import HttpResponse

app_name = 'users'
urlpatterns = [
    path('login/', auth_views.LoginView.as_view(template_name='users/login.html'), name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile, name='profile'),
    path('change-password/', views.force_password_change, name='force_password_change'),
    path('branches/', views.branch_management, name='branches'),
    path('branches/create/', views.branch_management, name='branch_create'),
    path('branches/<int:pk>/update/', views.branch_update, name='branch_update'),
    path('branches/<int:pk>/plan/', views.branch_update_plan, name='branch_update_plan'),
    path('staff/', views.staff_list, name='staff'),
    path('staff/<int:pk>/edit/', views.staff_edit, name='staff_edit'),
    path('staff/<int:pk>/set-active/', views.staff_set_active, name='staff_set_active'),
    path('staff/<int:pk>/reset-password/', views.staff_reset_password, name='staff_reset_password'),

    # --- Password Reset ---
    path('password-reset/', auth_views.PasswordResetView.as_view(
        template_name='users/password_reset.html',
        email_template_name='users/password_reset_email.html',
        subject_template_name='registration/password_reset_subject.txt',
        success_url=reverse_lazy('users:password_reset_done'),
    ), name='password_reset'),
    path('password-reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='users/password_reset_done.html'
    ), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='users/password_reset_confirm.html',
        success_url=reverse_lazy('users:password_reset_complete'),
    ), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='users/password_reset_complete.html'
    ), name='password_reset_complete'),
]

