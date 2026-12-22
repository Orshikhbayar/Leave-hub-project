"""Ажилтны бүртгэл, нэвтрэлт болон нууц үг сэргээх URL-ууд."""

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from .forms import EmailPasswordResetForm, EmailSetPasswordForm
from .views import (
    EmployeeLoginView,
    create_leave_request_view,
    export_approved_requests,
    home,
    hr_dashboard,
    hr_leave_requests,
    leave_balance,
    leave_request_detail,
    logout_view,
    manager_leave_requests,
    my_leave_requests,
    register,
    registration_pending,
    verify_email,
)


app_name = 'accounts'

urlpatterns = [
    path('', home, name='home'),
    path('balance/', leave_balance, name='leave_balance'),
    path('requests/', my_leave_requests, name='my_leave_requests'),
    path('requests/new/', create_leave_request_view, name='create_leave_request'),
    path('requests/<int:pk>/', leave_request_detail, name='leave_request_detail'),
    path('manager/requests/', manager_leave_requests, name='manager_leave_requests'),
    path('hr/dashboard/', hr_dashboard, name='hr_dashboard'),
    path('hr/requests/', hr_leave_requests, name='hr_leave_requests'),
    path(
        'payroll/approved-requests.xlsx',
        export_approved_requests,
        name='export_approved_requests',
    ),
    path('register/', register, name='register'),
    path('register/pending/', registration_pending, name='registration_pending'),
    path('verify-email/<uidb64>/<token>/', verify_email, name='verify_email'),
    path('login/', EmployeeLoginView.as_view(), name='login'),
    path('logout/', logout_view, name='logout'),
    path(
        'password-reset/',
        auth_views.PasswordResetView.as_view(
            form_class=EmailPasswordResetForm,
            template_name='accounts/password_reset_form.html',
            email_template_name='accounts/password_reset_email.txt',
            subject_template_name='accounts/password_reset_subject.txt',
            success_url=reverse_lazy('accounts:password_reset_done'),
        ),
        name='password_reset',
    ),
    path(
        'password-reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='accounts/password_reset_done.html'
        ),
        name='password_reset_done',
    ),
    path(
        'password-reset/confirm/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            form_class=EmailSetPasswordForm,
            template_name='accounts/password_reset_confirm.html',
            success_url=reverse_lazy('accounts:password_reset_complete'),
        ),
        name='password_reset_confirm',
    ),
    path(
        'password-reset/complete/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='accounts/password_reset_complete.html'
        ),
        name='password_reset_complete',
    ),
]
