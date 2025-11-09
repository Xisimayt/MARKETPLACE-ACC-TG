"""
Таймеры и напоминания
"""
import asyncio
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy import select
from database.models import Deal, DealStatus
from config import settings
from aiogram import Bot


class TimerService:
    """Сервис таймеров"""
    
    def __init__(self, bot: Bot):
        self.bot = bot
    
    async def start_payment_timer(self, deal_id: int):
        """Запустить таймер ожидания подтверждения оплаты"""
        from database.connection import async_session_maker
        
        timeout_hours = settings.PAYMENT_TIMEOUT_HOURS
        reminder_minutes = settings.REMINDER_INTERVAL_MINUTES
        
        async with async_session_maker() as session:
            # Получаем сделку
            stmt = select(Deal).where(Deal.id == deal_id)
            result = await session.execute(stmt)
            deal = result.scalar_one_or_none()
            
            if not deal:
                return
            
            # Устанавливаем таймаут
            deal.payment_timeout_at = datetime.utcnow() + timedelta(hours=timeout_hours)
            await session.commit()
        
        # Запускаем напоминания
        asyncio.create_task(self._send_reminders(deal_id, reminder_minutes, timeout_hours))
    
    async def _send_reminders(self, deal_id: int, reminder_interval: int, timeout_hours: int):
        """Отправлять напоминания"""
        from database.connection import async_session_maker
        from database.models import User
        
        elapsed = 0
        
        while elapsed < timeout_hours * 60:
            await asyncio.sleep(reminder_interval * 60)
            elapsed += reminder_interval
            
            async with async_session_maker() as session:
                # Проверяем статус сделки
                stmt = select(Deal).where(Deal.id == deal_id)
                result = await session.execute(stmt)
                deal = result.scalar_one_or_none()
                
                if not deal or deal.status != DealStatus.RECEIPT_UPLOADED:
                    break
                
                # Отправляем напоминание продавцу
                if deal.reminder_sent_at is None or \
                   (datetime.utcnow() - deal.reminder_sent_at).total_seconds() > reminder_interval * 60:
                    
                    seller_stmt = select(User).where(User.id == deal.seller_id)
                    seller_result = await session.execute(seller_stmt)
                    seller = seller_result.scalar_one_or_none()
                    
                    if seller:
                        await self.bot.send_message(
                            seller.telegram_id,
                            f"⏰ Напоминание: Покупатель загрузил чек для сделки #{deal_id}. "
                            f"Пожалуйста, подтвердите получение средств."
                        )
                        
                        deal.reminder_sent_at = datetime.utcnow()
                        await session.commit()
        
        # Если таймаут истек, открываем спор
        if elapsed >= timeout_hours * 60:
            await self._handle_timeout(deal_id)
    
    async def _handle_timeout(self, deal_id: int):
        """Обработка истечения таймаута"""
        from database.connection import async_session_maker
        from database.models import User
        
        async with async_session_maker() as session:
            stmt = select(Deal).where(Deal.id == deal_id)
            result = await session.execute(stmt)
            deal = result.scalar_one_or_none()
            
            if deal and deal.status == DealStatus.RECEIPT_UPLOADED:
                # Автоматически открываем спор
                deal.status = DealStatus.DISPUTE
                await session.commit()
                
                # Получаем пользователей
                buyer_stmt = select(User).where(User.id == deal.buyer_id)
                buyer_result = await session.execute(buyer_stmt)
                buyer = buyer_result.scalar_one_or_none()
                
                seller_stmt = select(User).where(User.id == deal.seller_id)
                seller_result = await session.execute(seller_stmt)
                seller = seller_result.scalar_one_or_none()
                
                # Уведомляем обе стороны
                if buyer:
                    await self.bot.send_message(
                        buyer.telegram_id,
                        f"⏰ Время ожидания истекло. Сделка #{deal_id} автоматически переведена в спор."
                    )
                
                if seller:
                    await self.bot.send_message(
                        seller.telegram_id,
                        f"⏰ Время ожидания истекло. Сделка #{deal_id} автоматически переведена в спор."
                    )

