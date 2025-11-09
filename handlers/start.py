"""
Обработчик команды /start
"""
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from utils.keyboards import get_main_menu_keyboard
from utils.messages import get_start_message, get_terms_of_service
from database.connection import async_session_maker
from database.models import User, UserRole
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = Router()


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """Обработка команды /start"""
    # Очищаем состояние FSM
    await state.clear()
    
    user_id = message.from_user.id
    
    # Создаем или обновляем пользователя
    async with async_session_maker() as session:
        stmt = select(User).where(User.telegram_id == user_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user:
            # Создаем нового пользователя
            user = User(
                telegram_id=user_id,
                username=message.from_user.username,
                first_name=message.from_user.first_name,
                last_name=message.from_user.last_name,
                role=UserRole.BUYER
            )
            session.add(user)
            await session.commit()
        else:
            # Обновляем данные
            user.username = message.from_user.username
            user.first_name = message.from_user.first_name
            user.last_name = message.from_user.last_name
            await session.commit()
    
    await message.answer(
        get_start_message(),
        reply_markup=get_main_menu_keyboard(user.role.value if user else None)
    )


@router.callback_query(F.data == "main_menu")
async def callback_main_menu(callback: CallbackQuery, state: FSMContext):
    """Возврат в главное меню"""
    # Очищаем состояние FSM
    await state.clear()
    
    # Получаем роль пользователя
    user_id = callback.from_user.id
    async with async_session_maker() as session:
        stmt = select(User).where(User.telegram_id == user_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        user_role = user.role.value if user else None
    
    await callback.message.edit_text(
        get_start_message(),
        reply_markup=get_main_menu_keyboard(user_role)
    )
    await callback.answer()


@router.callback_query(F.data == "support")
async def callback_support(callback: CallbackQuery):
    """Поддержка"""
    # Получаем роль пользователя
    user_id = callback.from_user.id
    async with async_session_maker() as session:
        stmt = select(User).where(User.telegram_id == user_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        user_role = user.role.value if user else None
    
    from utils.messages import get_support_message
    await callback.message.edit_text(
        get_support_message(),
        reply_markup=get_main_menu_keyboard(user_role)
    )
    await callback.answer()


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext):
    """Обработка команды /menu"""
    # Очищаем состояние FSM
    await state.clear()
    
    # Получаем роль пользователя
    user_id = message.from_user.id
    async with async_session_maker() as session:
        stmt = select(User).where(User.telegram_id == user_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        user_role = user.role.value if user else None
    
    await message.answer(
        get_start_message(),
        reply_markup=get_main_menu_keyboard(user_role)
    )


@router.message(Command("terms"))
async def cmd_terms(message: Message):
    """Условия использования"""
    await message.answer(get_terms_of_service())

