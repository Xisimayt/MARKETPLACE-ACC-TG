"""
Обработчики споров
"""
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database.connection import async_session_maker
from database.models import Deal, Dispute, DisputeStatus, DealStatus, User
from utils.messages import get_dispute_opened_message
from config import settings

router = Router()


@router.callback_query(F.data.startswith("open_dispute_"))
async def callback_open_dispute(callback: CallbackQuery, state: FSMContext):
    """Открыть спор"""
    deal_id = int(callback.data.split("_")[2])
    user_id = callback.from_user.id
    
    async with async_session_maker() as session:
        # Получаем сделку
        deal_stmt = select(Deal).where(Deal.id == deal_id)
        deal_result = await session.execute(deal_stmt)
        deal = deal_result.scalar_one_or_none()
        
        if not deal:
            await callback.answer("Сделка не найдена", show_alert=True)
            return
        
        # Проверяем права
        user_stmt = select(User).where(User.telegram_id == user_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user or (deal.buyer_id != user.id and deal.seller_id != user.id):
            await callback.answer("У вас нет прав для открытия спора", show_alert=True)
            return
        
        # Проверяем, нет ли уже спора
        dispute_stmt = select(Dispute).where(Dispute.deal_id == deal_id)
        dispute_result = await session.execute(dispute_stmt)
        existing_dispute = dispute_result.scalar_one_or_none()
        
        if existing_dispute:
            await callback.answer("Спор уже открыт", show_alert=True)
            return
        
        await callback.message.edit_text(
            "⚖️ <b>Открытие спора</b>\n\n"
            "Опишите проблему подробно:\n"
            "• Что произошло?\n"
            "• Почему вы считаете, что сделка несправедлива?\n"
            "• Приложите доказательства (если есть)"
        )
        
        await state.update_data(deal_id=deal_id, user_id=user.id)
        await state.set_state("dispute_description")
        await callback.answer()


@router.message(F.state == "dispute_description")
async def process_dispute_description(message: Message, state: FSMContext, bot: Bot):
    """Обработка описания спора"""
    description = message.text.strip()
    data = await state.get_data()
    deal_id = data.get('deal_id')
    initiator_id = data.get('user_id')
    
    if len(description) < 10:
        await message.answer("❌ Описание слишком короткое. Опишите проблему подробнее:")
        return
    
    async with async_session_maker() as session:
        # Получаем сделку
        deal_stmt = select(Deal).where(Deal.id == deal_id)
        deal_result = await session.execute(deal_stmt)
        deal = deal_result.scalar_one_or_none()
        
        if not deal:
            await message.answer("Сделка не найдена")
            await state.clear()
            return
        
        # Создаем спор
        dispute = Dispute(
            deal_id=deal_id,
            initiator_id=initiator_id,
            description=description,
            status=DisputeStatus.OPEN
        )
        session.add(dispute)
        
        # Обновляем статус сделки
        deal.status = DealStatus.DISPUTE
        await session.commit()
        await session.refresh(dispute)
        
        # Уведомляем админов
        for admin_id in settings.ADMIN_IDS:
            try:
                await bot.send_message(
                    admin_id,
                    f"⚖️ <b>Новый спор</b>\n\n"
                    f"ID спора: #{dispute.id}\n"
                    f"ID сделки: #{deal_id}\n"
                    f"Инициатор: {message.from_user.username or message.from_user.id}\n\n"
                    f"Описание:\n{description}"
                )
            except:
                pass
        
        # Уведомляем вторую сторону
        other_user_id = deal.seller_id if initiator_id == deal.buyer_id else deal.buyer_id
        other_user_stmt = select(User).where(User.id == other_user_id)
        other_user_result = await session.execute(other_user_stmt)
        other_user = other_user_result.scalar_one_or_none()
        
        if other_user:
            await bot.send_message(
                other_user.telegram_id,
                f"⚖️ <b>Открыт спор по сделке #{deal_id}</b>\n\n"
                f"Описание:\n{description}\n\n"
                f"Модератор рассмотрит спор в ближайшее время."
            )
        
        await message.answer(get_dispute_opened_message(dispute.id))
        await state.clear()

