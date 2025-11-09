"""
Главный файл бота

Copyright (c) 2024 Xisimayt
UUID: 9f4b1e9e-b7c8-4b23-a16e-5d1c82e4f927
Все права защищены. Проприетарная лицензия.
"""
import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from config import settings
from handlers import start, buyer, seller, admin, disputes, profile
from middlewares.security import SecurityMiddleware
from database.connection import engine, Base
import redis.asyncio as redis

# Настройка логирования
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(settings.LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


async def init_database():
    """Инициализация базы данных"""
    try:
        async with engine.begin() as conn:
            # Создаем все таблицы
            await conn.run_sync(Base.metadata.create_all)
        logger.info("База данных инициализирована")
    except Exception as e:
        logger.error(f"Ошибка инициализации БД: {e}")
        raise


async def init_categories():
    """Инициализация категорий"""
    from database.connection import async_session_maker
    from database.models import Category
    
    categories_data = [
        # Игровые
        {"name": "steam", "name_ru": "Steam", "icon": "🎮"},
        {"name": "epic", "name_ru": "Epic Games", "icon": "🎮"},
        {"name": "riot", "name_ru": "Riot Games", "icon": "⚔️"},
        {"name": "valorant", "name_ru": "Valorant", "icon": "🔫"},
        {"name": "ubisoft", "name_ru": "Ubisoft", "icon": "🎮"},
        {"name": "rockstar", "name_ru": "Rockstar", "icon": "🚗"},
        {"name": "minecraft", "name_ru": "Minecraft", "icon": "⛏️"},
        {"name": "roblox", "name_ru": "Roblox", "icon": "🧱"},
        {"name": "genshin", "name_ru": "Genshin Impact", "icon": "⚔️"},
        {"name": "wow", "name_ru": "World of Warcraft", "icon": "⚔️"},
        
        # Социальные сети
        {"name": "vk", "name_ru": "VK", "icon": "💙"},
        {"name": "telegram", "name_ru": "Telegram", "icon": "✈️"},
        {"name": "tiktok", "name_ru": "TikTok", "icon": "🎵"},
        {"name": "twitter", "name_ru": "Twitter/X", "icon": "🐦"},
        
        # Почта
        {"name": "gmail", "name_ru": "Gmail", "icon": "📧"},
        {"name": "yandex", "name_ru": "Yandex", "icon": "📧"},
        {"name": "mailru", "name_ru": "Mail.ru", "icon": "📧"},
        {"name": "outlook", "name_ru": "Outlook", "icon": "📧"},
        
        # Финансовые/маркетплейсы
        {"name": "battlenet", "name_ru": "Battle.net", "icon": "🎮"},
        
        # Мессенджеры
        {"name": "discord", "name_ru": "Discord", "icon": "💬"},
        
        # Подписки
        {"name": "spotify", "name_ru": "Spotify", "icon": "🎵"},
        
        # Мобильные игры
        {"name": "coc", "name_ru": "Clash of Clans", "icon": "⚔️"},
        {"name": "brawl_stars", "name_ru": "Brawl Stars", "icon": "⭐"},
        {"name": "mobile_legends", "name_ru": "Mobile Legends", "icon": "📱"},
    ]
    
    async with async_session_maker() as session:
        from sqlalchemy import select
        
        for cat_data in categories_data:
            stmt = select(Category).where(Category.name == cat_data["name"])
            result = await session.execute(stmt)
            existing = result.scalar_one_or_none()
            
            if not existing:
                category = Category(
                    name=cat_data["name"],
                    name_ru=cat_data["name_ru"],
                    icon=cat_data.get("icon", "📁")
                )
                session.add(category)
        
        await session.commit()
        logger.info("Категории инициализированы")


async def main():
    """Главная функция"""
    logger.info("Запуск бота...")
    
    # Проверка лицензии (первым делом!)
    from utils.license import enforce_license
    enforce_license()
    
    # Проверка токена
    if not settings.BOT_TOKEN:
        logger.error("BOT_TOKEN не установлен в .env файле!")
        sys.exit(1)
    
    # Инициализация базы данных
    await init_database()
    await init_categories()
    
    # Инициализация Redis (опционально)
    storage = None
    try:
        redis_client = await redis.from_url(settings.redis_url)
        storage = RedisStorage(redis=redis_client)
        logger.info("Redis подключен")
    except Exception as e:
        logger.warning(f"Redis недоступен, используется MemoryStorage: {e}")
        storage = MemoryStorage()
    
    # Создание бота и диспетчера
    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    
    dp = Dispatcher(storage=storage)
    
    # Регистрация middleware
    dp.message.middleware(SecurityMiddleware())
    dp.callback_query.middleware(SecurityMiddleware())
    
    # Регистрация роутеров (важен порядок!)
    # seller должен быть ПЕРЕД buyer, чтобы обработчики создания лота срабатывали первыми
    from handlers import balance, category_suggestions
    from aiogram import F
    from aiogram.types import CallbackQuery
    
    dp.include_router(start.router)
    dp.include_router(admin.router)  # Админ роутер должен быть раньше, чтобы его обработчики срабатывали первыми
    dp.include_router(seller.router)  # ПЕРЕД buyer!
    dp.include_router(buyer.router)
    dp.include_router(balance.router)
    dp.include_router(category_suggestions.router)
    dp.include_router(disputes.router)
    dp.include_router(profile.router)
    
    logger.info("Бот запущен и готов к работе")
    
    # Запуск автоматической проверки платежей
    from services.payment_checker import get_payment_checker
    payment_checker = get_payment_checker(bot)
    await payment_checker.start()
    
    # Запуск polling
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")

