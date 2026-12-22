"""Чөлөөний хүсэлт тооцох, давхардах эсэхийг шалгах, шийдвэрлэх үйлдлүүд."""

from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from .models import (
    ApprovalRecord,
    ApprovalStage,
    Employee,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    User,
    WorkSchedule,
)

MANAGER_ROLES = (Employee.Role.MANAGER, Employee.Role.ADMIN)


def latest_balance(employee, *, lock=False):
    """Ажилтны хамгийн сүүлийн бүртгэгдсэн үлдэгдлийг буцаана."""
    balances = LeaveBalance.objects.filter(employee=employee).order_by('-as_of_date', '-pk')
    if lock:
        balances = balances.select_for_update()
    return balances.first()


def calculate_leave_days(employee, leave_type, start_date, end_date):
    """Хуваарийн WORK өдрийг тоолж, хүсэлтийн үндсэн шалгалтуудыг хийнэ."""
    if end_date < start_date:
        raise ValidationError({'end_date': 'Дуусах огноо эхлэх огнооноос өмнө байж болохгүй.'})
    if employee.manager_id is None or employee.manager.role not in MANAGER_ROLES:
        raise ValidationError(
            'Шууд удирдлагын бүртгэл байхгүй эсвэл удирдлагын эрх тохируулагдаагүй байна. '
            'Хүний нөөцтэй холбогдоно уу.'
        )

    overlapping = LeaveRequest.objects.filter(
        employee=employee,
        status__in=(LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED),
        start_date__lte=end_date,
        end_date__gte=start_date,
    )
    if overlapping.exists():
        raise ValidationError('Энэ хугацаатай давхцсан хүсэлт бүртгэлтэй байна.')

    schedule = WorkSchedule.objects.filter(
        employee=employee,
        work_date__range=(start_date, end_date),
    )
    expected_days = (end_date - start_date).days + 1
    if schedule.count() != expected_days:
        raise ValidationError(
            'Сонгосон хугацааны ажлын хуваарь бүрэн байхгүй байна. '
            'Хүний нөөцтэй холбогдоно уу.'
        )

    calculated_days = schedule.filter(day_status=WorkSchedule.DayStatus.WORK).count()
    if calculated_days > 32767:
        raise ValidationError('Тооцсон хоног өгөгдлийн сангийн зөвшөөрөгдөх хэмжээнээс хэтэрлээ.')
    if leave_type.deducts_annual_balance:
        balance = latest_balance(employee)
        if balance is None or balance.remaining_days < calculated_days:
            raise ValidationError('Ээлжийн амралтын үлдэгдэл хүрэлцэхгүй байна.')
    return calculated_days


@transaction.atomic
def create_leave_request(employee, leave_type, start_date, end_date, reason):
    """Хүсэлтийг шалгаад шууд удирдлагад хүлээгдэж буйгаар үүсгэнэ."""
    employee = (
        Employee.objects.select_for_update()
        .select_related('manager')
        .filter(pk=employee.pk, is_active=True)
        .first()
    )
    if employee is None:
        raise ValidationError('Ажилтны идэвхтэй бүртгэл олдсонгүй.')
    leave_type = LeaveType.objects.filter(pk=leave_type.pk, is_active=True).first()
    if leave_type is None:
        raise ValidationError('Сонгосон чөлөөний төрөл идэвхгүй байна.')
    calculated_days = calculate_leave_days(
        employee,
        leave_type,
        start_date,
        end_date,
    )
    return LeaveRequest.objects.create(
        employee=employee,
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        reason=reason.strip(),
        calculated_days=calculated_days,
        approval_stage=ApprovalStage.MANAGER,
    )


@transaction.atomic
def decide_leave_request(
    request_id,
    actor: User,
    decision,
    *,
    comments='',
    approved_days=None,
):
    """Зөвхөн тухайн шатны эрхтэй удирдлага/HR шийдвэр гаргаж чадна."""
    employee = (
        Employee.objects.select_for_update()
        .filter(user=actor, is_active=True)
        .first()
    )
    if employee is None:
        raise PermissionDenied('Ажилтны идэвхтэй бүртгэл олдсонгүй.')

    leave_request = (
        LeaveRequest.objects.select_for_update()
        .select_related('employee', 'leave_type')
        .filter(pk=request_id)
        .first()
    )
    if leave_request is None:
        raise PermissionDenied('Энэ хүсэлтэд хандах эрхгүй байна.')
    if leave_request.status != LeaveRequest.Status.PENDING:
        raise ValidationError('Энэ хүсэлт аль хэдийн шийдвэрлэгдсэн байна.')
    if decision not in ApprovalRecord.Decision.values:
        raise ValidationError('Шийдвэрийн утга буруу байна.')

    stage = leave_request.approval_stage
    if stage == ApprovalStage.MANAGER:
        if (
            employee.role not in MANAGER_ROLES
            or leave_request.employee.manager_id != employee.pk
            or leave_request.employee_id == employee.pk
        ):
            raise PermissionDenied('Зөвхөн тухайн ажилтны шууд удирдлага шийдвэр гаргана.')
    elif stage == ApprovalStage.HR:
        if (
            employee.role != Employee.Role.HR
            or leave_request.employee_id == employee.pk
        ):
            raise PermissionDenied('Энэ шатанд зөвхөн хүний нөөц шийдвэр гаргана.')
    else:
        raise ValidationError('Хүсэлтийн зөвшөөрлийн үе шат буруу байна.')

    final_days = None
    if stage == ApprovalStage.HR and decision == ApprovalRecord.Decision.APPROVED:
        if (
            isinstance(approved_days, bool)
            or not isinstance(approved_days, int)
            or approved_days < 0
            or approved_days > 32767
        ):
            raise ValidationError(
                'HR-аас батлах хоногийг 0-32767 хоорондох бүхэл тоогоор оруулна уу.'
            )
        final_days = approved_days
        if leave_request.leave_type.deducts_annual_balance:
            balance = latest_balance(leave_request.employee, lock=True)
            if balance is None or balance.remaining_days < final_days:
                raise ValidationError('HR-ийн баталсан хоногт амралтын үлдэгдэл хүрэлцэхгүй байна.')
            balance.used_days += final_days
            balance.save(update_fields=('used_days',))

    if decision == ApprovalRecord.Decision.REJECTED:
        leave_request.status = LeaveRequest.Status.REJECTED
        leave_request.approval_stage = ApprovalStage.COMPLETE
    elif stage == ApprovalStage.MANAGER:
        leave_request.approval_stage = ApprovalStage.HR
    else:
        leave_request.status = LeaveRequest.Status.APPROVED
        leave_request.approval_stage = ApprovalStage.COMPLETE
        leave_request.approved_days = final_days

    ApprovalRecord.objects.create(
        leave_request=leave_request,
        approver=actor,
        stage=stage,
        decision=decision,
        approved_days=final_days,
        comments=comments.strip(),
    )
    leave_request.save(
        update_fields=('status', 'approval_stage', 'approved_days')
    )
    return leave_request
