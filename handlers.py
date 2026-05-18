# handlers.py
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    KeyboardButton, ReplyKeyboardMarkup
)
from telegram.error import BadRequest
from telegram.ext import ContextTypes
from typing import Optional
from datetime import datetime
import os

from config import ALLOWED_TELEGRAM_IDS, EMPLOYEE_NAMES, ADMINS
from states import user_data, UserState, services_data
import sheets

# ===== Settings =====
PAGE_SIZE = 5

# ===== Logs functions =====
import subprocess

LOGDIR = "logs"
LOGFILE = f"{LOGDIR}/bot.log"


async def show_logs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log rotation via ./bot.sh and sending the latest archive file from logs/."""
    user_id = update.effective_user.id
    if user_id not in ADMINS:
        await update.message.reply_text("❌ You do not have permission to view logs.")
        return

    try:
        result = subprocess.run(["./bot.sh", "rotate-logs"], capture_output=True, text=True)
        stdout = (result.stdout or "").strip()
        stderr = (result.stderr or "").strip()
        if result.returncode != 0:
            await update.message.reply_text(f"Log rotation error: {stderr or stdout or 'unknown error'}")
            return
    except Exception as e:
        await update.message.reply_text(f"Error calling bot.sh rotate-logs: {e}")
        return

    try:
        if not os.path.isdir(LOGDIR):
            await update.message.reply_text("Log folder not found.")
            return
        files = sorted([f for f in os.listdir(LOGDIR) if f.startswith("bot_") and f.endswith(".log")])
        if not files:
            if os.path.exists(LOGFILE) and os.path.getsize(LOGFILE) > 0:
                with open(LOGFILE, "rb") as f:
                    await update.message.reply_document(f, filename="bot.log")
                return
            await update.message.reply_text("No logs to send yet.")
            return
        last_file = os.path.join(LOGDIR, files[-1])
        with open(last_file, "rb") as f:
            await update.message.reply_document(f, filename=os.path.basename(last_file))
    except Exception as e:
        await update.message.reply_text(f"Error sending logs: {e}")


async def clear_logs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Delete archived logs in logs/ and clear current logs/bot.log."""
    user_id = update.effective_user.id
    if user_id not in ADMINS:
        await update.message.reply_text("❌ You do not have permission to clear logs.")
        return

    try:
        removed = 0
        if os.path.isdir(LOGDIR):
            for name in os.listdir(LOGDIR):
                if name.startswith("bot_") and name.endswith(".log"):
                    try:
                        os.remove(os.path.join(LOGDIR, name))
                        removed += 1
                    except Exception:
                        pass
        os.makedirs(LOGDIR, exist_ok=True)
        open(LOGFILE, "w").close()
        await update.message.reply_text(f"🧹 Logs cleared. Archives deleted: {removed}, current log reset.")
    except Exception as e:
        await update.message.reply_text(f"Error clearing logs: {e}")


# ===== Helpers =====

def _is_done(status: str) -> bool:
    # Check for both English and Russian statuses
    return str(status or "").strip().lower() in ("done", "completed", "готово", "выполнено")


async def _safe_edit(query, text: str, **kwargs):
    try:
        await query.edit_message_text(text, **kwargs)
    except BadRequest as e:
        if "Message is not modified" in str(e):
            try:
                await query.answer("Done ✅", show_alert=False)
            except Exception:
                pass
        else:
            raise


def _build_main_keyboard(user_id: Optional[int] = None):
    keyboard = [
        [KeyboardButton("Place an Order")],
        [KeyboardButton("My Tasks"), KeyboardButton("My Earnings")]
    ]
    if user_id in ADMINS:
        keyboard.append([KeyboardButton("➕ Add Task")])
        keyboard.append([KeyboardButton("📜 Logs"), KeyboardButton("🧹 Clear Logs")])
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


def _ensure_session(update: Update):
    user_id = update.effective_user.id
    if user_id not in user_data:
        employee_name = EMPLOYEE_NAMES.get(user_id, update.effective_user.full_name)
        user_data[user_id] = {
            "state": UserState.MAIN_MENU,
            "username": employee_name,
            "order": {},
            "tmp_task": {},
            "tasks_idx_map": {},
        }
    return user_id


def _get_service_status(user_id: int, service_name: str) -> bool:
    services = user_data.get(user_id, {}).get('order', {}).get('services', [])
    return any(s['name'] == service_name for s in services)


def _get_service_qty(user_id: int, service_name: str) -> int:
    services = user_data.get(user_id, {}).get('order', {}).get('services', [])
    for s in services:
        if s['name'] == service_name:
            return s.get('qty', 1)
    return 0


def _add_or_set_service(user_id: int, svc_name: str, price: float, qty: int = 1):
    order = user_data[user_id].setdefault('order', {})
    services = order.setdefault('services', [])
    for s in services:
        if s['name'] == svc_name:
            s['qty'] = qty
            s['price'] = price
            return
    services.append({'name': svc_name, 'price': price, 'qty': qty})


def _remove_service(user_id: int, svc_name: str):
    services = user_data[user_id]['order'].get('services', [])
    user_data[user_id]['order']['services'] = [s for s in services if s['name'] != svc_name]


def _change_qty(user_id: int, svc_name: str, delta: int):
    services = user_data[user_id]['order'].get('services', [])
    for s in services:
        if s['name'] == svc_name:
            s['qty'] = max(1, s.get('qty', 1) + delta)
            return


def _norm_name_local(s: str) -> str:
    if not s:
        return ""
    import re
    s = s.strip().lower()
    s = re.sub(r"\(.*?\)", "", s)
    return " ".join(s.split())


def _name_to_user_id(name: str) -> Optional[int]:
    target = _norm_name_local(name)
    for uid, nm in EMPLOYEE_NAMES.items():
        if _norm_name_local(nm) == target:
            return uid
    return None


# ===== Commands =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = _ensure_session(update)
    if user_id not in ALLOWED_TELEGRAM_IDS:
        await update.message.reply_text("❌ Access denied.")
        return
    employee_name = user_data[user_id]['username']
    sheets.log_login(employee_name, user_id)
    await update.message.reply_text(
        f"👋 Welcome, {employee_name}!",
        reply_markup=_build_main_keyboard(user_id)
    )


# ===== Orders =====
async def start_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = _ensure_session(update)
    user_data[user_id]['state'] = UserState.ORDER_FORM
    user_data[user_id]['order'] = {}
    kb = [
        [InlineKeyboardButton("Individual", callback_data='form_physical')],
        [InlineKeyboardButton("Legal Entity", callback_data='form_legal')]
    ]
    await update.message.reply_text("Select client type:", reply_markup=InlineKeyboardMarkup(kb))


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = _ensure_session(update)
    state = user_data.get(user_id, {}).get('state')
    text = (update.message.text or "").strip()

    if state == UserState.ORDER_PROJECT_NAME:
        user_data[user_id]['order']['project_name'] = text
        user_data[user_id]['state'] = UserState.ORDER_SERVICES
        await show_services_page(update, context, page=0)
        return

    if state == UserState.ADD_TASK_TITLE:
        if not text:
            await update.message.reply_text("⚠️ Title cannot be empty. Enter title:")
            return
        user_data[user_id]['tmp_task']['title'] = text
        user_data[user_id]['state'] = UserState.ADD_TASK_DESCRIPTION
        await update.message.reply_text("✏️ Enter task *description*:", parse_mode="Markdown")
        return

    if state == UserState.ADD_TASK_DESCRIPTION:
        user_data[user_id]['tmp_task']['desc'] = text
        user_data[user_id]['state'] = UserState.ADD_TASK_DEADLINE
        await update.message.reply_text("⏰ Enter deadline (DD.MM.YYYY HH:MM):")
        return

    if state == UserState.ADD_TASK_DEADLINE:
        deadline_str = text
        try:
            datetime.strptime(deadline_str, "%d.%m.%Y %H:%M")
        except ValueError:
            await update.message.reply_text("⚠️ Invalid format. Example: 05.10.2025 18:00")
            return

        tmp = user_data[user_id].get('tmp_task', {})
        employee_name = tmp.get('employee', '')
        title = tmp.get('title', '')
        description = tmp.get('desc', '')

        # Пишем в таблицу на русском
        ok = sheets.add_task(
            employee_name=employee_name,
            title=title,
            description=description,
            deadline_str=deadline_str,
            status="Новая"
        )

        user_data[user_id]['state'] = UserState.MAIN_MENU
        user_data[user_id]['tmp_task'] = {}

        if ok:
            await update.message.reply_text("✅ Task added.", reply_markup=_build_main_keyboard(user_id))
            await _notify_new_task(context, employee_name, title, deadline_str, description)
        else:
            await update.message.reply_text("❌ Failed to add task.", reply_markup=_build_main_keyboard(user_id))
        return

    await update.message.reply_text("⚠️ I didn't understand that. Please use the menu.")


# ===== Services List =====
async def show_services_page(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int = 0):
    user_id = _ensure_session(update)
    all_ids = list(services_data.keys())
    if not all_ids:
        await update.message.reply_text("❌ Services not found. Check the 'Services' sheet.")
        return

    total_pages = (len(all_ids) - 1) // PAGE_SIZE + 1
    page = max(0, min(page, total_pages - 1))
    start = page * PAGE_SIZE
    page_ids = all_ids[start:start + PAGE_SIZE]

    form_type = user_data[user_id]['order'].get('form_type', 'Individual')
    message = f"📋 *Services (page {page + 1}/{total_pages}):*\n\n"
    keyboard = []

    for sid in page_ids:
        svc = services_data[sid]
        price = svc['price_physical'] if form_type == 'Individual' else svc['price_legal']
        selected = _get_service_status(user_id, svc['name'])
        mark = "✅" if selected else "❌"
        qty = _get_service_qty(user_id, svc['name'])
        message += f"{mark} *{svc['name']}* — {price} RUB/ea."
        if selected:
            message += f" (×{qty})"
        message += "\n"
        if selected:
            keyboard.append([InlineKeyboardButton(f"✏️ {svc['name']}", callback_data=f"manage:{sid}")])
        else:
            keyboard.append([InlineKeyboardButton(f"{svc['name']}", callback_data=f"select:{sid}")])

    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️", callback_data=f"page:{page - 1}"))
    nav.append(InlineKeyboardButton("🛒 Cart", callback_data="show_cart"))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton("➡️", callback_data=f"page:{page + 1}"))
    keyboard.append(nav)

    keyboard.append([
        InlineKeyboardButton("🔄 Reset", callback_data="reset_services"),
        InlineKeyboardButton("✅ Finish", callback_data="finish_services")
    ])

    reply = InlineKeyboardMarkup(keyboard)
    if update.callback_query:
        await update.callback_query.edit_message_text(message, reply_markup=reply, parse_mode="Markdown")
    else:
        await update.message.reply_text(message, reply_markup=reply, parse_mode="Markdown")


# ===== Callback =====
async def handle_callback_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = _ensure_session(update)
    await query.answer()
    data = query.data

    if data.startswith("form_"):
        form_type = 'Individual' if data == 'form_physical' else 'Legal Entity'
        user_data[user_id]['order']['form_type'] = form_type
        user_data[user_id]['state'] = UserState.ORDER_PROJECT_NAME
        await query.edit_message_text(
            f"Selected type: *{form_type}*\n\nEnter project name:",
            parse_mode="Markdown"
        )
        return

    if data.startswith("task_emp:"):
        target_id = int(data.split(":")[1])
        employee_name = EMPLOYEE_NAMES.get(target_id, f"ID {target_id}")
        user_data[user_id]['tmp_task']['employee'] = employee_name
        user_data[user_id]['state'] = UserState.ADD_TASK_TITLE
        await query.edit_message_text(
            f"📝 Enter task *title* for {employee_name}:",
            parse_mode="Markdown"
        )
        return

    if data.startswith("page:"):
        await show_services_page(update, context, int(data.split(":")[1]))
        return

    if data.startswith("select:"):
        sid = data.split(":")[1]
        svc = services_data[sid]
        price = svc['price_physical'] if user_data[user_id]['order']['form_type'] == 'Individual' else svc[
            'price_legal']
        _add_or_set_service(user_id, svc['name'], price, 1)
        await show_manage_qty_ui(update, context, sid)
        return

    if data.startswith("manage:"):
        await show_manage_qty_ui(update, context, data.split(":")[1])
        return

    if data.startswith("qty_inc:") or data.startswith("qty_dec:") or data.startswith("qty_set:"):
        sid = data.split(":")[1]
        svc = services_data[sid]
        if data.startswith("qty_inc:"):
            _change_qty(user_id, svc['name'], 1)
        elif data.startswith("qty_dec:"):
            _change_qty(user_id, svc['name'], -1)
        else:
            _remove_service(user_id, svc['name'])
        await show_manage_qty_ui(update, context, sid)
        return

    if data == "show_cart":
        await show_cart(update, context)
        return

    if data == "reset_services":
        user_data[user_id]['order']['services'] = []
        await show_services_page(update, context, 0)
        return

    if data == "finish_services":
        await show_order_confirmation(update, context)
        return

    if data == "confirm_order":
        order = user_data[user_id]['order']
        username = user_data[user_id].get('username', '')
        sheets.copy_template_and_fill_data(username, order)
        user_data[user_id]['order']['services'] = []
        await query.edit_message_text("✅ Order saved! Returning to menu.")
        user_data[user_id]['state'] = UserState.MAIN_MENU
        await query._bot.send_message(
            chat_id=user_id,
            text="Returning to menu.",
            reply_markup=_build_main_keyboard(user_id)
        )
        return

    if data == "cancel_order":
        user_data[user_id]['order']['services'] = []
        await query.edit_message_text("❌ Order cancelled.")
        return

    if data.startswith("tasks_filter:"):
        _, mode = data.split(":", 1)
        if mode not in ("active", "done"):
            mode = "active"
        await _render_tasks(update, context, mode=mode)
        return

    if data.startswith("task_done:"):
        try:
            idx = int(data.split(":")[1])
        except Exception:
            await query.answer("Task index error")
            return

        mapping = user_data.get(user_id, {}).get('tasks_idx_map', {})
        item = mapping.get(idx)
        if not item:
            await query.answer("Task not found")
            return

        employee_name = user_data[user_id]['username']
        # Пишем в таблицу на русском
        ok = sheets.set_task_status(
            employee_name=employee_name,
            title=item['title'],
            deadline_str=item['deadline'],
            new_status="Готово"
        )

        if ok:
            await _safe_edit(query, "✅ Task marked as done.", reply_markup=None)
            await _render_tasks(update, context, mode="active")
        else:
            await _safe_edit(query, "❌ Failed to update status in the sheet.", reply_markup=None)
        return


# ===== UI: Quantity =====
async def show_manage_qty_ui(update: Update, context: ContextTypes.DEFAULT_TYPE, sid: str):
    user_id = _ensure_session(update)
    svc = services_data[sid]
    qty = _get_service_qty(user_id, svc['name'])
    if qty == 0:
        qty = 1
        price = svc['price_physical'] if user_data[user_id]['order']['form_type'] == 'Individual' else svc[
            'price_legal']
        _add_or_set_service(user_id, svc['name'], price, qty)

    form_type = user_data[user_id]['order']['form_type']
    price = svc['price_physical'] if form_type == 'Individual' else svc['price_legal']
    message = f"*{svc['name']}* — {price} RUB/ea.\n\nQuantity: *{qty}*"

    kb = [
        [InlineKeyboardButton("➖", callback_data=f"qty_dec:{sid}"),
         InlineKeyboardButton(str(qty), callback_data="noop"),
         InlineKeyboardButton("➕", callback_data=f"qty_inc:{sid}")],
        [InlineKeyboardButton("✅ Done", callback_data="page:0"),
         InlineKeyboardButton("❌ Remove", callback_data=f"qty_set:{sid}")],
        [InlineKeyboardButton("🛒 Cart", callback_data="show_cart")]
    ]
    reply = InlineKeyboardMarkup(kb)
    if update.callback_query:
        await update.callback_query.edit_message_text(message, reply_markup=reply, parse_mode="Markdown")
    else:
        await update.message.reply_text(message, reply_markup=reply, parse_mode="Markdown")


# ===== Cart =====
async def show_cart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = _ensure_session(update)
    services = user_data[user_id]['order'].get('services', [])
    if not services:
        await update.callback_query.edit_message_text("🛒 Cart is empty.")
        return
    msg = "🛒 *Cart:*\n\n"
    total = 0
    for i, s in enumerate(services, 1):
        total += s['price'] * s['qty']
        msg += f"{i}. {s['name']} × {s['qty']} = {s['price'] * s['qty']} RUB\n"
    msg += f"\n💵 *Total:* {total} RUB"
    kb = [[InlineKeyboardButton("✅ Confirm order", callback_data="confirm_order")],
          [InlineKeyboardButton("⬅️ Back", callback_data="page:0")]]
    await update.callback_query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")


# ===== Confirmation =====
async def show_order_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = _ensure_session(update)
    order = user_data[user_id]['order']
    services = order.get('services', [])
    if not services:
        await update.callback_query.edit_message_text("❌ No services selected.")
        return
    msg = f"📦 *Order Confirmation*\n\n"
    msg += f"Project: {order.get('project_name', '')}\nType: {order.get('form_type', '')}\n\n"
    total = sum(s['price'] * s['qty'] for s in services)
    for i, s in enumerate(services, 1):
        msg += f"{i}. {s['name']} × {s['qty']} = {s['price'] * s['qty']} RUB\n"
    msg += f"\n💵 *Total:* {total} RUB"
    kb = [[InlineKeyboardButton("✅ Confirm", callback_data="confirm_order")],
          [InlineKeyboardButton("❌ Cancel", callback_data="cancel_order")]]
    await update.callback_query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")


# ===== My Tasks / Earnings =====
async def _render_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE, mode: str = "active"):
    user_id = _ensure_session(update)
    employee_name = EMPLOYEE_NAMES.get(user_id, update.effective_user.full_name)
    tasks = sheets.load_tasks(employee_name)

    if mode == "active":
        tasks = [t for t in tasks if not _is_done(t.get("status"))]
        title = "📋 *Active Tasks*"
    else:
        tasks = [t for t in tasks if _is_done(t.get("status"))]
        title = "📑 *Completed Tasks*"

    if not tasks:
        empty_text = "✅ No active tasks" if mode == "active" else "No completed tasks yet"
        text = f"{title}\n\n{empty_text}"
        kb = [
            [InlineKeyboardButton("Active", callback_data="tasks_filter:active"),
             InlineKeyboardButton("Completed", callback_data="tasks_filter:done")]
        ]
        reply = InlineKeyboardMarkup(kb)
        if update.callback_query:
            await _safe_edit(update.callback_query, text, parse_mode="Markdown", reply_markup=reply)
        else:
            await update.message.reply_text(text, parse_mode="Markdown", reply_markup=reply)
        return

    user_data[user_id]['tasks_idx_map'] = {}
    lines = [title, ""]
    keyboard_rows = []
    idx_btn = 0

    for i, t in enumerate(tasks, 1):
        title_t = t.get("title") or t.get("desc") or "No title"
        desc = (t.get("desc") or "").strip()
        if desc:
            short = desc.replace("\n", " ")
            if len(short) > 80:
                short = short[:80].rstrip() + "…"
        else:
            short = ""

        dl_raw = t.get("deadline") or ""
        try:
            dt = datetime.strptime(dl_raw, "%d.%m.%Y %H:%M")
            dl_text = dt.strftime("%d.%m.%Y %H:%M")
        except ValueError:
            dl_text = "not specified"

        # В таблице статус на русском, но мы можем его перевести для интерфейса бота
        raw_status = (t.get("status") or "—").strip()
        display_status = "Done" if raw_status.lower() in ["готово", "done", "выполнено"] else "New"

        lines.append(f"{i}. *{title_t}* — deadline: _{dl_text}_ — status: *{display_status}*")
        if short:
            lines.append(f"   {short}")

        if mode == "active":
            idx_btn += 1
            user_data[user_id]['tasks_idx_map'][idx_btn] = {"title": title_t, "deadline": dl_raw}
            keyboard_rows.append([InlineKeyboardButton(f"✅ Done — {title_t}", callback_data=f"task_done:{idx_btn}")])

    keyboard_rows.append(
        [InlineKeyboardButton("Active", callback_data="tasks_filter:active"),
         InlineKeyboardButton("Completed", callback_data="tasks_filter:done")]
    )

    text = "\n".join(lines)
    reply = InlineKeyboardMarkup(keyboard_rows)

    if update.callback_query:
        await _safe_edit(update.callback_query, text, parse_mode="Markdown", reply_markup=reply)
    else:
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=reply)


async def my_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _render_tasks(update, context, mode="active")


async def my_earnings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = _ensure_session(update)
    employee_name = user_data[user_id]['username']
    data = sheets.load_earnings(employee_name)
    if not data:
        await update.message.reply_text("💰 Earnings data not found.")
        return

    gross = data.get("gross", 0)
    tax = data.get("tax", 0)
    net = data.get("net", 0)
    text = (
        "💰 *My Earnings:*\n\n"
        f"Gross Salary: *{gross}*\n"
        f"Tax: *{tax}*\n"
        f"Net Salary: *{net}*"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# ===== Add Task Wizard (Admins) =====
async def start_add_task(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = _ensure_session(update)
    if user_id not in ADMINS:
        await update.message.reply_text("❌ You do not have permission to add tasks.")
        return

    user_data[user_id]['state'] = UserState.ADD_TASK_SELECT_EMPLOYEE
    user_data[user_id]['tmp_task'] = {}

    kb = [[InlineKeyboardButton(name, callback_data=f"task_emp:{uid}")] for uid, name in EMPLOYEE_NAMES.items()]
    await update.message.reply_text("👤 Select an employee for the new task:", reply_markup=InlineKeyboardMarkup(kb))


async def _notify_new_task(context: ContextTypes.DEFAULT_TYPE, employee_name: str, title: str, deadline: str,
                           desc: str):
    target_id = _name_to_user_id(employee_name)
    if not target_id:
        return
    text = (
        f"🆕 *You have been assigned a new task!*\n\n"
        f"*{title}*\n"
        f"{desc}\n\n"
        f"⏰ Deadline: {deadline}"
    )
    try:
        await context.bot.send_message(chat_id=target_id, text=text, parse_mode="Markdown")
    except Exception as e:
        print("Notification error:", e)