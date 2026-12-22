"""LeaveHub загваруудыг Django admin хэсэгт бүртгэж удирдах тохиргоо."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import EmailUserChangeForm, EmailUserCreationForm
from .models import (
    ApprovalRecord,
    Employee,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    User,
    WorkSchedule,
)


@admin.register(User)
class LeaveHubUserAdmin(UserAdmin):
    """Нэвтрэх нэр болгон имэйл харуулдаг хэрэглэгчийн админ."""

    form = EmailUserChangeForm
    add_form = EmailUserCreationForm
    ordering = ('email',)
    list_display = ('email', 'first_name', 'last_name', 'is_staff', 'is_active')
    search_fields = ('email', 'first_name', 'last_name')
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Хувийн мэдээлэл', {'fields': ('first_name', 'last_name')}),
        (
            'Эрх ба төлөв',
            {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')},
        ),
        ('Огноо', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (
            None,
            {
                'classes': ('wide',),
                'fields': ('email', 'password1', 'password2', 'is_staff', 'is_active'),
            },
        ),
    )
    filter_horizontal = ('groups', 'user_permissions')


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    """Ажилтны мэдээлэл, удирдлага болон хэрэглэгчийн холбоосын админ."""

    list_display = ('employee_id', 'full_name', 'department', 'position', 'role', 'is_active')
    list_filter = ('department', 'role', 'work_condition', 'is_active')
    search_fields = ('employee_id', 'full_name', 'email', 'department', 'position')
    autocomplete_fields = ('manager', 'user')


@admin.register(LeaveType)
class LeaveTypeAdmin(admin.ModelAdmin):
    """Чөлөөний төрлийн тохиргооны админ."""

    list_display = ('code', 'name_mn', 'payroll_code', 'deducts_annual_balance', 'is_active')
    list_filter = ('deducts_annual_balance', 'requires_hr_approval', 'is_active')
    search_fields = ('code', 'name_mn', 'name_en', 'payroll_code')


@admin.register(LeaveBalance)
class LeaveBalanceAdmin(admin.ModelAdmin):
    """Амралтын эрх болон үлдэгдлийг харах админ."""

    list_display = ('employee', 'as_of_date', 'entitlement_days', 'used_days', 'remaining_days')
    list_filter = ('as_of_date',)
    search_fields = ('employee__employee_id', 'employee__full_name')
    autocomplete_fields = ('employee',)
    readonly_fields = ('remaining_days',)


@admin.register(WorkSchedule)
class WorkScheduleAdmin(admin.ModelAdmin):
    """Ажилтны өдөр тутмын ажлын хуваарийн админ."""

    list_display = ('employee', 'work_date', 'day_status', 'scheduled_hours')
    list_filter = ('day_status', 'work_date')
    search_fields = ('employee__employee_id', 'employee__full_name')
    autocomplete_fields = ('employee',)
    date_hierarchy = 'work_date'


class ApprovalRecordInline(admin.TabularInline):
    """Хүсэлтийн хуудсанд зөвшөөрлийн түүхийг харуулах мөр."""

    model = ApprovalRecord
    extra = 0
    can_delete = False
    readonly_fields = (
        'approver',
        'stage',
        'decision',
        'approved_days',
        'comments',
        'decided_at',
    )

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    """Хүсэлтийн мэдээллийг харах; шийдвэрийг зөвхөн workflow-оор бүртгэнэ."""

    list_display = (
        'employee',
        'leave_type',
        'start_date',
        'end_date',
        'calculated_days',
        'approved_days',
        'status',
        'approval_stage',
    )
    list_filter = ('status', 'approval_stage', 'leave_type', 'submitted_at')
    search_fields = ('employee__employee_id', 'employee__full_name', 'reason')
    autocomplete_fields = ('employee', 'leave_type')
    date_hierarchy = 'submitted_at'
    inlines = (ApprovalRecordInline,)
    readonly_fields = (
        'employee',
        'leave_type',
        'start_date',
        'end_date',
        'reason',
        'calculated_days',
        'approved_days',
        'status',
        'approval_stage',
        'submitted_at',
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ApprovalRecord)
class ApprovalRecordAdmin(admin.ModelAdmin):
    """Зөвшөөрөл, татгалзлын өөрчлөгдөхгүй түүхийг харах админ."""

    list_display = ('leave_request', 'approver', 'stage', 'decision', 'approved_days', 'decided_at')
    list_filter = ('stage', 'decision', 'decided_at')
    search_fields = ('leave_request__employee__full_name', 'approver__email', 'comments')
    autocomplete_fields = ('leave_request', 'approver')
    date_hierarchy = 'decided_at'
    readonly_fields = (
        'leave_request',
        'approver',
        'stage',
        'decision',
        'approved_days',
        'comments',
        'decided_at',
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
