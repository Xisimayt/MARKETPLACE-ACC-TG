"""
Модуль проверки лицензии
"""
import hashlib
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

# Лицензионные данные
LICENSE_OWNER = "Xisimayt"
_CORRECT_UUID = "9f4b1e9e-b7c8-4b23-a16e-5d1c82e4f927"
LICENSE_UUID = _CORRECT_UUID

# Ключ для проверки целостности (на основе UUID и владельца)
def _generate_license_hash() -> str:
    """Генерация хеша лицензии для проверки"""
    combined = f"{LICENSE_OWNER}:{LICENSE_UUID}"
    return hashlib.sha256(combined.encode()).hexdigest()

LICENSE_HASH = _generate_license_hash()


def verify_license() -> bool:
    """
    Проверка лицензии при запуске бота
    
    Returns:
        bool: True если лицензия валидна, False иначе
    """
    try:
        # КРИТИЧЕСКАЯ ПРОВЕРКА: LICENSE файл должен существовать
        license_file = Path(__file__).parent.parent / "LICENSE"
        if not license_file.exists():
            logger.critical("=" * 60)
            logger.critical("КРИТИЧЕСКАЯ ОШИБКА: LICENSE файл не найден!")
            logger.critical("Обнаружена попытка удаления лицензионного файла!")
            logger.critical("=" * 60)
            return False
        
        # Чтение и проверка содержимого LICENSE
        license_content = license_file.read_text(encoding='utf-8')
        
        # Проверка наличия ключевых элементов лицензии
        if LICENSE_OWNER not in license_content:
            logger.error(f"Лицензия не содержит информацию о владельце: {LICENSE_OWNER}")
            return False
        
        # Проверяем правильный UUID, а не измененный
        if _CORRECT_UUID not in license_content:
            logger.error("Лицензия не содержит правильный UUID!")
            logger.error("Обнаружена попытка изменения лицензионных данных!")
            return False
        
        # Проверка хеша (опционально, для дополнительной защиты)
        if LICENSE_HASH not in license_content and "Xisimayt" in license_content:
            # Если хеша нет, но есть имя владельца - это нормально для базовой проверки
            pass
        
        logger.info(f"Лицензия проверена: {LICENSE_OWNER}")
        return True
        
    except Exception as e:
        logger.error(f"Ошибка при проверке лицензии: {e}")
        return False


def check_license_integrity() -> bool:
    """
    Проверка целостности лицензионных файлов
    
    Returns:
        bool: True если целостность не нарушена
    """
    try:
        # КРИТИЧЕСКАЯ ПРОВЕРКА: UUID в license.py должен быть правильным
        if LICENSE_UUID != _CORRECT_UUID:
            logger.error("КРИТИЧЕСКАЯ ОШИБКА: UUID в license.py изменен!")
            logger.error("Обнаружена попытка взлома лицензии!")
            return False
        
        # Проверка основных файлов проекта
        required_files = [
            "main.py",
            "config.py",
            "LICENSE"
        ]
        
        project_root = Path(__file__).parent.parent
        
        for file_name in required_files:
            file_path = project_root / file_name
            if not file_path.exists():
                logger.critical("=" * 60)
                logger.critical(f"КРИТИЧЕСКАЯ ОШИБКА: Файл {file_name} не найден!")
                logger.critical("Обнаружена попытка удаления критических файлов!")
                logger.critical("=" * 60)
                return False
        
        # СТРОГАЯ ПРОВЕРКА: UUID должен быть в LICENSE и совпадать с правильным
        license_file = project_root / "LICENSE"
        if license_file.exists():
            license_content = license_file.read_text(encoding='utf-8')
            if _CORRECT_UUID not in license_content:
                logger.error("UUID не найден в LICENSE файле!")
                logger.error("Обнаружена попытка изменения лицензионных данных!")
                return False
        
        # СТРОГАЯ ПРОВЕРКА: UUID должен быть в main.py и совпадать с правильным
        main_file = project_root / "main.py"
        if main_file.exists():
            main_content = main_file.read_text(encoding='utf-8')
            
            # Проверяем, что правильный UUID присутствует в main.py
            if _CORRECT_UUID not in main_content:
                logger.error("Правильный UUID не найден в main.py!")
                logger.error("Обнаружена попытка изменения лицензионных данных!")
                return False
            
            # Проверяем, что UUID в main.py точно совпадает с правильным (не изменен)
            import re
            uuid_pattern = r'UUID:\s*([a-f0-9\-]+)'
            matches = re.findall(uuid_pattern, main_content, re.IGNORECASE)
            if matches:
                found_uuid = matches[0]
                if found_uuid != _CORRECT_UUID:
                    # Показываем только первые 8 символов найденного UUID для диагностики, но не правильный
                    masked_found = found_uuid[:8] + "..." if len(found_uuid) > 8 else found_uuid[:8]
                    logger.error(f"UUID в main.py изменен! Найден неверный UUID: {masked_found}...")
                    logger.error("Обнаружена попытка изменения лицензионных данных!")
                    return False
            else:
                # Проверяем, есть ли вообще строка "UUID:" в файле
                if "UUID:" not in main_content and "uuid:" not in main_content:
                    logger.critical("=" * 60)
                    logger.critical("КРИТИЧЕСКАЯ ОШИБКА: UUID полностью удален из main.py!")
                    logger.critical("Обнаружена попытка удаления лицензионных данных!")
                    logger.critical("=" * 60)
                else:
                    logger.error("UUID не найден в правильном формате 'UUID: ...' в main.py!")
                    logger.error("Обнаружена попытка изменения лицензионных данных!")
                return False
        
        # Проверка наличия владельца в main.py
        if LICENSE_OWNER not in main_content:
            logger.error(f"Владелец не найден в main.py! Ожидался: {LICENSE_OWNER}")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"Ошибка при проверке целостности: {e}")
        return False


def get_license_info() -> dict:
    """
    Получить информацию о лицензии
    
    Returns:
        dict: Информация о лицензии
    """
    return {
        "owner": LICENSE_OWNER,
        "uuid": LICENSE_UUID,
        "hash": LICENSE_HASH,
        "valid": verify_license()
    }


def enforce_license() -> None:
    """
    Принудительная проверка лицензии при запуске.
    Останавливает бота, если лицензия невалидна.
    """
    logger.info("Проверка лицензии...")
    
    if not verify_license():
        logger.critical("=" * 60)
        logger.critical("ОШИБКА ЛИЦЕНЗИИ!")
        logger.critical("=" * 60)
        logger.critical("Программное обеспечение защищено авторским правом.")
        logger.critical(f"Владелец: {LICENSE_OWNER}")
        logger.critical("=" * 60)
        logger.critical("Использование без лицензии запрещено!")
        logger.critical("=" * 60)
        sys.exit(1)
    
    if not check_license_integrity():
        logger.critical("=" * 60)
        logger.critical("НАРУШЕНИЕ ЦЕЛОСТНОСТИ ЛИЦЕНЗИИ!")
        logger.critical("=" * 60)
        logger.critical("Обнаружены изменения в лицензионных файлах.")
        logger.critical("Использование модифицированной версии запрещено!")
        logger.critical("=" * 60)
        sys.exit(1)
    
    logger.info(f"✓ Лицензия валидна: {LICENSE_OWNER}")

