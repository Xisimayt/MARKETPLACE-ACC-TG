"""
Сервис автоматической проверки платежей
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from database.connection import async_session_maker
from database.models import User, AdminTransaction
from services.lolzteam import get_lolzteam_service
from config import settings
from aiogram import Bot

logger = logging.getLogger(__name__)


class PaymentChecker:
    """Сервис для автоматической проверки платежей"""
    
    def __init__(self, bot: Bot):
        self.bot = bot
        self.running = False
        self.check_interval = 30  # Проверяем каждые 30 секунд
        self.max_check_age = timedelta(hours=24)  # Максимальный возраст платежа для проверки
    
    async def start(self):
        """Запустить автоматическую проверку платежей"""
        if self.running:
            return
        
        self.running = True
        logger.info("Автоматическая проверка платежей запущена")
        asyncio.create_task(self._check_loop())
    
    async def stop(self):
        """Остановить автоматическую проверку платежей"""
        self.running = False
        logger.info("Автоматическая проверка платежей остановлена")
    
    async def _check_loop(self):
        """Основной цикл проверки платежей"""
        while self.running:
            try:
                await self._check_pending_payments()
            except Exception as e:
                logger.error(f"Ошибка при проверке платежей: {e}")
            
            await asyncio.sleep(self.check_interval)
    
    async def _check_pending_payments(self):
        """Проверить все pending платежи из Redis FSM"""
        # Получаем все активные FSM состояния с deposit_pending
        try:
            import redis.asyncio as redis
            import json
            redis_client = await redis.from_url(settings.redis_url)
            
            # Получаем все ключи FSM (формат: fsm:{user_id}:{chat_id}:state и fsm:{user_id}:{chat_id}:data)
            keys = await redis_client.keys("fsm:*:state")
            
            for state_key in keys:
                try:
                    # Получаем состояние
                    state = await redis_client.get(state_key)
                    if not state:
                        continue
                    
                    state_str = state.decode() if isinstance(state, bytes) else state
                    if "deposit_pending" not in state_str:
                        continue
                    
                    # Получаем данные из соответствующего ключа data
                    # Формат ключа: fsm:{user_id}:{chat_id}:state -> fsm:{user_id}:{chat_id}:data
                    key_parts = state_key.decode().split(":") if isinstance(state_key, bytes) else state_key.split(":")
                    if len(key_parts) < 4:
                        continue
                    
                    user_id = int(key_parts[1])
                    chat_id = int(key_parts[2])
                    
                    # Получаем данные
                    data_key = f"fsm:{user_id}:{chat_id}:data"
                    data_bytes = await redis_client.get(data_key)
                    
                    if not data_bytes:
                        continue
                    
                    # Парсим JSON данные
                    try:
                        data_str = data_bytes.decode() if isinstance(data_bytes, bytes) else data_bytes
                        data = json.loads(data_str)
                    except:
                        continue
                    
                    # Получаем payment_id и deposit_amount
                    payment_id = data.get("payment_id")
                    deposit_amount = data.get("deposit_amount")
                    
                    if not payment_id or deposit_amount is None:
                        continue
                    
                    # Проверяем платеж
                    await self._check_single_payment(user_id, payment_id, float(deposit_amount), data_key)
                    
                except Exception as e:
                    logger.error(f"Ошибка при обработке ключа {state_key}: {e}")
                    continue
            
            await redis_client.close()
            
        except Exception as e:
            logger.error(f"Ошибка при проверке платежей через Redis: {e}")
    
    async def _check_single_payment(self, user_id: int, payment_id: str, deposit_amount: float, fsm_key: str):
        """Проверить один платеж"""
        try:
            # Проверяем статус платежа через LolzTeam API
            lolzteam = get_lolzteam_service()
            payment_status = await lolzteam.check_payment_status(payment_id)
            
            if not payment_status:
                return
            
            status = payment_status.get("status", "pending")
            
            if status == "paid" or status == "completed":
                # Платеж подтвержден - зачисляем средства
                await self._process_paid_payment(user_id, payment_id, deposit_amount, fsm_key)
        
        except Exception as e:
            logger.error(f"Ошибка при проверке платежа {payment_id}: {e}")
    
    async def _process_paid_payment(self, user_id: int, payment_id: str, deposit_amount: float, fsm_key: str):
        """Обработать оплаченный платеж"""
        async with async_session_maker() as session:
            # Получаем пользователя
            user_stmt = select(User).where(User.telegram_id == user_id)
            user_result = await session.execute(user_stmt)
            user = user_result.scalar_one_or_none()
            
            if not user:
                logger.error(f"Пользователь {user_id} не найден для платежа {payment_id}")
                return
            
            # Проверяем, не зачислены ли уже средства (защита от двойного зачисления)
            # Проверяем по payment_id в AdminTransaction
            from database.models import AdminTransaction
            check_stmt = select(AdminTransaction).where(
                AdminTransaction.description.like(f"%{payment_id}%")
            )
            check_result = await session.execute(check_stmt)
            existing = check_result.scalar_one_or_none()
            
            if existing:
                logger.warning(f"Платеж {payment_id} уже был обработан ранее")
                return
            
            # Зачисляем средства
            user.balance += deposit_amount
            await session.commit()
            
            # Зачисляем комиссию админу
            commission = deposit_amount * (settings.DEPOSIT_COMMISSION_PERCENT / 100)
            admin_transaction = AdminTransaction(
                deal_id=None,
                amount=commission,
                currency="RUB",
                transaction_type="commission",
                status="completed",
                description=f"Комиссия с пополнения пользователя {user.telegram_id} (payment_id: {payment_id})"
            )
            session.add(admin_transaction)
            await session.commit()
            
            # Отправляем уведомление пользователю
            try:
                await self.bot.send_message(
                    user.telegram_id,
                    f"✅ <b>Платеж подтвержден автоматически!</b>\n\n"
                    f"Зачислено: <b>{deposit_amount:.2f} ₽</b>\n"
                    f"Ваш баланс: <b>{user.balance:.2f} ₽</b>"
                )
            except Exception as e:
                logger.error(f"Ошибка при отправке уведомления пользователю {user_id}: {e}")
            
            # Очищаем FSM состояние
            try:
                import redis.asyncio as redis
                redis_client = await redis.from_url(settings.redis_url)
                # Удаляем и state и data ключи
                key_parts = fsm_key.split(":")
                if len(key_parts) >= 4:
                    user_id = key_parts[1]
                    chat_id = key_parts[2]
                    await redis_client.delete(f"fsm:{user_id}:{chat_id}:state")
                    await redis_client.delete(f"fsm:{user_id}:{chat_id}:data")
                await redis_client.close()
            except Exception as e:
                logger.error(f"Ошибка при очистке FSM состояния: {e}")
            
            logger.info(f"Платеж {payment_id} автоматически обработан для пользователя {user_id}")


# Глобальный экземпляр
_payment_checker: Optional[PaymentChecker] = None


def get_payment_checker(bot: Bot) -> PaymentChecker:
    """Получить сервис проверки платежей"""
    global _payment_checker
    if _payment_checker is None:
        _payment_checker = PaymentChecker(bot)
    return _payment_checker

