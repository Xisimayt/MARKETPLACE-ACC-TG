#!/bin/bash

# Скрипт автоматической установки бота на сервер
# Использование: bash deploy.sh

set -e

echo "=========================================="
echo "  Telegram Bot - Автоматическая установка"
echo "=========================================="
echo ""

# Проверка прав root
if [ "$EUID" -ne 0 ]; then 
    echo "⚠️  Запустите скрипт с правами root: sudo bash deploy.sh"
    exit 1
fi

# Обновление системы
echo "📦 Обновление системы..."
apt update && apt upgrade -y

# Установка Docker
if ! command -v docker &> /dev/null; then
    echo "🐳 Установка Docker..."
    curl -fsSL https://get.docker.com -o get-docker.sh
    sh get-docker.sh
    rm get-docker.sh
else
    echo "✅ Docker уже установлен"
fi

# Установка Docker Compose
if ! command -v docker compose &> /dev/null; then
    echo "🐳 Установка Docker Compose..."
    apt install docker-compose-plugin -y
else
    echo "✅ Docker Compose уже установлен"
fi

# Проверка версий
echo ""
echo "📋 Версии:"
docker --version
docker compose version
echo ""

# Создание директории проекта
PROJECT_DIR="/opt/telegram-bot"
if [ ! -d "$PROJECT_DIR" ]; then
    echo "📁 Создание директории проекта..."
    mkdir -p $PROJECT_DIR
    echo "✅ Директория создана: $PROJECT_DIR"
    echo ""
    echo "⚠️  ВАЖНО: Загрузите файлы проекта в $PROJECT_DIR"
    echo "   Используйте: scp, git clone или sftp"
    echo ""
    read -p "Нажмите Enter после загрузки файлов..."
fi

cd $PROJECT_DIR

# Проверка наличия .env
if [ ! -f ".env" ]; then
    echo "⚠️  Файл .env не найден!"
    echo ""
    echo "Создайте .env файл с настройками."
    echo "Смотрите пример в DEPLOY.md"
    echo ""
    read -p "Создать шаблон .env? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        cat > .env << 'EOF'
# Telegram Bot
BOT_TOKEN=ваш_токен_от_BotFather
BOT_USERNAME=ваш_бот_username

# Database
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_DB=account_bot
POSTGRES_USER=postgres
POSTGRES_PASSWORD=измените_этот_пароль

# Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0

# Security
ENCRYPTION_KEY=сгенерируйте_ключ_32_символа

# Admin
ADMIN_IDS=ваш_telegram_id

# Payment Settings
PAYMENT_TIMEOUT_HOURS=6
REMINDER_INTERVAL_MINUTES=60
COMMISSION_PERCENT=2.0

# Escrow
ADMIN_PAYMENT_CARD=
ADMIN_PAYMENT_USDT=
ADMIN_PAYMENT_YUMONEY=

# Boost
BOOST_PRICE=50.0

# Logging
LOG_LEVEL=INFO
LOG_FILE=./logs/bot.log
EOF
        echo "✅ Шаблон .env создан"
        echo "⚠️  ОБЯЗАТЕЛЬНО отредактируйте .env перед запуском!"
        echo ""
        read -p "Нажмите Enter для редактирования .env..."
        nano .env
    else
        echo "❌ Создайте .env файл вручную и запустите скрипт снова"
        exit 1
    fi
fi

# Проверка обязательных полей в .env
echo "🔍 Проверка .env файла..."
source .env

if [ -z "$BOT_TOKEN" ] || [ "$BOT_TOKEN" == "ваш_токен_от_BotFather" ]; then
    echo "❌ ОШИБКА: BOT_TOKEN не установлен в .env!"
    exit 1
fi

if [ -z "$ENCRYPTION_KEY" ] || [ "$ENCRYPTION_KEY" == "сгенерируйте_ключ_32_символа" ]; then
    echo "❌ ОШИБКА: ENCRYPTION_KEY не установлен в .env!"
    echo "   Сгенерируйте: python3 -c \"import secrets; print(secrets.token_urlsafe(32))\""
    exit 1
fi

if [ -z "$ADMIN_IDS" ] || [ "$ADMIN_IDS" == "ваш_telegram_id" ]; then
    echo "❌ ОШИБКА: ADMIN_IDS не установлен в .env!"
    exit 1
fi

echo "✅ .env файл проверен"

# Установка прав на .env
chmod 600 .env

# Запуск бота
echo ""
echo "🚀 Запуск бота..."
docker compose down 2>/dev/null || true
docker compose build --no-cache bot
docker compose up -d

# Ожидание запуска
echo "⏳ Ожидание запуска сервисов..."
sleep 10

# Проверка статуса
echo ""
echo "📊 Статус сервисов:"
docker compose ps

# Просмотр логов
echo ""
echo "📋 Последние логи бота:"
docker compose logs --tail=20 bot

echo ""
echo "=========================================="
echo "  ✅ Установка завершена!"
echo "=========================================="
echo ""
echo "Полезные команды:"
echo "  Просмотр логов:    docker compose logs -f bot"
echo "  Остановка:         docker compose down"
echo "  Перезапуск:        docker compose restart bot"
echo "  Статус:            docker compose ps"
echo ""
echo "Проверьте работу бота в Telegram!"
echo ""

