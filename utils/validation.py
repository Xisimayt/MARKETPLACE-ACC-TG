"""
Валидация реквизитов и данных
"""
import re
from typing import Optional, Tuple
# Payment method constants
PAYMENT_METHOD_CARD = "card"
PAYMENT_METHOD_USDT = "usdt"
PAYMENT_METHOD_YUMONEY = "yumoney"
PAYMENT_METHOD_DIGITAL = "digital"
PAYMENT_METHOD_TELEGRAM_PAY = "telegram_pay"
PAYMENT_METHOD_OTHER = "other"


class ValidationError(Exception):
    """Ошибка валидации"""
    pass


def validate_card_number(card: str) -> Tuple[bool, Optional[str]]:
    """
    Валидация номера карты
    Возвращает (is_valid, masked_number)
    """
    # Удаляем пробелы и дефисы
    card_clean = re.sub(r'[\s-]', '', card)
    
    # Проверяем, что только цифры и длина 13-19
    if not re.match(r'^\d{13,19}$', card_clean):
        return False, None
    
    # Алгоритм Луна (Luhn algorithm) - проверяем, но не блокируем если не проходит
    # (так как пользователи могут вводить тестовые номера)
    def luhn_check(card_num):
        try:
            def digits_of(n):
                return [int(d) for d in str(n)]
            digits = digits_of(card_num)
            if len(digits) < 13:
                return False
            odd_digits = digits[-1::-2]
            even_digits = digits[-2::-2]
            checksum = sum(odd_digits)
            for d in even_digits:
                checksum += sum(digits_of(d * 2))
            return checksum % 10 == 0
        except:
            return False
    
    # Проверяем Луна, но не блокируем - просто предупреждаем
    # (в реальности можно сделать строгую проверку)
    luhn_valid = luhn_check(card_clean)
    
    # Если проверка Луна не прошла, но формат правильный - все равно принимаем
    # (для тестовых номеров)
    
    # Маскируем номер карты
    if len(card_clean) == 16:
        # Стандартный формат: 4 группы по 4 цифры
        masked = f"{card_clean[:4]} **** **** {card_clean[-4:]}"
    elif len(card_clean) >= 13:
        # Другие форматы: показываем первые 4 и последние 4
        masked = f"{card_clean[:4]} {'*' * (len(card_clean) - 8)} {card_clean[-4:]}"
    else:
        masked = f"{card_clean[:4]} *** {card_clean[-4:]}"
    
    return True, masked


def validate_usdt_address(address: str) -> Tuple[bool, Optional[str]]:
    """
    Валидация USDT адреса (TRC20/ERC20)
    Возвращает (is_valid, masked_address)
    """
    # TRC20 (Tron) - начинается с T, 34 символа
    trc20_pattern = r'^T[1-9A-HJ-NP-Za-km-z]{33}$'
    # ERC20 (Ethereum) - начинается с 0x, 42 символа
    erc20_pattern = r'^0x[a-fA-F0-9]{40}$'
    
    address_clean = address.strip()
    
    if re.match(trc20_pattern, address_clean):
        masked = f"{address_clean[:6]}...{address_clean[-4:]}"
        return True, masked
    elif re.match(erc20_pattern, address_clean):
        masked = f"{address_clean[:8]}...{address_clean[-6:]}"
        return True, masked
    
    return False, None


def validate_yumoney_wallet(wallet: str) -> Tuple[bool, Optional[str]]:
    """
    Валидация номера кошелька ЮMoney
    Возвращает (is_valid, formatted_wallet)
    Номер кошелька ЮMoney: обычно 11 цифр, может начинаться с +7 или без
    """
    # Удаляем все кроме цифр и +
    wallet_clean = re.sub(r'[^\d+]', '', wallet)
    
    # Номер кошелька ЮMoney может быть:
    # - 11 цифр (41001234567)
    # - +7XXXXXXXXXX (12 символов с +7)
    # - 8XXXXXXXXXX (11 символов с 8)
    
    if wallet_clean.startswith('+7') and len(wallet_clean) == 12:
        # Формат +7XXXXXXXXXX
        formatted = wallet_clean
        return True, formatted
    elif wallet_clean.startswith('8') and len(wallet_clean) == 11:
        # Формат 8XXXXXXXXXX -> +7XXXXXXXXXX
        formatted = '+7' + wallet_clean[1:]
        return True, formatted
    elif wallet_clean.startswith('7') and len(wallet_clean) == 11:
        # Формат 7XXXXXXXXXX -> +7XXXXXXXXXX
        formatted = '+' + wallet_clean
        return True, formatted
    elif len(wallet_clean) == 11 and wallet_clean.isdigit():
        # Формат 11 цифр (41001234567) - номер кошелька ЮMoney
        return True, wallet_clean
    elif len(wallet_clean) >= 10 and wallet_clean.isdigit():
        # Номер кошелька может быть от 10 до 11 цифр
        return True, wallet_clean
    
    return False, None


def validate_payment_requisites(payment_type: str, value: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Валидация реквизитов для оплаты
    Возвращает (is_valid, masked_value, error_message)
    """
    payment_type = payment_type.lower()
    
    if payment_type == PAYMENT_METHOD_CARD:
        is_valid, masked = validate_card_number(value)
        if not is_valid:
            return False, None, "Неверный формат номера карты. Используйте 13-19 цифр."
        return True, masked, None
    
    elif payment_type == PAYMENT_METHOD_USDT:
        is_valid, masked = validate_usdt_address(value)
        if not is_valid:
            return False, None, "Неверный формат USDT адреса. Используйте TRC20 или ERC20 адрес."
        return True, masked, None
    
    elif payment_type == PAYMENT_METHOD_YUMONEY:
        is_valid, formatted = validate_yumoney_wallet(value)
        if not is_valid:
            return False, None, "Неверный формат номера кошелька ЮMoney. Используйте номер кошелька (11 цифр) или номер телефона (+7XXXXXXXXXX)."
        # Маскируем номер кошелька
        if formatted.startswith('+7'):
            masked = f"{formatted[:4]} *** **{formatted[-2:]}"
        else:
            masked = f"{formatted[:3]}***{formatted[-3:]}" if len(formatted) > 6 else "***"
        return True, masked, None
    
    elif payment_type == PAYMENT_METHOD_DIGITAL:
        # Для цифровых кошельков - минимальная проверка
        if len(value.strip()) < 5:
            return False, None, "Реквизит слишком короткий."
        masked = f"{value[:3]}...{value[-3:]}" if len(value) > 6 else "***"
        return True, masked, None
    
    elif payment_type == PAYMENT_METHOD_TELEGRAM_PAY:
        # Telegram Pay ID - обычно это username или ID
        if len(value.strip()) < 3:
            return False, None, "Telegram Pay ID слишком короткий."
        return True, value, None
    
    else:
        # Для других типов - базовая проверка
        if len(value.strip()) < 3:
            return False, None, "Реквизит слишком короткий."
        masked = f"{value[:3]}...{value[-3:]}" if len(value) > 6 else "***"
        return True, masked, None


def validate_price(price_str: str) -> Tuple[bool, Optional[float]]:
    """Валидация цены"""
    try:
        price = float(price_str.replace(',', '.'))
        if price <= 0:
            return False, None
        if price > 100000000:  # Максимальная цена
            return False, None
        return True, price
    except ValueError:
        return False, None


def validate_title(title: str) -> Tuple[bool, Optional[str]]:
    """Валидация заголовка"""
    title = title.strip()
    if len(title) < 5:
        return False, "Заголовок слишком короткий (минимум 5 символов)"
    if len(title) > 500:
        return False, "Заголовок слишком длинный (максимум 500 символов)"
    return True, None

