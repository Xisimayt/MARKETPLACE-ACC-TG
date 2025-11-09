"""
Сервис для работы с LolzTeam API
"""
import aiohttp
import logging
from typing import Optional, Dict, Any
from config import settings

logger = logging.getLogger(__name__)


class LolzTeamService:
    """Сервис для работы с LolzTeam API"""
    
    def __init__(self):
        self.api_key = settings.LOLZTEAM_API_KEY
        self.api_url = settings.LOLZTEAM_API_URL
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    async def create_payment_link(self, amount: float, user_id: int, description: str = "") -> Optional[Dict[str, Any]]:
        """
        Создать ссылку на перевод денег на профиль админа в LolzTeam
        
        Использует: формирование URL для перевода через LolzTeam Market
        
        Args:
            amount: Сумма пополнения в RUB
            user_id: ID пользователя в боте (для payment_id)
            description: Описание платежа
        
        Returns:
            Словарь с данными платежа (payment_id, payment_url) или None при ошибке
        """
        import urllib.parse
        
        if not self.api_key or self.api_key == "ваш_api_ключ_lolzteam":
            logger.warning("LolzTeam API ключ не настроен, используем тестовый режим")
            return {
                "payment_id": f"test_{user_id}_{int(__import__('time').time())}",
                "payment_url": "https://lzt.market/balance/transfer"
            }
        
        # Получаем данные админа из настроек
        admin_username = settings.LOLZTEAM_ADMIN_USERNAME
        admin_user_id = settings.LOLZTEAM_ADMIN_USER_ID
        
        if not admin_username and not admin_user_id:
            logger.error("LOLZTEAM_ADMIN_USERNAME или LOLZTEAM_ADMIN_USER_ID не установлены в .env")
            return None
        
        payment_id = f"bot_deposit_{user_id}_{int(__import__('time').time())}"
        comment = description or f"Пополнение баланса пользователя {user_id}"
        redirect_url = "https://t.me/dreamsellbuy_bot"
        
        # Формируем URL для перевода денег на профиль админа
        # Формат: https://lzt.market/balance/transfer?user_id=...&amount=...&comment=...&redirect=...
        params = {
            "amount": amount,
            "comment": comment,
            "redirect": redirect_url,
            "currency": "rub"
        }
        
        # Используем user_id если указан, иначе username
        if admin_user_id:
            params["user_id"] = admin_user_id
        else:
            params["username"] = admin_username
        
        # Формируем URL
        query_string = urllib.parse.urlencode(params)
        payment_url = f"https://lzt.market/balance/transfer?{query_string}"
        
        return {
            "payment_id": payment_id,
            "payment_url": payment_url
        }
    
    async def check_payment_status(self, payment_id: str) -> Optional[Dict[str, Any]]:
        """
        Проверить статус платежа через LolzTeam Market API
        
        Использует: GET https://api.lzt.market/user/payments для проверки истории платежей
        
        Args:
            payment_id: ID платежа (payment_id из create_payment_link)
        
        Returns:
            Словарь со статусом платежа или None при ошибке
        """
        if not self.api_key or self.api_key == "ваш_api_ключ_lolzteam":
            # В тестовом режиме всегда считаем оплаченным
            return {"status": "paid"}
        
        try:
            async with aiohttp.ClientSession() as session:
                # Проверяем историю платежей админа
                # Ищем платеж по комментарию (в нем содержится payment_id)
                url = f"{self.api_url}/user/payments"
                params = {
                    "comment": payment_id,  # Ищем по комментарию, который содержит payment_id
                    "operation_type": "income",  # Только входящие платежи
                    "limit": 10
                }
                
                async with session.get(url, params=params, headers=self.headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status == 200:
                        result = await response.json()
                        payments = result.get("payments", [])
                        
                        # Ищем платеж с нашим payment_id в комментарии
                        for payment in payments:
                            comment = payment.get("comment", "")
                            if payment_id in comment:
                                # Нашли платеж
                                return {
                                    "status": "paid",
                                    "payment_id": payment.get("payment_id"),
                                    "amount": payment.get("amount")
                                }
                        
                        # Платеж не найден
                        return {"status": "pending"}
                    else:
                        error_text = await response.text()
                        logger.error(f"Ошибка проверки платежа LolzTeam: {response.status}, {error_text}")
                        return None
        except Exception as e:
            logger.error(f"Ошибка при проверке платежа LolzTeam: {e}")
            return None
    
    async def transfer_to_user(self, username: str, amount: float, description: str = "", secret_answer: str = None) -> Optional[Dict[str, Any]]:
        """
        Перевести средства пользователю LolzTeam через Market API
        
        Использует: POST https://api.lzt.market/balance/transfer
        
        Args:
            username: Логин пользователя в LolzTeam
            amount: Сумма перевода в RUB
            description: Описание перевода
            secret_answer: Секретный ответ (если требуется)
        
        Returns:
            Словарь с результатом перевода или None при ошибке
        """
        if not self.api_key or self.api_key == "ваш_api_ключ_lolzteam":
            logger.warning("LolzTeam API ключ не настроен, используем тестовый режим")
            # В тестовом режиме просто возвращаем успех
            return {
                "success": True,
                "payment_id": f"test_transfer_{username}_{int(__import__('time').time())}",
                "status": "completed"
            }
        
        try:
            async with aiohttp.ClientSession() as session:
                # Перевод средств через Market API
                url = f"{self.api_url}/balance/transfer"
                data = {
                    "username": username,
                    "amount": amount,
                    "currency": "rub",
                    "comment": description or f"Вывод средств пользователю {username}"
                }
                
                # Добавляем secret_answer если указан (может потребоваться для переводов)
                if secret_answer:
                    data["secret_answer"] = secret_answer
                
                async with session.post(url, json=data, headers=self.headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status == 200:
                        result = await response.json()
                        return {
                            "success": True,
                            "payment_id": result.get("payment_id"),
                            "status": "completed"
                        }
                    else:
                        error_text = await response.text()
                        logger.error(f"Ошибка перевода LolzTeam: {response.status}, {error_text}")
                        return None
        except Exception as e:
            logger.error(f"Ошибка при переводе LolzTeam: {e}")
            return None
    
    async def get_balance(self) -> Optional[float]:
        """
        Получить баланс админа в LolzTeam через Market API
        
        Использует: GET https://api.lzt.market/balance/exchange
        
        Returns:
            Баланс в RUB или None при ошибке
        """
        if not self.api_key:
            return None
        
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.api_url}/balance/exchange"
                
                async with session.get(url, headers=self.headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status == 200:
                        result = await response.json()
                        # Баланс может быть в разных валютах, ищем RUB
                        balances = result.get("balances", {})
                        return balances.get("rub", 0.0) if isinstance(balances, dict) else 0.0
                    else:
                        logger.error(f"Ошибка получения баланса LolzTeam: {response.status}")
                        return None
        except Exception as e:
            logger.error(f"Ошибка при получении баланса LolzTeam: {e}")
            return None


# Глобальный экземпляр
_lolzteam_service = None


def get_lolzteam_service() -> LolzTeamService:
    """Получить сервис LolzTeam"""
    global _lolzteam_service
    if _lolzteam_service is None:
        _lolzteam_service = LolzTeamService()
    return _lolzteam_service

