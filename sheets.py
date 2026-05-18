# sheets.py
from datetime import datetime
from typing import Dict, List
import re

import gspread
from google.oauth2.service_account import Credentials

from config import SERVICE_ACCOUNT_FILE, SPREADSHEET_ID
from states import services_data

SCOPES = ['https://www.googleapis.com/auth/spreadsheets']

# Названия листов оставляем на русском
SERVICES_SHEET = "Услуги"
TEMPLATE_SHEET = "ШАБЛОН фин.проект"
LOGS_SHEET = "Логи"
TASKS_SHEET = "Задачи"
EARNINGS_SHEET = "Заработок"

def _get_client():
    creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE, scopes=SCOPES)
    return gspread.authorize(creds)

def _open_spreadsheet():
    return _get_client().open_by_key(SPREADSHEET_ID)

def _open_sheet(title: str):
    ss = _open_spreadsheet()
    try:
        return ss.worksheet(title)
    except gspread.WorksheetNotFound:
        # Создаем лист с русскими заголовками
        ws = ss.add_worksheet(title=title, rows=1000, cols=20)
        if title == LOGS_SHEET:
            ws.append_row(["Сотрудник", "UserID", "Время", "Действие"])
        elif title == TASKS_SHEET:
            ws.append_row(["Сотрудник", "Название", "Описание", "Дедлайн", "Статус"])
        elif title == EARNINGS_SHEET:
            ws.append_row(["Сотрудник", "Сумма до вычета налога", "Налог", "Чистая зарплата"])
        return ws

# ---------- Normalization utilities ----------
def _norm_name(s: str) -> str:
    if not s:
        return ""
    s = s.strip().lower()
    s = re.sub(r"\(.*?\)", "", s)  # remove text in brackets: (Admin)
    return " ".join(s.split())

# ---------- Logs ----------
def log_login(employee_name: str, user_id: int):
    try:
        ws = _open_sheet(LOGS_SHEET)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ws.append_row([employee_name, str(user_id), now, "Login"])
    except Exception as e:
        print("Error in log_login:", e)

# ---------- Services ----------
def load_services_from_sheet():
    """Читает русские колонки из листа 'Услуги'"""
    try:
        ws = _open_sheet(SERVICES_SHEET)
        rows = ws.get_all_records()
        services_data.clear()
        for i, r in enumerate(rows):
            services_data[str(i)] = {
                "name": r.get("Название", f"Service {i}") or f"Service {i}",
                "price_physical": r.get("Цена_Физ", 0) or 0,
                "price_legal": r.get("Цена_Юр", 0) or 0,
            }
    except Exception as e:
        print("Error in load_services_from_sheet:", e)

# ---------- Order -> Create sheet from template ----------
def copy_template_and_fill_data(username: str, order: dict):
    try:
        ss = _open_spreadsheet()
        try:
            template = ss.worksheet(TEMPLATE_SHEET)
        except gspread.WorksheetNotFound:
            print(f"Template sheet not found: {TEMPLATE_SHEET}")
            return

        project_name = order.get("project_name", "Project").strip() or "Project"
        safe_title = "".join(c for c in project_name if c.isalnum() or c in " -_").strip()
        if len(safe_title) > 30:
            safe_title = safe_title[:30]

        new_ws = template.duplicate(insert_sheet_index=0)
        new_ws.update_title(safe_title)

        new_ws.update("A1:B1", [[project_name, order.get("form_type", "")]])

        services = order.get("services", []) or []
        if services:
            start_row = 5
            names = [[s["name"]] for s in services]
            qtys  = [[int(s.get("qty", 1))] for s in services]
            end_row = start_row + len(services) - 1
            new_ws.update(f"A{start_row}:A{end_row}", names)
            new_ws.update(f"C{start_row}:C{end_row}", qtys)

        print(f"Template created: {safe_title}")
    except Exception as e:
        print("Error in copy_template_and_fill_data:", e)

# ---------- Tasks ----------
def add_task(employee_name: str, title: str, description: str, deadline_str: str, status: str = "Новая") -> bool:
    try:
        ws = _open_sheet(TASKS_SHEET)
        ws.append_row([employee_name, title, description, deadline_str, status])
        return True
    except Exception as e:
        print("Error in add_task:", e)
        return False

def load_tasks(employee_name: str) -> List[Dict]:
    try:
        ws = _open_sheet(TASKS_SHEET)
        rows = ws.get_all_records()
        want = _norm_name(employee_name)
        tasks: List[Dict] = []
        for r in rows:
            emp = r.get("Сотрудник", "")
            if _norm_name(emp) != want:
                continue
            tasks.append({
                "employee": emp,
                "title": r.get("Название", "") or "",
                "desc": r.get("Описание", "") or "",
                "deadline": r.get("Дедлайн", "") or "",
                "status": r.get("Статус", "") or "",
            })

        def _key(t):
            dl = t.get("deadline", "")
            try:
                dt = datetime.strptime(dl, "%d.%m.%Y %H:%M")
                return (0, dt)
            except Exception:
                return (1, None)

        tasks.sort(key=_key)
        return tasks
    except Exception as e:
        print("Error in load_tasks:", e)
        return []

def set_task_status(employee_name: str, title: str, deadline_str: str, new_status: str = "Готово") -> bool:
    try:
        ws = _open_sheet(TASKS_SHEET)
        rows = ws.get_all_records()

        header = ws.row_values(1)
        try:
            status_col = header.index("Статус") + 1
        except ValueError:
            return False

        target_row = None
        for i, r in enumerate(rows, start=2):
            if str(r.get("Сотрудник", "")).strip() == str(employee_name).strip() \
               and str(r.get("Название", "")).strip() == str(title).strip() \
               and str(r.get("Дедлайн", "")).strip() == str(deadline_str).strip():
                target_row = i
                break

        if not target_row:
            return False

        ws.update_cell(target_row, status_col, new_status)
        return True
    except Exception as e:
        print("Error in set_task_status:", e)
        return False

# ---------- Earnings ----------
def load_earnings(employee_name: str) -> Dict:
    try:
        ws = _open_sheet(EARNINGS_SHEET)
        rows = ws.get_all_records()
        want = _norm_name(employee_name)
        for r in rows:
            emp = r.get("Сотрудник", "")
            if _norm_name(emp) != want:
                continue
            return {
                "gross": r.get("Сумма до вычета налога", 0),
                "tax": r.get("Налог", 0),
                "net": r.get("Чистая зарплата", 0),
            }
        return {}
    except Exception as e:
        print("Error in load_earnings:", e)
        return {}