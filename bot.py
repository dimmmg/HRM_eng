# bot.py
import logging
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)

from config import BOT_TOKEN
import handlers
import sheets

logging.basicConfig(
    format="%(asctime)s %(levelname)s:%(name)s: %(message)s",
    level=logging.INFO
)

async def log_error(update, context):
    logging.exception("Unhandled error", exc_info=context.error)

def main():
    # Preload services (once)
    sheets.load_services_from_sheet()

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_error_handler(log_error)

    # Commands
    app.add_handler(CommandHandler("start", handlers.start))

    # Text menu buttons
    app.add_handler(MessageHandler(filters.Regex(r"^(Place an Order)$"), handlers.start_order))
    app.add_handler(MessageHandler(filters.Regex(r"^(My Tasks)$"), handlers.my_tasks))
    app.add_handler(MessageHandler(filters.Regex(r"^(My Earnings)$"), handlers.my_earnings))
    app.add_handler(MessageHandler(filters.Regex(r"^(➕ Add Task)$"), handlers.start_add_task))
    app.add_handler(MessageHandler(filters.Regex(r"^(📜 Logs)$"), handlers.show_logs))
    app.add_handler(MessageHandler(filters.Regex(r"^(🧹 Clear Logs)$"), handlers.clear_logs))

    # CallbackQuery - by patterns
    app.add_handler(CallbackQueryHandler(handlers.handle_callback_query, pattern=r"^task_emp:\d+$"))
    app.add_handler(CallbackQueryHandler(handlers.handle_callback_query, pattern=r"^page:\d+$"))
    app.add_handler(CallbackQueryHandler(handlers.handle_callback_query, pattern=r"^form_(physical|legal)$"))
    app.add_handler(CallbackQueryHandler(handlers.handle_callback_query, pattern=r"^(select|manage|qty_inc|qty_dec|qty_set):"))
    app.add_handler(CallbackQueryHandler(handlers.handle_callback_query, pattern=r"^(show_cart|reset_services|finish_services|confirm_order|cancel_order)$"))
    app.add_handler(CallbackQueryHandler(handlers.handle_callback_query, pattern=r"^task_done:\d+$"))
    app.add_handler(CallbackQueryHandler(handlers.handle_callback_query, pattern=r"^tasks_filter:(active|done)$"))

    # fallback for other callbacks
    app.add_handler(CallbackQueryHandler(handlers.handle_callback_query))

    # Text (entering project name, add task wizard)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.handle_text))

    print("Bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()