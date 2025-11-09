"""
Конфигурация бота
"""
import os
from typing import List, Any
from pydantic_settings import BaseSettings
from pydantic import field_validator, model_validator
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    """Настройки приложения"""
    
    # Telegram
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
    BOT_USERNAME: str = os.getenv("BOT_USERNAME", "")
    
    # Database
    POSTGRES_HOST: str = os.getenv("POSTGRES_HOST", "localhost")
    POSTGRES_PORT: int = int(os.getenv("POSTGRES_PORT", "5432"))
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "account_bot")
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "postgres")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "")
    
    # Redis
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    
    # Security
    ENCRYPTION_KEY: str = os.getenv("ENCRYPTION_KEY", "")
    
    @property
    def ADMIN_IDS(self) -> List[int]:
        """Получить список ID админов из переменной окружения"""
        admin_ids_str = os.getenv("ADMIN_IDS", "")
        if not admin_ids_str:
            return []
        return [int(x.strip()) for x in admin_ids_str.split(",") if x.strip()]
    
    # File Storage
    STORAGE_TYPE: str = os.getenv("STORAGE_TYPE", "local")
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "./uploads")
    
    # Payment Settings
    PAYMENT_TIMEOUT_HOURS: int = int(os.getenv("PAYMENT_TIMEOUT_HOURS", "6"))
    REMINDER_INTERVAL_MINUTES: int = int(os.getenv("REMINDER_INTERVAL_MINUTES", "60"))
    
    # Commission Settings
    COMMISSION_PERCENT: float = float(os.getenv("COMMISSION_PERCENT", "2.0"))  # 2% комиссия
    
    # Escrow Settings (Реквизиты админа для приема платежей)
    ADMIN_PAYMENT_CARD: str = os.getenv("ADMIN_PAYMENT_CARD", "")  # Номер карты админа
    ADMIN_PAYMENT_USDT: str = os.getenv("ADMIN_PAYMENT_USDT", "")  # USDT адрес админа
    ADMIN_PAYMENT_YUMONEY: str = os.getenv("ADMIN_PAYMENT_YUMONEY", "")  # ЮMoney кошелек админа
    
    # Boost Settings (Поднятие лотов)
    BOOST_PRICE: float = float(os.getenv("BOOST_PRICE", "50.0"))  # Цена поднятия лота в RUB
    
    # LolzTeam API Settings
    LOLZTEAM_API_KEY: str = os.getenv("LOLZTEAM_API_KEY", "")  # API ключ LolzTeam (Market API token)
    LOLZTEAM_API_URL: str = os.getenv("LOLZTEAM_API_URL", "https://api.lzt.market")  # URL Market API LolzTeam
    LOLZTEAM_ADMIN_USERNAME: str = os.getenv("LOLZTEAM_ADMIN_USERNAME", "")  # Логин админа в LolzTeam (для приема платежей)
    LOLZTEAM_ADMIN_USER_ID: int = int(os.getenv("LOLZTEAM_ADMIN_USER_ID", "0"))  # ID админа в LolzTeam (альтернатива username)
    DEPOSIT_COMMISSION_PERCENT: float = float(os.getenv("DEPOSIT_COMMISSION_PERCENT", "2.0"))  # Комиссия при пополнении 2%
    
    # Features
    ENABLE_ESCROW: bool = os.getenv("ENABLE_ESCROW", "false").lower() == "true"
    ENABLE_OCR: bool = os.getenv("ENABLE_OCR", "false").lower() == "true"
    
    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "./logs/bot.log")
    
    @property
    def database_url(self) -> str:
        """URL подключения к базе данных"""
        return f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
    
    @property
    def redis_url(self) -> str:
        """URL подключения к Redis"""
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"


settings = Settings()

