"""LeaveHub MN — 100 зохиомол ажилтны өгөгдөл (Python 3, нэмэлт сангүй).
Жинхэнэ хүний мэдээлэл биш. example.com хаягууд руу имэйл илгээж болохгүй.
Ажиллуулах: python generate_test_data.py
Гаралт: leavehub_test_100.json (энэ файлтай нэг хавтсанд).
"""
import json
import random
from datetime import date, timedelta
from pathlib import Path
from collections import Counter

def build_data():
    rng = random.Random(42)
    as_of = date(2027, 1, 4)
    departments = [
        ("Уул ашиглалт", 30, ["Өөрөө буулгагчийн оператор", "Экскаваторын оператор", "Уулын мастер", "Диспетчер"]),
        ("Техник засвар", 28, ["Хөдөлгөөнт механик", "Гинжит механик", "Авто цахилгаанчин", "Гагнуурчин"]),
        ("Баяжуулах үйлдвэр", 22, ["Үйлдвэрийн оператор", "Бутлуурын оператор", "Үйлдвэрийн инженер"]),
        ("Хүний нөөц", 8, ["Хүний нөөцийн ажилтан", "Сургалтын зохицуулагч"]),
        ("Санхүү", 6, ["Нягтлан бодогч", "Цалингийн нягтлан"]),
        ("Захиргаа", 6, ["Захиргааны ажилтан", "Мэдээллийн технологийн ажилтан"]),
    ]
    surnames = ["Бат", "Дорж", "Ган", "Оргил", "Энх", "Баяр", "Төмөр", "Сүх", "Наран", "Мөнх", "Болд", "Цогт"]
    names = ["Тэмүүлэн", "Билгүүн", "Номин", "Ананд", "Уянга", "Гэрэл", "Марал", "Төгөлдөр", "Амар", "Саруул", "Эрдэнэ", "Хишиг", "Оюун", "Дөлгөөн", "Золбоо"]
    international = {9:("Wei Chen","zh"), 18:("Ming Li","zh"), 34:("Rizky Pratama","id"), 41:("Dewi Putri","id"), 64:("Alex Morgan","en"), 72:("Jamie Taylor","en")}
    staff = []
    balance = []
    calendar = []
    start_index = 1
    for department, size, positions in departments:
        manager = f"EMP{start_index:03d}"
        for index in range(start_index, start_index + size):
            eid = f"EMP{index:03d}"
            name, lang = international.get(index, (f"{rng.choice(surnames)} {rng.choice(names)}", "mn"))
            field = department in {"Уул ашиглалт", "Техник засвар", "Баяжуулах үйлдвэр"}
            roster = rng.choice(["14/14-A", "14/14-B", "14/14-C", "14/14-D"]) if field else "5/2"
            if index == 95:
                role, position, mid = "ADMIN", "Захиргааны менежер", None
            elif index == start_index:
                role, position, mid = "MANAGER", f"{department}ын менежер", "EMP095"
                # Хэлтсийн нэрийг зөв залгана.
                position = f"{department} - менежер"
            elif department == "Хүний нөөц" and index in (82, 83):
                role, position, mid = "HR", "Хүний нөөцийн ажилтан", manager
            elif department == "Санхүү" and index in (90, 91):
                role, position, mid = "PAYROLL", "Цалингийн нягтлан", manager
            else:
                role, position, mid = "EMPLOYEE", rng.choice(positions), manager

            # Зохиомол ажилд орсон огноо, үлдэгдэл. Хуулийн тооцоо биш.
            recent = index in (11, 24, 38, 55, 67, 76, 87, 98)
            hired = as_of - timedelta(days=rng.randint(30, 150) if recent else rng.randint(190, 4200))
            entitlement = 0 if recent else rng.choice([15, 15, 18, 20, 23])
            used = rng.randint(0, entitlement)
            staff.append({
                "employee_id": eid,
                "full_name": name,
                "email": f"employee{index:03d}@example.com",
                "department": department,
                "position": position,
                "role": role,
                "manager_id": mid,
                "hire_date": hired.isoformat(),
                "roster": roster,
                "work_condition": "REVIEW_REQUIRED" if field else "NORMAL",
                "language": lang,
                "registration_status": "NOT_REGISTERED",
                "is_active": True,
            })
            balance.append({
                "employee_id": eid,
                "as_of_date": as_of.isoformat(),
                "entitlement_days": entitlement,
                "used_days": used,
                "remaining_days": entitlement - used,
                "source": "SYNTHETIC",
            })
            for d in range(28):
                day = as_of + timedelta(days=d)
                # Ээлжүүдийн зохиомол хуваарь, үйлдвэрлэлийн батлагдсан календарь биш.
                offsets = {"14/14-A": 0, "14/14-B": 14, "14/14-C": 7, "14/14-D": 21}
                working = (day.weekday() < 5) if roster == "5/2" else ((d + offsets[roster]) % 28 < 14)
                calendar.append({
                    "employee_id": eid,
                    "work_date": day.isoformat(),
                    "day_status": "WORK" if working else "REST",
                    "scheduled_hours": (8 if roster == "5/2" else 12) if working else 0,
                })
        start_index += size

    types = [
        {"leave_type_id": "ANNUAL", "name_mn": "Ээлжийн амралт", "name_en": "Annual leave", "payroll_code": "ANNUAL", "deducts_annual_balance": True, "requires_hr_approval": True},
        {"leave_type_id": "PAID", "name_mn": "Цалинтай хувийн чөлөө", "name_en": "Paid personal leave", "payroll_code": "PAID", "deducts_annual_balance": False, "requires_hr_approval": True},
        {"leave_type_id": "UNPAID", "name_mn": "Цалингүй хувийн чөлөө", "name_en": "Unpaid personal leave", "payroll_code": "UNPAID", "deducts_annual_balance": False, "requires_hr_approval": True},
    ]
    ids = {row["employee_id"] for row in staff}
    assert len(staff) == len(ids) == 100
    assert len({row["email"] for row in staff}) == 100
    assert all(row["manager_id"] is None or (row["manager_id"] in ids and row["manager_id"] != row["employee_id"]) for row in staff)
    assert all(row["remaining_days"] == row["entitlement_days"] - row["used_days"] >= 0 for row in balance)
    assert len(calendar) == len({(row["employee_id"], row["work_date"]) for row in calendar}) == 2800
    assert Counter(row["employee_id"] for row in calendar) == Counter({eid: 28 for eid in ids})
    return {"Employees": staff, "Leave_Balance": balance, "Leave_Types": types, "Work_Calendar": calendar}

if __name__ == "__main__":
    data = build_data()
    output = Path(__file__).with_name("leavehub_test_100.json")
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Туршилтын өгөгдөл үүслээ:", output)
    for table, rows in data.items():
        print(f"{table}: {len(rows)} мөр")
