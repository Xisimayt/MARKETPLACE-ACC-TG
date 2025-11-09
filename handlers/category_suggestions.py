"""
Обработчики для предложения категорий
"""
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy import select
from database.connection import async_session_maker
from database.models import User, Category, CategorySuggestion
from config import settings

router = Router()


class SuggestCategoryStates(StatesGroup):
    """Состояния для предложения категории"""
    name_ru = State()
    icon = State()
    description = State()


@router.callback_query(F.data == "suggest_category")
async def callback_suggest_category(callback: CallbackQuery, state: FSMContext):
    """Начать предложение категории"""
    await callback.message.edit_text(
        "💡 <b>Предложить категорию</b>\n\n"
        "Вы можете предложить новую категорию для добавления в каталог.\n\n"
        "Введите название категории на русском языке:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="buy_account")]
        ])
    )
    await state.set_state(SuggestCategoryStates.name_ru)
    await callback.answer()


def transliterate(text: str) -> str:
    """Транслитерация русского текста в латиницу"""
    translit_map = {
        'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo',
        'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
        'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
        'ф': 'f', 'х': 'h', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'sch',
        'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
        'А': 'A', 'Б': 'B', 'В': 'V', 'Г': 'G', 'Д': 'D', 'Е': 'E', 'Ё': 'Yo',
        'Ж': 'Zh', 'З': 'Z', 'И': 'I', 'Й': 'Y', 'К': 'K', 'Л': 'L', 'М': 'M',
        'Н': 'N', 'О': 'O', 'П': 'P', 'Р': 'R', 'С': 'S', 'Т': 'T', 'У': 'U',
        'Ф': 'F', 'Х': 'H', 'Ц': 'Ts', 'Ч': 'Ch', 'Ш': 'Sh', 'Щ': 'Sch',
        'Ъ': '', 'Ы': 'Y', 'Ь': '', 'Э': 'E', 'Ю': 'Yu', 'Я': 'Ya'
    }
    
    result = ''
    for char in text:
        if char in translit_map:
            result += translit_map[char]
        elif char.isalnum() or char in ['_', '-']:
            result += char.lower()
        elif char == ' ':
            result += '_'
    
    # Убираем множественные подчеркивания
    while '__' in result:
        result = result.replace('__', '_')
    
    # Убираем подчеркивания в начале и конце
    result = result.strip('_')
    
    return result.lower() if result else 'category'


async def generate_category_name(name_ru: str, session) -> str:
    """Генерирует уникальное системное название категории"""
    # Пробуем транслитерацию
    base_name = transliterate(name_ru)
    
    # Если транслитерация пустая или слишком короткая, используем sc1, sc2 и т.д.
    if not base_name or len(base_name) < 2:
        counter = 1
        while True:
            name = f"sc{counter}"
            stmt = select(Category).where(Category.name == name)
            result = await session.execute(stmt)
            if not result.scalar_one_or_none():
                return name
            counter += 1
    
    # Проверяем, не существует ли уже такая категория
    stmt = select(Category).where(Category.name == base_name)
    result = await session.execute(stmt)
    if not result.scalar_one_or_none():
        return base_name
    
    # Если существует, добавляем номер
    counter = 1
    while True:
        name = f"{base_name}_{counter}"
        stmt = select(Category).where(Category.name == name)
        result = await session.execute(stmt)
        if not result.scalar_one_or_none():
            return name
        counter += 1


@router.message(SuggestCategoryStates.name_ru)
async def process_category_name_ru(message: Message, state: FSMContext):
    """Обработка названия категории на русском"""
    if not message.text:
        await message.answer("❌ Пожалуйста, введите название категории на русском:")
        return
    
    name_ru = message.text.strip()
    
    if len(name_ru) < 2:
        await message.answer("❌ Название слишком короткое. Минимум 2 символа:")
        return
    
    await state.update_data(name_ru=name_ru)
    
    await message.answer(
        f"✅ Название: <b>{name_ru}</b>\n\n"
        "Введите emoji для категории (или отправьте '-' чтобы пропустить):\n"
        "Например: 🎮, 📱, 💬",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Отмена", callback_data="cancel_suggest_category")]
        ])
    )
    await state.set_state(SuggestCategoryStates.icon)


@router.message(SuggestCategoryStates.icon)
async def process_category_icon(message: Message, state: FSMContext):
    """Обработка иконки категории"""
    icon = None
    if message.text and message.text.strip() != "-":
        icon = message.text.strip()[:10]  # Максимум 10 символов
    
    await state.update_data(icon=icon)
    
    await message.answer(
        f"✅ Иконка: {icon if icon else 'не указана'}\n\n"
        "Введите описание или обоснование для категории (или отправьте '-' чтобы пропустить):\n"
        "Например: 'Аккаунты для популярной игры'",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Отмена", callback_data="cancel_suggest_category")]
        ])
    )
    await state.set_state(SuggestCategoryStates.description)


@router.message(SuggestCategoryStates.description)
async def process_category_description(message: Message, state: FSMContext, bot: Bot):
    """Обработка описания и создание предложения"""
    description = None
    if message.text and message.text.strip() != "-":
        description = message.text.strip()
    
    data = await state.get_data()
    user_id = message.from_user.id
    
    async with async_session_maker() as session:
        # Получаем пользователя
        user_stmt = select(User).where(User.telegram_id == user_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await message.answer("Ошибка: пользователь не найден")
            await state.clear()
            return
        
        # Генерируем системное название автоматически
        name_ru = data.get('name_ru')
        name = await generate_category_name(name_ru, session)
        
        # Создаем предложение
        suggestion = CategorySuggestion(
            user_id=user.id,
            name=name,
            name_ru=name_ru,
            icon=data.get('icon'),
            description=description,
            status="pending"
        )
        session.add(suggestion)
        await session.commit()
        await session.refresh(suggestion)
        
        # Уведомляем админов
        for admin_id in settings.ADMIN_IDS:
            try:
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [
                        InlineKeyboardButton(text="✅ Принять", callback_data=f"approve_category_{suggestion.id}"),
                        InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_category_{suggestion.id}")
                    ]
                ])
                
                await bot.send_message(
                    admin_id,
                    f"💡 <b>Новое предложение категории</b>\n\n"
                    f"ID: #{suggestion.id}\n"
                    f"Пользователь: @{user.username or user.telegram_id}\n"
                    f"Название (RU): <b>{suggestion.name_ru}</b>\n"
                    f"Название (EN): <b>{suggestion.name}</b>\n"
                    f"Иконка: {suggestion.icon or 'не указана'}\n"
                    f"Описание: {suggestion.description or 'не указано'}\n\n"
                    f"Выберите действие:",
                    reply_markup=keyboard
                )
            except Exception as e:
                print(f"Ошибка отправки уведомления админу {admin_id}: {e}")
        
        await message.answer(
            f"✅ <b>Предложение отправлено!</b>\n\n"
            f"Ваше предложение категории <b>{data.get('name_ru')}</b> отправлено на рассмотрение.\n"
            f"Мы уведомим вас о результате."
        )
        await state.clear()


@router.callback_query(F.data == "cancel_suggest_category")
async def callback_cancel_suggest_category(callback: CallbackQuery, state: FSMContext):
    """Отмена предложения категории"""
    await state.clear()
    await callback.message.edit_text("❌ Предложение категории отменено.")
    await callback.answer()


@router.callback_query(F.data.startswith("approve_category_"))
async def callback_approve_category(callback: CallbackQuery, bot: Bot):
    """Админ одобряет предложение категории"""
    # Проверяем, является ли пользователь админом
    if callback.from_user.id not in settings.ADMIN_IDS:
        await callback.answer("У вас нет прав для этого действия", show_alert=True)
        return
    
    suggestion_id = int(callback.data.split("_")[2])
    
    async with async_session_maker() as session:
        # Получаем предложение
        stmt = select(CategorySuggestion).where(CategorySuggestion.id == suggestion_id)
        result = await session.execute(stmt)
        suggestion = result.scalar_one_or_none()
        
        if not suggestion:
            await callback.answer("Предложение не найдено", show_alert=True)
            return
        
        if suggestion.status != "pending":
            await callback.answer("Это предложение уже обработано", show_alert=True)
            return
        
        # Проверяем, не существует ли уже такая категория
        cat_stmt = select(Category).where(Category.name == suggestion.name)
        cat_result = await session.execute(cat_stmt)
        existing_category = cat_result.scalar_one_or_none()
        
        if existing_category:
            # Получаем ID пользователя из БД по telegram_id
            admin_stmt = select(User).where(User.telegram_id == callback.from_user.id)
            admin_result = await session.execute(admin_stmt)
            admin_user = admin_result.scalar_one_or_none()
            
            suggestion.status = "rejected"
            suggestion.admin_id = admin_user.id if admin_user else None
            from datetime import datetime
            suggestion.processed_at = datetime.utcnow()
            await session.commit()
            await callback.answer("Категория с таким названием уже существует", show_alert=True)
            return
        
        # Создаем категорию
        category = Category(
            name=suggestion.name,
            name_ru=suggestion.name_ru,
            icon=suggestion.icon,
            description=suggestion.description,
            is_active=True
        )
        session.add(category)
        
        # Обновляем предложение
        # Получаем ID пользователя из БД по telegram_id
        admin_stmt = select(User).where(User.telegram_id == callback.from_user.id)
        admin_result = await session.execute(admin_stmt)
        admin_user = admin_result.scalar_one_or_none()
        
        suggestion.status = "approved"
        suggestion.admin_id = admin_user.id if admin_user else None  # Используем внутренний ID пользователя, а не telegram_id
        from datetime import datetime
        suggestion.processed_at = datetime.utcnow()
        
        await session.commit()
        await session.refresh(category)
        
        # Уведомляем пользователя
        try:
            await bot.send_message(
                suggestion.user.telegram_id,
                f"✅ <b>Ваше предложение одобрено!</b>\n\n"
                f"Категория <b>{suggestion.name_ru}</b> добавлена в каталог.\n"
                f"Спасибо за ваше предложение!"
            )
        except:
            pass
        
        await callback.message.edit_text(
            f"✅ <b>Категория одобрена и добавлена</b>\n\n"
            f"ID категории: #{category.id}\n"
            f"Название: <b>{category.name_ru}</b>\n"
            f"Системное название: <b>{category.name}</b>"
        )
        await callback.answer("Категория добавлена!")


@router.callback_query(F.data.startswith("reject_category_"))
async def callback_reject_category(callback: CallbackQuery, bot: Bot):
    """Админ отклоняет предложение категории"""
    # Проверяем, является ли пользователь админом
    if callback.from_user.id not in settings.ADMIN_IDS:
        await callback.answer("У вас нет прав для этого действия", show_alert=True)
        return
    
    suggestion_id = int(callback.data.split("_")[2])
    
    async with async_session_maker() as session:
        # Получаем предложение
        stmt = select(CategorySuggestion).where(CategorySuggestion.id == suggestion_id)
        result = await session.execute(stmt)
        suggestion = result.scalar_one_or_none()
        
        if not suggestion:
            await callback.answer("Предложение не найдено", show_alert=True)
            return
        
        if suggestion.status != "pending":
            await callback.answer("Это предложение уже обработано", show_alert=True)
            return
        
        # Обновляем предложение
        # Получаем ID пользователя из БД по telegram_id
        admin_stmt = select(User).where(User.telegram_id == callback.from_user.id)
        admin_result = await session.execute(admin_stmt)
        admin_user = admin_result.scalar_one_or_none()
        
        suggestion.status = "rejected"
        suggestion.admin_id = admin_user.id if admin_user else None  # Используем внутренний ID пользователя, а не telegram_id
        from datetime import datetime
        suggestion.processed_at = datetime.utcnow()
        
        await session.commit()
        
        # Уведомляем пользователя
        try:
            await bot.send_message(
                suggestion.user.telegram_id,
                f"❌ <b>Ваше предложение отклонено</b>\n\n"
                f"К сожалению, категория <b>{suggestion.name_ru}</b> не была добавлена.\n"
                f"Спасибо за ваше предложение!"
            )
        except:
            pass
        
        await callback.message.edit_text(
            f"❌ <b>Предложение отклонено</b>\n\n"
            f"Категория <b>{suggestion.name_ru}</b> не была добавлена."
        )
        await callback.answer("Предложение отклонено")

