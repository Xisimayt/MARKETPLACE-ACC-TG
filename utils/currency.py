"""
Утилиты для конвертации валют
"""
import aiohttp
from typing import Optional, Dict
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# Кэш курсов валют
_rates_cache: Dict[str, float] = {}
_cache_timestamp: Optional[datetime] = None
_cache_ttl = timedelta(hours=1)  # Обновляем курс раз в час


async def fetch_exchange_rates() -> Optional[Dict[str, float]]:
    """
    Получить актуальные курсы валют через API
    
    Returns:
        Словарь с курсами валют: {currency: сколько_RUB_за_1_единицу_валюты}
        Например: {"USD": 90.5} означает, что 1 USD = 90.5 RUB
    """
    try:
        # Используем exchangerate.host - бесплатный API без ключа
        # Получаем курсы относительно USD (стандартный подход)
        async with aiohttp.ClientSession() as session:
            url = "https://api.exchangerate.host/latest"
            params = {
                "base": "USD",
                "symbols": "RUB,EUR"
            }
            
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=5)) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get("success") or "rates" in data:
                        rates = data.get("rates", {})
                        result = {}
                        
                        # Получаем курс RUB относительно USD
                        # Если rates["RUB"] = 90, это значит 1 USD = 90 RUB
                        if "RUB" in rates:
                            result["USD"] = rates["RUB"]  # 1 USD = X RUB
                        else:
                            logger.warning("Курс RUB не найден в ответе API")
                            return None
                        
                        # Получаем курс EUR относительно USD
                        # Если rates["EUR"] = 0.92, это значит 1 USD = 0.92 EUR, т.е. 1 EUR = 1/0.92 USD
                        if "EUR" in rates:
                            eur_to_usd = rates["EUR"]
                            if eur_to_usd > 0:
                                # Конвертируем: 1 EUR = (1/eur_to_usd) USD = (1/eur_to_usd) * usd_to_rub RUB
                                result["EUR"] = result["USD"] / eur_to_usd
                            else:
                                logger.warning("Курс EUR равен нулю")
                        else:
                            # Если EUR не найден, используем примерное значение
                            result["EUR"] = result["USD"] * 1.1  # Примерно
                        
                        # USDT обычно равен USD
                        result["USDT"] = result["USD"]
                        
                        result["RUB"] = 1.0
                        return result
                    else:
                        logger.warning(f"API вернул success=false или нет rates: {data}")
                else:
                    logger.warning(f"API вернул статус {response.status}")
    except aiohttp.ClientError as e:
        logger.error(f"Ошибка при запросе к API курсов валют: {e}")
    except Exception as e:
        logger.error(f"Неожиданная ошибка при получении курсов: {e}")
    
    return None


async def get_exchange_rates() -> Dict[str, float]:
    """
    Получить курсы валют (с кэшированием)
    
    Returns:
        Словарь с курсами валют
    """
    global _rates_cache, _cache_timestamp
    
    # Проверяем, нужно ли обновить кэш
    now = datetime.now()
    if _cache_timestamp is None or (now - _cache_timestamp) > _cache_ttl:
        logger.info("Обновление курсов валют...")
        new_rates = await fetch_exchange_rates()
        
        if new_rates:
            _rates_cache = new_rates
            _cache_timestamp = now
            logger.info(f"Курсы обновлены: USD={_rates_cache.get('USD', 0):.2f} RUB, EUR={_rates_cache.get('EUR', 0):.2f} RUB, USDT={_rates_cache.get('USDT', 0):.2f} RUB")
        else:
            # Если не удалось получить, используем старые значения или значения по умолчанию
            if not _rates_cache:
                logger.warning("Не удалось получить курсы, используем значения по умолчанию")
                _rates_cache = {
                    "USD": 90.0,  # 1 USD = 90 RUB (примерный курс)
                    "EUR": 100.0,  # 1 EUR = 100 RUB (примерный курс)
                    "USDT": 90.0,  # USDT = USD
                    "RUB": 1.0
                }
    
    return _rates_cache


async def convert_currency(amount: float, from_currency: str, to_currency: str) -> Optional[float]:
    """
    Конвертировать сумму из одной валюты в другую
    
    Args:
        amount: Сумма для конвертации
        from_currency: Исходная валюта (RUB, USD, EUR, USDT)
        to_currency: Целевая валюта (RUB, USD, EUR, USDT)
    
    Returns:
        Конвертированная сумма или None в случае ошибки
    
    Логика:
        rates[currency] содержит: сколько RUB за 1 единицу валюты
        Например: rates["USD"] = 90 означает, что 1 USD = 90 RUB
    """
    if from_currency == to_currency:
        return amount
    
    try:
        # Получаем актуальные курсы
        rates = await get_exchange_rates()
        
        # Конвертируем в RUB (если нужно)
        if from_currency == "RUB":
            amount_in_rub = amount
        else:
            # Конвертируем из валюты в RUB
            # Если 1 USD = 90 RUB, то amount USD = amount * 90 RUB
            rate_to_rub = rates.get(from_currency, 1.0)
            if rate_to_rub == 0:
                logger.error(f"Курс для {from_currency} равен нулю")
                return None
            amount_in_rub = amount * rate_to_rub
            logger.debug(f"Конвертация {amount} {from_currency} -> {amount_in_rub} RUB (курс: 1 {from_currency} = {rate_to_rub} RUB)")
        
        # Конвертируем из RUB в целевую валюту (если нужно)
        if to_currency == "RUB":
            converted_amount = amount_in_rub
        else:
            # Конвертируем из RUB в валюту
            # Если 1 USD = 90 RUB, то amount_in_rub RUB = amount_in_rub / 90 USD
            rate_from_rub = rates.get(to_currency, 1.0)
            if rate_from_rub == 0:
                logger.error(f"Курс для {to_currency} равен нулю")
                return None
            converted_amount = amount_in_rub / rate_from_rub
            logger.debug(f"Конвертация {amount_in_rub} RUB -> {converted_amount} {to_currency} (курс: 1 {to_currency} = {rate_from_rub} RUB)")
        
        return round(converted_amount, 2)
    except Exception as e:
        logger.error(f"Ошибка конвертации валюты: {e}")
        return None


def get_currency_symbol(currency: str) -> str:
    """Получить символ валюты"""
    symbols = {
        "RUB": "₽",
        "USD": "$",
        "EUR": "€",
        "USDT": "USDT"
    }
    return symbols.get(currency, currency)


def format_price(amount: float, currency: str) -> str:
    """Форматировать цену с символом валюты"""
    symbol = get_currency_symbol(currency)
    if currency == "USDT":
        return f"{amount:.2f} {symbol}"
    return f"{symbol}{amount:.2f}"

