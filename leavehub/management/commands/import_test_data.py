"""JSON жишээ өгөгдлийг шалгаж SQLite өгөгдлийн санд импортлох команд."""

import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from leavehub.models import Employee, LeaveBalance, LeaveType, WorkSchedule


TABLES = ('Employees', 'Leave_Balance', 'Leave_Types', 'Work_Calendar')


class Command(BaseCommand):
    """LeaveHub-ийн дөрвөн хүснэгтийн тест өгөгдлийг шалгаж, аюулгүй импортлоно."""

    help = 'LeaveHub-ийн тест JSON өгөгдлийг SQLite өгөгдлийн санд импортлох'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            dest='file_path',
            help='JSON файлын зам (жишээ нь: data/leavehub_test_100.json)',
        )

    def handle(self, *args, **options):
        file_path = self._get_file_path(options['file_path'])
        data = self._read_json(file_path)
        self._validate_data(data)

        try:
            with transaction.atomic():
                existing_employees = self._check_existing_employees(data['Employees'])
                employee_counts = self._import_employees(
                    data['Employees'], existing_employees
                )
                self._import_leave_types(data['Leave_Types'])
                self._import_balances(data['Leave_Balance'])
                self._import_work_calendar(data['Work_Calendar'])
        except IntegrityError as error:
            raise CommandError(
                f'Өгөгдлийн сангийн хязгаарлалт зөрчигдлөө; импорт бүхэлдээ буцаагдлаа: {error}'
            ) from error

        self.stdout.write(self.style.SUCCESS(f'JSON файл амжилттай импортлогдлоо: {file_path}'))
        self.stdout.write(
            f"Ажилтан: {employee_counts['created']} шинээр, "
            f"{employee_counts['updated']} шинэчилсэн."
        )
        self.stdout.write(
            'Импортолсон мөр: '
            f"Ажилтан {len(data['Employees'])}, "
            f"амралтын үлдэгдэл {len(data['Leave_Balance'])}, "
            f"чөлөөний төрөл {len(data['Leave_Types'])}, "
            f"ажлын хуваарь {len(data['Work_Calendar'])}."
        )

    def _get_file_path(self, supplied_path):
        if supplied_path:
            path = Path(supplied_path).expanduser()
            if not path.is_absolute():
                path = Path(settings.BASE_DIR) / path
            return path

        data_path = Path(settings.BASE_DIR) / 'data' / 'leavehub_test_100.json'
        root_path = Path(settings.BASE_DIR) / 'leavehub_test_100.json'
        if data_path.is_file():
            return data_path
        if root_path.is_file():
            return root_path
        raise CommandError(
            'Тест JSON файл олдсонгүй. data/leavehub_test_100.json эсвэл '
            'төслийн root хавтсанд байрлуулах, эсвэл --file зам дамжуулна уу.'
        )

    def _read_json(self, file_path):
        try:
            with file_path.open(encoding='utf-8') as json_file:
                data = json.load(json_file)
        except FileNotFoundError as error:
            raise CommandError(f'JSON файл олдсонгүй: {file_path}') from error
        except OSError as error:
            raise CommandError(f'JSON файлыг уншиж чадсангүй: {error}') from error
        except json.JSONDecodeError as error:
            raise CommandError(
                f'JSON формат буруу байна ({error.lineno}-р мөр, '
                f'{error.colno}-р багана): {error.msg}'
            ) from error

        if not isinstance(data, dict):
            raise CommandError('JSON-ийн үндсэн бүтэц объект байх ёстой.')
        for table in TABLES:
            if table not in data:
                raise CommandError(f'JSON-д "{table}" хүснэгт алга.')
            if not isinstance(data[table], list):
                raise CommandError(f'JSON-ийн "{table}" утга жагсаалт байх ёстой.')
        return data

    def _validate_data(self, data):
        employee_ids = set()
        employee_emails = set()
        for index, row in enumerate(data['Employees'], start=1):
            context = f'Employees хүснэгтийн {index}-р мөр'
            if not isinstance(row, dict):
                raise CommandError(f'{context}: мөрийн утга объект байх ёстой.')
            for field in (
                'employee_id',
                'full_name',
                'email',
                'department',
                'position',
                'hire_date',
                'roster',
            ):
                if not isinstance(row.get(field), str) or not row[field].strip():
                    raise CommandError(f'{context}: "{field}" хоосон эсвэл буруу байна.')
            employee_id = row['employee_id'].strip().casefold()
            email = row['email'].strip().casefold()
            if employee_id in employee_ids:
                raise CommandError(f'{context}: ажилтны ID давхардсан байна: {row["employee_id"]}')
            if email in employee_emails:
                raise CommandError(f'{context}: имэйл давхардсан байна: {row["email"]}')
            employee_ids.add(employee_id)
            employee_emails.add(email)
            if not isinstance(row.get('is_active', True), bool):
                raise CommandError(f'{context}: "is_active" нь true эсвэл false байх ёстой.')

            self._validate_model(
                Employee(
                    employee_id=row['employee_id'].strip(),
                    full_name=row['full_name'].strip(),
                    email=row['email'].strip(),
                    department=row['department'].strip(),
                    position=row['position'].strip(),
                    role=row.get('role', Employee.Role.EMPLOYEE),
                    hire_date=self._parse_date(row.get('hire_date'), context, 'hire_date'),
                    roster=row['roster'].strip(),
                    work_condition=row.get(
                        'work_condition', Employee.WorkCondition.NORMAL
                    ),
                    language=row.get('language', 'mn'),
                    registration_status=row.get(
                        'registration_status',
                        Employee.RegistrationStatus.NOT_REGISTERED,
                    ),
                    is_active=row.get('is_active', True),
                ),
                context,
            )

        for index, row in enumerate(data['Employees'], start=1):
            manager_id = row.get('manager_id')
            if manager_id is not None and (
                not isinstance(manager_id, str)
                or manager_id.strip().casefold() not in employee_ids
                or manager_id.strip().casefold() == row['employee_id'].strip().casefold()
            ):
                raise CommandError(
                    f'Employees хүснэгтийн {index}-р мөр: '
                    f'удирдлагын ID буруу байна: {manager_id}'
                )

        self._validate_unique_rows(
            data['Leave_Types'], 'Leave_Types', lambda row: row.get('leave_type_id')
        )
        for index, row in enumerate(data['Leave_Types'], start=1):
            context = f'Leave_Types хүснэгтийн {index}-р мөр'
            if not isinstance(row, dict):
                raise CommandError(f'{context}: мөрийн утга объект байх ёстой.')
            for field in ('deducts_annual_balance', 'requires_hr_approval'):
                if not isinstance(row.get(field), bool):
                    raise CommandError(f'{context}: "{field}" нь true эсвэл false байх ёстой.')
            self._validate_model(
                LeaveType(
                    code=row.get('leave_type_id'),
                    name_mn=row.get('name_mn'),
                    name_en=row.get('name_en', ''),
                    payroll_code=row.get('payroll_code'),
                    deducts_annual_balance=row.get('deducts_annual_balance'),
                    requires_hr_approval=row.get('requires_hr_approval'),
                ),
                context,
            )

        balance_keys = set()
        for index, row in enumerate(data['Leave_Balance'], start=1):
            context = f'Leave_Balance хүснэгтийн {index}-р мөр'
            if not isinstance(row, dict):
                raise CommandError(f'{context}: мөрийн утга объект байх ёстой.')
            employee_id = row.get('employee_id')
            if not isinstance(employee_id, str) or employee_id.strip().casefold() not in employee_ids:
                raise CommandError(f'{context}: ажилтны ID олдсонгүй: {employee_id}')
            as_of_date = self._parse_date(row.get('as_of_date'), context, 'as_of_date')
            key = (employee_id.strip().casefold(), as_of_date)
            if key in balance_keys:
                raise CommandError(f'{context}: ажилтан, огнооны үлдэгдэл давхардсан байна.')
            balance_keys.add(key)

            entitlement = self._nonnegative_integer(row.get('entitlement_days'), context)
            used = self._nonnegative_integer(row.get('used_days'), context)
            remaining = self._nonnegative_integer(row.get('remaining_days'), context)
            if used > entitlement or remaining != entitlement - used:
                raise CommandError(
                    f'{context}: амралтын үлдэгдэл буруу байна '
                    f'(олгосон {entitlement}, ашигласан {used}, үлдсэн {remaining}).'
                )
            self._validate_model(
                LeaveBalance(
                    as_of_date=as_of_date,
                    entitlement_days=entitlement,
                    used_days=used,
                ),
                context,
                exclude=('employee',),
            )

        schedule_keys = set()
        for index, row in enumerate(data['Work_Calendar'], start=1):
            context = f'Work_Calendar хүснэгтийн {index}-р мөр'
            if not isinstance(row, dict):
                raise CommandError(f'{context}: мөрийн утга объект байх ёстой.')
            employee_id = row.get('employee_id')
            if not isinstance(employee_id, str) or employee_id.strip().casefold() not in employee_ids:
                raise CommandError(f'{context}: ажилтны ID олдсонгүй: {employee_id}')
            work_date = self._parse_date(row.get('work_date'), context, 'work_date')
            key = (employee_id.strip().casefold(), work_date)
            if key in schedule_keys:
                raise CommandError(f'{context}: ажилтны өдрийн хуваарь давхардсан байна.')
            schedule_keys.add(key)
            scheduled_hours = self._decimal(row.get('scheduled_hours'), context)
            self._validate_model(
                WorkSchedule(
                    work_date=work_date,
                    day_status=row.get('day_status'),
                    scheduled_hours=scheduled_hours,
                ),
                context,
                exclude=('employee',),
            )

    def _validate_unique_rows(self, rows, table_name, key_function):
        keys = set()
        for index, row in enumerate(rows, start=1):
            context = f'{table_name} хүснэгтийн {index}-р мөр'
            if not isinstance(row, dict):
                raise CommandError(f'{context}: мөрийн утга объект байх ёстой.')
            key = key_function(row)
            if not isinstance(key, str) or not key.strip():
                raise CommandError(f'{context}: төрөл код хоосон эсвэл буруу байна.')
            if key.casefold() in keys:
                raise CommandError(f'{context}: төрөл код давхардсан байна: {key}')
            keys.add(key.casefold())

    def _validate_model(self, instance, context, exclude=()):
        try:
            instance.full_clean(
                exclude=list(exclude),
                validate_unique=False,
                validate_constraints=False,
            )
        except ValidationError as error:
            details = '; '.join(error.messages)
            raise CommandError(f'{context}: {details}') from error

    def _parse_date(self, value, context, field):
        if not isinstance(value, str):
            raise CommandError(f'{context}: "{field}" огноо ISO текст байх ёстой.')
        try:
            return date.fromisoformat(value)
        except ValueError as error:
            raise CommandError(
                f'{context}: "{field}" огнооны утга буруу байна: {value}'
            ) from error

    def _nonnegative_integer(self, value, context):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise CommandError(f'{context}: өдөр нь тэг буюу түүнээс их бүхэл тоо байх ёстой.')
        return value

    def _decimal(self, value, context):
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise CommandError(f'{context}: төлөвлөсөн цаг тоо байх ёстой.')
        try:
            result = Decimal(str(value))
        except (InvalidOperation, ValueError) as error:
            raise CommandError(f'{context}: төлөвлөсөн цагийн утга буруу байна.') from error
        if not result.is_finite() or result < 0:
            raise CommandError(f'{context}: төлөвлөсөн цаг сөрөг эсвэл буруу байна.')
        return result

    def _check_existing_employees(self, rows):
        existing_by_id = defaultdict(list)
        existing_by_email = defaultdict(list)
        for employee in Employee.objects.all():
            existing_by_id[employee.employee_id.casefold()].append(employee)
            existing_by_email[employee.email.casefold()].append(employee)

        matched = {}
        for row in rows:
            employee_id = row['employee_id'].strip()
            email = row['email'].strip()
            matching_ids = existing_by_id[employee_id.casefold()]
            if len(matching_ids) > 1:
                raise CommandError(f'Өгөгдлийн санд ажилтны ID давхардсан байна: {employee_id}')
            matching_emails = existing_by_email[email.casefold()]
            if any(employee.employee_id.casefold() != employee_id.casefold() for employee in matching_emails):
                raise CommandError(
                    f'Имэйл өөр ажилтанд бүртгэлтэй байна: {email}'
                )
            if matching_ids:
                matched[employee_id.casefold()] = matching_ids[0]
        return matched

    def _import_employees(self, rows, existing_employees):
        employees_by_id = {}
        created = 0
        updated = 0
        for row in rows:
            employee_id = row['employee_id'].strip()
            defaults = {
                'employee_id': employee_id,
                'full_name': row['full_name'].strip(),
                'email': row['email'].strip(),
                'department': row['department'].strip(),
                'position': row['position'].strip(),
                'role': row.get('role', Employee.Role.EMPLOYEE),
                'manager': None,
                'hire_date': date.fromisoformat(row['hire_date']),
                'roster': row['roster'].strip(),
                'work_condition': row.get(
                    'work_condition', Employee.WorkCondition.NORMAL
                ),
                'language': row.get('language', 'mn'),
                'registration_status': row.get(
                    'registration_status',
                    Employee.RegistrationStatus.NOT_REGISTERED,
                ),
                'is_active': row.get('is_active', True),
            }
            existing = existing_employees.get(employee_id.casefold())
            if existing:
                employee, was_created = Employee.objects.update_or_create(
                    pk=existing.pk, defaults=defaults
                )
            else:
                employee, was_created = Employee.objects.update_or_create(
                    employee_id=employee_id, defaults=defaults
                )
            employees_by_id[employee_id.casefold()] = employee
            if was_created:
                created += 1
            else:
                updated += 1

        for row in rows:
            manager_id = row.get('manager_id')
            employee = employees_by_id[row['employee_id'].strip().casefold()]
            employee.manager = (
                employees_by_id[manager_id.strip().casefold()]
                if manager_id is not None
                else None
            )
            employee.save(update_fields=('manager',))

        return {'created': created, 'updated': updated}

    def _import_leave_types(self, rows):
        for row in rows:
            LeaveType.objects.update_or_create(
                code=row['leave_type_id'],
                defaults={
                    'name_mn': row['name_mn'],
                    'name_en': row.get('name_en', ''),
                    'payroll_code': row['payroll_code'],
                    'deducts_annual_balance': row['deducts_annual_balance'],
                    'requires_hr_approval': row['requires_hr_approval'],
                },
            )

    def _import_balances(self, rows):
        employees = {
            employee.employee_id.casefold(): employee
            for employee in Employee.objects.filter(
                employee_id__in=[row['employee_id'].strip() for row in rows]
            )
        }
        for row in rows:
            LeaveBalance.objects.update_or_create(
                employee=employees[row['employee_id'].strip().casefold()],
                as_of_date=date.fromisoformat(row['as_of_date']),
                defaults={
                    'entitlement_days': row['entitlement_days'],
                    'used_days': row['used_days'],
                },
            )

    def _import_work_calendar(self, rows):
        employees = {
            employee.employee_id.casefold(): employee
            for employee in Employee.objects.filter(
                employee_id__in={row['employee_id'].strip() for row in rows}
            )
        }
        for row in rows:
            WorkSchedule.objects.update_or_create(
                employee=employees[row['employee_id'].strip().casefold()],
                work_date=date.fromisoformat(row['work_date']),
                defaults={
                    'day_status': row['day_status'],
                    'scheduled_hours': Decimal(str(row['scheduled_hours'])),
                },
            )
