#!/bin/bash
# Скрипт управления Telegram-ботом через systemd

SERVICE_NAME=bot

case "$1" in
    start)
        echo "🚀 Запускаю бота..."
        systemctl start $SERVICE_NAME
        ;;
    stop)
        echo "🛑 Останавливаю бота..."
        systemctl stop $SERVICE_NAME
        ;;
    restart)
        echo "🔄 Перезапускаю бота..."
        systemctl restart $SERVICE_NAME
        ;;
    status)
        systemctl status $SERVICE_NAME
        ;;
    enable)
        echo "✅ Включаю автозапуск..."
        systemctl enable $SERVICE_NAME
        ;;
    disable)
        echo "❌ Выключаю автозапуск..."
        systemctl disable $SERVICE_NAME
        ;;
    *)
        echo "Использование: $0 {start|stop|restart|status|enable|disable}"
        exit 1
        ;;
esac
