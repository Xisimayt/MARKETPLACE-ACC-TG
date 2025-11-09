"""
Сервис для работы с файлами
"""
import os
import aiofiles
from pathlib import Path
from typing import Optional
from config import settings
from aiogram import Bot
from aiogram.types import Message, FSInputFile


class FileStorageService:
    """Сервис хранения файлов"""
    
    def __init__(self):
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.storage_type = settings.STORAGE_TYPE
    
    async def save_receipt(self, file_id: str, bot: Bot, deal_id: int) -> Optional[str]:
        """
        Сохранить чек оплаты
        Возвращает путь к файлу
        """
        try:
            # Получаем файл от Telegram
            file = await bot.get_file(file_id)
            
            # Создаем директорию для чеков
            receipts_dir = self.upload_dir / "receipts"
            receipts_dir.mkdir(parents=True, exist_ok=True)
            
            # Определяем расширение
            file_path = file.file_path
            ext = Path(file_path).suffix or ".jpg"
            
            # Сохраняем файл
            local_path = receipts_dir / f"deal_{deal_id}{ext}"
            
            await bot.download_file(file_path, str(local_path))
            
            return str(local_path)
        except Exception as e:
            print(f"Ошибка сохранения чека: {e}")
            return None
    
    async def save_listing_media(self, file_id: str, bot: Bot, listing_id: int, index: int) -> Optional[str]:
        """
        Сохранить медиа для лота
        """
        try:
            file = await bot.get_file(file_id)
            
            media_dir = self.upload_dir / "listings" / str(listing_id)
            media_dir.mkdir(parents=True, exist_ok=True)
            
            file_path = file.file_path
            ext = Path(file_path).suffix or ".jpg"
            
            local_path = media_dir / f"media_{index}{ext}"
            
            await bot.download_file(file_path, str(local_path))
            
            return str(local_path)
        except Exception as e:
            print(f"Ошибка сохранения медиа: {e}")
            return None
    
    async def get_file_url(self, file_path: str) -> str:
        """Получить URL файла (для S3 или локальный)"""
        if self.storage_type == "s3":
            # TODO: Реализовать S3
            return file_path
        else:
            return file_path
    
    async def delete_file(self, file_path: str) -> bool:
        """Удалить файл"""
        try:
            path = Path(file_path)
            if path.exists():
                path.unlink()
                return True
            return False
        except Exception as e:
            print(f"Ошибка удаления файла: {e}")
            return False


file_storage = FileStorageService()

