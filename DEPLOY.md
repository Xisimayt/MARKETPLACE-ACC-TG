# 🚀 Инструкция по развертыванию на хостинге

## 📋 Требования

- **VPS/Сервер** с Ubuntu 20.04+ или Debian 11+ (или любой Linux)
- **Минимум 2GB RAM**, 2 CPU, 20GB диска
- **Доступ по SSH**
- **Доменное имя** (опционально, для удобства)

---

## 🎯 Варианты хостинга

### Рекомендуемые:
- **Hetzner Cloud** (€4-6/мес) - дешево и быстро
- **DigitalOcean** ($6/мес) - просто и надежно
- **Vultr** ($6/мес) - хорошая производительность
- **Timeweb Cloud** (от 300₽/мес) - российский хостинг
- **Selectel** (от 200₽/мес) - российский хостинг

---

## 📦 Шаг 1: Подключение к серверу

```bash
ssh root@ваш_ip_адрес
# или
ssh username@ваш_ip_адрес
```

---

## 🔧 Шаг 2: Установка Docker и Docker Compose

### Ubuntu/Debian:

```bash
# Обновление системы
apt update && apt upgrade -y

# Установка Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# Установка Docker Compose
apt install docker-compose-plugin -y

# Проверка установки
docker --version
docker compose version
```

---

## 📁 Шаг 3: Загрузка проекта на сервер

### Вариант A: Через Git (если есть репозиторий)

```bash
# Установка Git
apt install git -y

# Клонирование проекта
cd /opt
git clone https://ваш_репозиторий.git telegram-bot
cd telegram-bot
```

### Вариант B: Через SCP (с локального компьютера)

**Windows (PowerShell):**
```powershell
scp -r "C:\Users\Xisimayt\Desktop\Tg bot sell buy" root@ваш_ip:/opt/telegram-bot
```

**Linux/Mac:**
```bash
scp -r /путь/к/проекту root@ваш_ip:/opt/telegram-bot
```

**Затем на сервере:**
```bash
cd /opt/telegram-bot
```

### Вариант C: Через WinSCP/SFTP клиент

1. Скачайте **WinSCP** (Windows) или **FileZilla**
2. Подключитесь к серверу
3. Загрузите всю папку проекта в `/opt/telegram-bot`

---

## ⚙️ Шаг 4: Настройка .env файла

```bash
cd /opt/telegram-bot
nano .env
```

**Создайте/отредактируйте .env файл:**

```env
# Telegram Bot
BOT_TOKEN=ваш_токен_от_BotFather
BOT_USERNAME=ваш_бот_username

# Database (для Docker используйте имена сервисов!)
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_DB=account_bot
POSTGRES_USER=postgres
POSTGRES_PASSWORD=придумайте_сложный_пароль

# Redis (для Docker используйте имя сервиса!)
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0

# Security
ENCRYPTION_KEY=сгенерируйте_ключ_32_символа

# Admin
ADMIN_IDS=ваш_telegram_id,id_второго_админа

# Payment Settings
PAYMENT_TIMEOUT_HOURS=6
REMINDER_INTERVAL_MINUTES=60
COMMISSION_PERCENT=2.0

# Escrow (реквизиты для приема платежей)
ADMIN_PAYMENT_CARD=номер_карты
ADMIN_PAYMENT_USDT=usdt_адрес
ADMIN_PAYMENT_YUMONEY=yumoney_кошелек

# Boost
BOOST_PRICE=50.0

# LolzTeam (опционально)
LOLZTEAM_API_KEY=ваш_api_ключ
LOLZTEAM_API_URL=https://api.lzt.market
LOLZTEAM_ADMIN_USERNAME=ваш_логин
LOLZTEAM_ADMIN_USER_ID=ваш_id

# Features
ENABLE_ESCROW=false
ENABLE_OCR=false

# Logging
LOG_LEVEL=INFO
LOG_FILE=./logs/bot.log
```

**Сохраните:** `Ctrl+O`, `Enter`, `Ctrl+X`

---

## 🔐 Шаг 5: Генерация ключей

```bash
# Генерация ENCRYPTION_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
# Скопируйте результат в .env

# Узнать свой Telegram ID
# Напишите боту @userinfobot в Telegram
```

---

## 🚀 Шаг 6: Запуск бота

```bash
cd /opt/telegram-bot

# Запуск всех сервисов
docker compose up -d

# Проверка логов
docker compose logs -f bot

# Проверка статуса
docker compose ps
```

---

## ✅ Шаг 7: Проверка работы

1. **Проверьте логи:**
   ```bash
   docker compose logs bot | tail -20
   ```

2. **Должно быть:**
   ```
   ✓ Лицензия валидна: Xisimayt
   База данных инициализирована
   Бот запущен и готов к работе
   ```

3. **Проверьте в Telegram:**
   - Отправьте `/start` боту
   - Должен ответить приветствием

---

## 🔄 Полезные команды

```bash
# Просмотр логов в реальном времени
docker compose logs -f bot

# Остановка бота
docker compose down

# Перезапуск бота
docker compose restart bot

# Обновление кода (после загрузки новых файлов)
docker compose down
docker compose build --no-cache bot
docker compose up -d

# Просмотр статуса
docker compose ps

# Вход в контейнер бота
docker exec -it telegram_account_bot bash

# Просмотр логов PostgreSQL
docker compose logs postgres

# Просмотр логов Redis
docker compose logs redis
```

---

## 🔒 Безопасность

### 1. Настройка Firewall (UFW)

```bash
# Установка UFW
apt install ufw -y

# Разрешить SSH
ufw allow 22/tcp

# Разрешить только необходимые порты (если нужен внешний доступ)
# Обычно для бота внешние порты не нужны!

# Включить firewall
ufw enable

# Проверка статуса
ufw status
```

### 2. Защита .env файла

```bash
# Установить права только для владельца
chmod 600 .env
```

### 3. Регулярные обновления

```bash
# Обновление системы
apt update && apt upgrade -y

# Перезапуск Docker контейнеров
docker compose restart
```

---

## 📊 Мониторинг

### Просмотр использования ресурсов:

```bash
# Использование CPU и памяти
docker stats

# Использование диска
df -h
```

### Автоматический перезапуск при сбое:

Docker Compose уже настроен с `restart: unless-stopped`, бот будет автоматически перезапускаться.

---

## 🐛 Решение проблем

### Бот не запускается:

```bash
# Проверьте логи
docker compose logs bot

# Проверьте .env файл
cat .env

# Проверьте, что все сервисы запущены
docker compose ps
```

### База данных не подключается:

```bash
# Проверьте логи PostgreSQL
docker compose logs postgres

# Проверьте, что POSTGRES_HOST=postgres в .env (не localhost!)
```

### Redis не подключается:

```bash
# Проверьте логи Redis
docker compose logs redis

# Проверьте, что REDIS_HOST=redis в .env (не localhost!)
```

### Проблемы с правами доступа:

```bash
# Установите правильные права
chmod -R 755 /opt/telegram-bot
chown -R $USER:$USER /opt/telegram-bot
```

---

## 🔄 Обновление бота

```bash
cd /opt/telegram-bot

# Остановить бота
docker compose down

# Загрузить новый код (через git, scp или sftp)

# Пересобрать образ
docker compose build --no-cache bot

# Запустить заново
docker compose up -d

# Проверить логи
docker compose logs -f bot
```

---

## 💾 Резервное копирование

### Создание бэкапа базы данных:

```bash
# Создать директорию для бэкапов
mkdir -p /opt/backups

# Бэкап базы данных
docker exec account_bot_postgres pg_dump -U postgres account_bot > /opt/backups/db_backup_$(date +%Y%m%d_%H%M%S).sql

# Бэкап файлов (uploads, logs)
tar -czf /opt/backups/files_backup_$(date +%Y%m%d_%H%M%S).tar.gz /opt/telegram-bot/uploads /opt/telegram-bot/logs
```

### Автоматический бэкап (cron):

```bash
# Редактировать crontab
crontab -e

# Добавить строку (бэкап каждый день в 3:00)
0 3 * * * docker exec account_bot_postgres pg_dump -U postgres account_bot > /opt/backups/db_backup_$(date +\%Y\%m\%d).sql
```

---

## 📞 Поддержка

Если что-то не работает:
1. Проверьте логи: `docker compose logs bot`
2. Проверьте .env файл
3. Убедитесь, что все сервисы запущены: `docker compose ps`

---

## ✅ Чек-лист деплоя

- [ ] Docker и Docker Compose установлены
- [ ] Проект загружен на сервер
- [ ] .env файл создан и заполнен
- [ ] ENCRYPTION_KEY сгенерирован
- [ ] ADMIN_IDS указаны
- [ ] Бот запущен: `docker compose up -d`
- [ ] Логи показывают успешный запуск
- [ ] Бот отвечает в Telegram на `/start`
- [ ] Firewall настроен
- [ ] Права на .env установлены (600)

---

**Готово! 🎉 Бот развернут и работает на хостинге!**

