"""
Обработчики профиля
"""
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database.connection import async_session_maker
from database.models import User
from utils.messages import get_profile_message
from utils.keyboards import get_main_menu_keyboard

router = Router()


@router.message(Command("profile"))
@router.callback_query(F.data == "my_profile")
async def cmd_profile(message: Message = None, callback: CallbackQuery = None):
    """Профиль пользователя"""
    user_id = (message.from_user.id if message else callback.from_user.id)
    
    async with async_session_maker() as session:
        stmt = select(User).where(User.telegram_id == user_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user:
            text = "❌ Пользователь не найден"
        else:
            user_data = {
                'first_name': user.first_name,
                'username': user.username,
                'role': user.role.value,
                'balance': user.balance,
                'lolz_username': user.lolz_username,
                'reputation_score': user.reputation_score,
                'successful_sales': user.successful_sales,
                'successful_purchases': user.successful_purchases,
                'is_verified': user.is_verified,
                'banned_until': user.banned_until
            }
            text = get_profile_message(user_data, show_balance=True)
        
        user_role = user.role.value if user else None
        
        if message:
            await message.answer(text, reply_markup=get_main_menu_keyboard(user_role))
        else:
            # Просто отправляем новое сообщение, не удаляя старое
            await callback.message.answer(text, reply_markup=get_main_menu_keyboard(user_role))
            await callback.answer()

