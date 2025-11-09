"""
Шифрование чувствительных данных
"""
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend
import base64
import os
from config import settings


class EncryptionService:
    """Сервис шифрования"""
    
    def __init__(self, key: str = None):
        if key:
            # Если ключ предоставлен, используем его
            key_bytes = key.encode() if isinstance(key, str) else key
            if len(key_bytes) < 32:
                # Дополняем до 32 байт
                key_bytes = key_bytes.ljust(32, b'0')
            elif len(key_bytes) > 32:
                key_bytes = key_bytes[:32]
            
            # Создаем Fernet ключ из 32 байт
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=b'account_bot_salt',  # В продакшене использовать случайную соль
                iterations=100000,
                backend=default_backend()
            )
            key_derived = base64.urlsafe_b64encode(kdf.derive(key_bytes))
            self.cipher = Fernet(key_derived)
        else:
            # Генерируем новый ключ
            key = Fernet.generate_key()
            self.cipher = Fernet(key)
    
    def encrypt(self, data: str) -> str:
        """Зашифровать данные"""
        if not data:
            return ""
        return self.cipher.encrypt(data.encode()).decode()
    
    def decrypt(self, encrypted_data: str) -> str:
        """Расшифровать данные"""
        if not encrypted_data:
            return ""
        try:
            return self.cipher.decrypt(encrypted_data.encode()).decode()
        except Exception as e:
            raise ValueError(f"Ошибка расшифровки: {e}")


# Глобальный экземпляр
_encryption_service = None


def get_encryption_service() -> EncryptionService:
    """Получить сервис шифрования"""
    global _encryption_service
    if _encryption_service is None:
        key = settings.ENCRYPTION_KEY
        if not key:
            raise ValueError("ENCRYPTION_KEY не установлен в .env файле")
        _encryption_service = EncryptionService(key)
    return _encryption_service


def encrypt_account_data(login: str, password: str, additional_info: str = "") -> str:
    """Зашифровать данные аккаунта"""
    service = get_encryption_service()
    data = f"login:{login}|password:{password}"
    if additional_info:
        data += f"|info:{additional_info}"
    return service.encrypt(data)


def decrypt_account_data(encrypted_data: str) -> dict:
    """Расшифровать данные аккаунта"""
    service = get_encryption_service()
    decrypted = service.decrypt(encrypted_data)
    result = {}
    for part in decrypted.split("|"):
        if ":" in part:
            key, value = part.split(":", 1)
            result[key] = value
    return result

