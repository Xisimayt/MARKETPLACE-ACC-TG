"""
Обработчики для продавца
"""
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database.connection import async_session_maker
from database.models import (
    User, Listing, Deal, Category, ListingStatus, DealStatus, UserRole
)
from utils.keyboards import get_listing_keyboard, get_categories_keyboard, get_main_menu_keyboard
from utils.messages import get_listing_created_message, get_seller_confirmation_success
from utils.validation import (
    validate_payment_requisites, validate_price, validate_title
)
from services.file_storage import file_storage
from services.reputation import reputation_service
from utils.encryption import encrypt_account_data, get_encryption_service
from config import settings
from datetime import datetime
import json

router = Router()


class CreateListingStates(StatesGroup):
    """Состояния для создания лота"""
    title = State()
    category = State()
    price = State()
    currency = State()
    description = State()
    media = State()
    account_data = State()
    email = State()
    email_password = State()


@router.callback_query(F.data == "sell_account")
async def callback_sell_account(callback: CallbackQuery, state: FSMContext):
    """Начать создание лота"""
    # Сначала показываем категории
    async with async_session_maker() as session:
        stmt = select(Category).where(Category.is_active == True)
        result = await session.execute(stmt)
        categories = result.scalars().all()
        
        categories_data = [
            {
                'id': cat.id,
                'name_ru': cat.name_ru,
                'icon': cat.icon or '📁'
            }
            for cat in categories
        ]
        
        # Сохраняем список категорий в FSM для пагинации
        await state.update_data(all_categories=categories_data)
        
        keyboard = get_categories_keyboard(categories_data, page=0)
        
        await callback.message.edit_text(
            "📢 <b>Создание нового лота</b>\n\n"
            "🎯 Выберите категорию для вашего товара:",
            reply_markup=keyboard
        )
        await state.set_state(CreateListingStates.category)
        await callback.answer()


@router.callback_query(F.data.startswith("categories_page_"), CreateListingStates.category)
async def callback_categories_page(callback: CallbackQuery, state: FSMContext):
    """Обработка пагинации категорий при создании лота"""
    page = int(callback.data.split("_")[2])
    
    data = await state.get_data()
    categories_data = data.get('all_categories', [])
    
    if not categories_data:
        # Если список категорий не сохранен, загружаем заново
        async with async_session_maker() as session:
            stmt = select(Category).where(Category.is_active == True)
            result = await session.execute(stmt)
            categories = result.scalars().all()
            
            categories_data = [
                {
                    'id': cat.id,
                    'name_ru': cat.name_ru,
                    'icon': cat.icon or '📁'
                }
                for cat in categories
            ]
            await state.update_data(all_categories=categories_data)
    
    keyboard = get_categories_keyboard(categories_data, page=page)
    
    try:
        await callback.message.edit_text(
            "📢 <b>Создание нового лота</b>\n\n"
            "🎯 Выберите категорию для вашего товара:",
            reply_markup=keyboard
        )
    except:
        await callback.message.answer(
            "📢 <b>Создание нового лота</b>\n\n"
            "🎯 Выберите категорию для вашего товара:",
            reply_markup=keyboard
        )
    
    await callback.answer()


@router.message(CreateListingStates.title)
async def process_title(message: Message, state: FSMContext):
    """Обработка заголовка"""
    # Игнорируем команды
    if message.text and message.text.startswith("/"):
        return
    
    if not message.text:
        await message.answer("❌ Пожалуйста, введите текстовое название:")
        return
    
    title = message.text.strip()
    is_valid, error = validate_title(title)
    
    if not is_valid:
        await message.answer(f"❌ {error}\n\nПопробуйте еще раз:")
        return
    
    await state.update_data(title=title)
    
    # Получаем данные категории для красивого сообщения
    data = await state.get_data()
    category_name = data.get("category_name", "Категория")
    category_icon = "📁"
    
    # Пытаемся найти иконку категории
    async with async_session_maker() as session:
        category_id = data.get("category_id")
        if category_id:
            cat_stmt = select(Category).where(Category.id == category_id)
            cat_result = await session.execute(cat_stmt)
            category = cat_result.scalar_one_or_none()
            if category and category.icon:
                category_icon = category.icon
    
    await message.answer(
        f"✅ Название сохранено!\n\n"
        f"📦 {category_icon} {category_name}\n"
        f"📝 {title}\n\n"
        f"💰 Введите цену в рублях (только число):"
    )
    await state.set_state(CreateListingStates.price)


@router.callback_query(F.data.startswith("category_"), CreateListingStates.category)
async def process_category(callback: CallbackQuery, state: FSMContext):
    """Обработка выбора категории"""
    # Проверяем, что это не пагинация
    if "page" in callback.data:
        await callback.answer()
        return
    
    try:
        category_id = int(callback.data.split("_")[1])
    except (ValueError, IndexError):
        await callback.answer("Ошибка: неверный формат категории", show_alert=True)
        return
    
    # Получаем название категории для отображения
    async with async_session_maker() as session:
        cat_stmt = select(Category).where(Category.id == category_id)
        cat_result = await session.execute(cat_stmt)
        category = cat_result.scalar_one_or_none()
        
        if not category:
            await callback.answer("Категория не найдена", show_alert=True)
            return
        
        category_name = category.name_ru
        category_icon = category.icon if category.icon else "📁"
    
    await state.update_data(category_id=category_id, category_name=category_name)
    
    try:
        await callback.message.edit_text(
            f"✅ Категория выбрана: {category_icon} {category_name}\n\n"
            "✍️ Теперь введите название вашего лота:\n"
            "💡 Минимум 5 символов",
            reply_markup=None
        )
    except:
        await callback.message.answer(
            f"✅ Категория выбрана: {category_icon} {category_name}\n\n"
            "✍️ Теперь введите название вашего лота:\n"
            "💡 Минимум 5 символов"
        )
    
    await state.set_state(CreateListingStates.title)
    await callback.answer(f"Выбрана категория: {category_name}")


@router.message(CreateListingStates.price)
async def process_price(message: Message, state: FSMContext):
    """Обработка цены"""
    # Игнорируем команды
    if message.text and message.text.startswith("/"):
        return
    
    if not message.text:
        await message.answer("❌ Пожалуйста, введите числовое значение цены:")
        return
    
    price_str = message.text.strip()
    is_valid, price = validate_price(price_str)
    
    if not is_valid:
        await message.answer("❌ Неверный формат цены. Введите число в рублях (например: 2500):")
        return
    
    # Сохраняем цену в рублях
    await state.update_data(price_rub=price, price=price)
    
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="₽ RUB", callback_data="currency_RUB"),
            InlineKeyboardButton(text="$ USD", callback_data="currency_USD")
        ],
        [
            InlineKeyboardButton(text="🪙 USDT", callback_data="currency_USDT"),
            InlineKeyboardButton(text="€ EUR", callback_data="currency_EUR")
        ]
    ])
    
    await message.answer(
        f"✅ Цена сохранена: {price:.2f} ₽\n\n"
        "Выберите валюту для отображения цены:",
        reply_markup=keyboard
    )
    await state.set_state(CreateListingStates.currency)


@router.callback_query(F.data.startswith("currency_"), CreateListingStates.currency)
async def process_currency(callback: CallbackQuery, state: FSMContext):
    """Обработка валюты"""
    currency = callback.data.split("_")[1]
    
    # Получаем цену в рублях
    data = await state.get_data()
    price_rub = data.get("price_rub", data.get("price", 0))
    
    # Конвертируем в выбранную валюту
    from utils.currency import convert_currency, format_price, get_currency_symbol
    
    if currency != "RUB":
        converted_price = await convert_currency(price_rub, "RUB", currency)
        if converted_price is None:
            await callback.answer("❌ Ошибка конвертации валюты", show_alert=True)
            return
    else:
        converted_price = price_rub
    
    # Сохраняем цену в выбранной валюте и исходную цену в рублях
    await state.update_data(
        currency=currency,
        price=converted_price,
        price_rub=price_rub
    )
    
    # Формируем сообщение с конвертированной ценой
    price_text = format_price(converted_price, currency)
    rub_text = f"{price_rub:.2f} ₽"
    
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💳 Карта", callback_data="payment_type_card"),
            InlineKeyboardButton(text="🪙 USDT", callback_data="payment_type_usdt")
        ],
        [
            InlineKeyboardButton(text="💜 ЮMoney", callback_data="payment_type_yumoney"),
            InlineKeyboardButton(text="📱 Digital", callback_data="payment_type_digital")
        ],
        [
            InlineKeyboardButton(text="➕ Другое", callback_data="payment_type_other")
        ]
    ])
    
    currency_name = {
        "RUB": "Российский рубль",
        "USD": "Доллар США",
        "EUR": "Евро",
        "USDT": "USDT"
    }.get(currency, currency)
    
    await callback.message.edit_text(
        f"✅ Валюта выбрана: {currency_name}\n\n"
        f"💰 Цена: {price_text} ({rub_text})\n\n"
        f"📝 Теперь введите описание аккаунта (что входит, привязки, 2FA и т.д.):\n"
        f"Или отправьте /skip чтобы пропустить"
    )
    await state.set_state(CreateListingStates.description)
    await callback.answer()




@router.message(CreateListingStates.description)
async def process_description(message: Message, state: FSMContext):
    """Обработка описания"""
    if message.text and message.text.strip() == "/skip":
        description = None
    else:
        description = message.text.strip() if message.text else None
    
    await state.update_data(description=description)
    
    await message.answer(
        "✅ Описание сохранено!\n\n"
        "Загрузите скриншот/видео аккаунта (минимум 1 файл):\n"
        "Можно отправить несколько файлов подряд."
    )
    await state.update_data(media=[])
    await state.set_state(CreateListingStates.media)


@router.message(CreateListingStates.media, F.photo | F.video | F.document)
async def process_media(message: Message, state: FSMContext, bot: Bot):
    """Обработка медиа"""
    data = await state.get_data()
    media_list = data.get('media', [])
    
    file_id = None
    if message.photo:
        file_id = message.photo[-1].file_id
    elif message.video:
        file_id = message.video.file_id
    elif message.document:
        file_id = message.document.file_id
    
    if file_id:
        media_list.append(file_id)
        await state.update_data(media=media_list)
        
        if len(media_list) == 1:
            await message.answer(
                f"✅ Медиа загружено (1 файл)\n\n"
                "Можете загрузить еще или отправьте /done для завершения"
            )
        else:
            await message.answer(
                f"✅ Медиа загружено ({len(media_list)} файлов)\n\n"
                "Можете загрузить еще или отправьте /done для завершения"
            )


@router.message(CreateListingStates.media, F.text == "/done")
async def process_media_done(message: Message, state: FSMContext, bot: Bot):
    """Завершение загрузки медиа"""
    data = await state.get_data()
    media_list = data.get('media', [])
    
    if not media_list:
        await message.answer("❌ Необходимо загрузить хотя бы один файл. Загрузите скриншот:")
        return
    
    await message.answer(
        "✅ Медиа сохранено!\n\n"
        "Теперь введите данные аккаунта, которые будут переданы покупателю:\n"
        "Формат: логин и пароль (каждое с новой строки)\n"
        "Пример:\n"
        "login: myaccount@email.com\n"
        "password: MySecurePassword123"
    )
    await state.set_state(CreateListingStates.account_data)


@router.message(CreateListingStates.account_data)
async def process_account_data(message: Message, state: FSMContext, bot: Bot):
    """Обработка данных аккаунта"""
    account_text = message.text.strip()
    
    # Парсим логин и пароль
    login = None
    password = None
    
    for line in account_text.split('\n'):
        line = line.strip()
        if line.startswith('login:') or line.startswith('Login:'):
            login = line.split(':', 1)[1].strip()
        elif line.startswith('password:') or line.startswith('Password:'):
            password = line.split(':', 1)[1].strip()
    
    if not login or not password:
        await message.answer(
            "❌ Неверный формат. Используйте:\n"
            "login: ваш_логин\n"
            "password: ваш_пароль"
        )
        return
    
    # Сохраняем данные аккаунта
    data = await state.get_data()
    data['account_login'] = login
    data['account_password'] = password
    await state.update_data(**data)
    
    # Запрашиваем почту
    await message.answer(
        "✅ Данные аккаунта сохранены!\n\n"
        "📧 Введите почту от аккаунта:\n"
        "Если почты нет или не требуется, введите: -"
    )
    await state.set_state(CreateListingStates.email)


@router.message(CreateListingStates.email)
async def process_email(message: Message, state: FSMContext):
    """Обработка почты"""
    # Игнорируем команды
    if message.text and message.text.startswith("/"):
        return
    
    if not message.text:
        await message.answer("❌ Пожалуйста, введите почту или '-' если почты нет:")
        return
    
    email = message.text.strip()
    
    # Если пользователь ввел "-", значит почты нет
    if email == "-":
        email = None
    
    data = await state.get_data()
    data['email'] = email
    await state.update_data(**data)
    
    # Запрашиваем пароль от почты
    await message.answer(
        "✅ Почта сохранена!\n\n"
        "🔐 Введите пароль от почты:\n"
        "Если пароля нет или не требуется, введите: -"
    )
    await state.set_state(CreateListingStates.email_password)


@router.message(CreateListingStates.email_password)
async def process_email_password(message: Message, state: FSMContext, bot: Bot):
    """Обработка пароля от почты и создание лота"""
    # Игнорируем команды
    if message.text and message.text.startswith("/"):
        return
    
    if not message.text:
        await message.answer("❌ Пожалуйста, введите пароль от почты или '-' если пароля нет:")
        return
    
    email_password = message.text.strip()
    
    # Если пользователь ввел "-", значит пароля нет
    if email_password == "-":
        email_password = None
    
    # Сохраняем пароль от почты
    data = await state.get_data()
    data['email_password'] = email_password
    await state.update_data(**data)
    
    # Теперь создаем лот (без реквизитов - все через баланс бота)
    seller_id = message.from_user.id
    
    async with async_session_maker() as session:
        # Получаем пользователя
        user_stmt = select(User).where(User.telegram_id == seller_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await message.answer("Ошибка: пользователь не найден")
            await state.clear()
            return
        
        # Шифруем данные аккаунта
        account_data_encrypted = encrypt_account_data(
            data.get('account_login'),
            data.get('account_password'),
            data.get('description', '')
        )
        
        # Шифруем почту и пароль от почты
        encryption_service = get_encryption_service()
        
        email_encrypted = None
        email_password_encrypted = None
        
        if data.get('email'):
            email_encrypted = encryption_service.encrypt(data.get('email'))
        if data.get('email_password'):
            email_password_encrypted = encryption_service.encrypt(data.get('email_password'))
        
        # Сохраняем медиа
        media_urls = []
        for idx, file_id in enumerate(data.get('media', [])):
            url = await file_storage.save_listing_media(file_id, bot, 0, idx)
            if url:
                media_urls.append(file_id)
        
        # Создаем лот (без payment_requisites)
        listing = Listing(
            seller_id=user.id,
            category_id=data.get('category_id'),
            title=data.get('title'),
            description=data.get('description'),
            price=data.get('price'),
            currency=data.get('currency'),
            media_urls=media_urls,
            status=ListingStatus.MODERATION,
            account_data_encrypted=account_data_encrypted,
            email_encrypted=email_encrypted,
            email_password_encrypted=email_password_encrypted
        )
        
        session.add(listing)
        await session.commit()
        await session.refresh(listing)
        
        # Получаем категорию для сообщения
        cat_stmt = select(Category).where(Category.id == listing.category_id)
        cat_result = await session.execute(cat_stmt)
        category = cat_result.scalar_one_or_none()
        
        # Уведомляем админов о новом лоте на модерации
        for admin_id in settings.ADMIN_IDS:
            try:
                await bot.send_message(
                    admin_id,
                    f"📋 <b>Новый лот на модерации</b>\n\n"
                    f"ID: #{listing.id}\n"
                    f"Название: {listing.title}\n"
                    f"Категория: {category.name_ru if category else 'Неизвестно'}\n"
                    f"Продавец: @{user.username or user.telegram_id}\n\n"
                    f"Используйте /admin → 📋 Лоты на модерации для просмотра."
                )
            except:
                pass
        
        await message.answer(
            get_listing_created_message(
                listing.id,
                category.name_ru if category else "Неизвестно"
            )
        )
        await state.clear()


@router.callback_query(F.data.startswith("seller_confirm_"))
async def callback_seller_confirm(callback: CallbackQuery, bot: Bot):
    """Продавец подтверждает получение средств"""
    deal_id = int(callback.data.split("_")[2])
    seller_id = callback.from_user.id
    
    async with async_session_maker() as session:
        # Получаем сделку
        deal_stmt = select(Deal).where(Deal.id == deal_id)
        deal_result = await session.execute(deal_stmt)
        deal = deal_result.scalar_one_or_none()
        
        if not deal:
            await callback.answer("Сделка не найдена", show_alert=True)
            return
        
        # Проверяем права
        user_stmt = select(User).where(User.telegram_id == seller_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user or deal.seller_id != user.id:
            await callback.answer("У вас нет прав для этого действия", show_alert=True)
            return
        
        if deal.status != DealStatus.RECEIPT_UPLOADED:
            await callback.answer("Сделка не в ожидании подтверждения", show_alert=True)
            return
        
        # Получаем лот и данные аккаунта
        listing_stmt = select(Listing).where(Listing.id == deal.listing_id)
        listing_result = await session.execute(listing_stmt)
        listing = listing_result.scalar_one_or_none()
        
        if not listing:
            await callback.answer("Лот не найден", show_alert=True)
            return
        
        # Расшифровываем и отправляем данные покупателю
        from utils.encryption import decrypt_account_data, get_encryption_service
        
        account_data = decrypt_account_data(listing.account_data_encrypted)
        encryption_service = get_encryption_service()
        
        # Расшифровываем почту и пароль от почты
        email = None
        email_password = None
        
        if listing.email_encrypted:
            try:
                email = encryption_service.decrypt(listing.email_encrypted)
            except:
                pass
        
        if listing.email_password_encrypted:
            try:
                email_password = encryption_service.decrypt(listing.email_password_encrypted)
            except:
                pass
        
        buyer_user_stmt = select(User).where(User.id == deal.buyer_id)
        buyer_user_result = await session.execute(buyer_user_stmt)
        buyer_user = buyer_user_result.scalar_one_or_none()
        
        if buyer_user:
            message_text = (
                f"✅ <b>Данные аккаунта</b>\n\n"
                f"Логин: <code>{account_data.get('login', '')}</code>\n"
                f"Пароль: <code>{account_data.get('password', '')}</code>\n"
            )
            
            if email:
                message_text += f"\n📧 Почта: <code>{email}</code>\n"
            if email_password:
                message_text += f"🔐 Пароль от почты: <code>{email_password}</code>\n"
            
            message_text += f"\nСделка #{deal_id} завершена."
            
            await bot.send_message(
                buyer_user.telegram_id,
                message_text
            )
            
            # Просим оставить отзыв
            from utils.keyboards import get_review_keyboard
            await bot.send_message(
                buyer_user.telegram_id,
                "Пожалуйста, оставьте отзыв о сделке:",
                reply_markup=get_review_keyboard(deal_id)
            )
        
        # Убрали систему эскроу и комиссию - прямые переводы
        deal.escrow_status = "completed"
        
        # Обновляем сделку
        deal.status = DealStatus.CONFIRMED
        deal.seller_confirmed_at = datetime.utcnow()
        deal.buyer_received_at = datetime.utcnow()
        deal.closed_at = datetime.utcnow()
        
        # Убрали уведомления админу - теперь прямые переводы без эскроу
        
        # Обновляем счетчики
        await reputation_service.update_successful_deals(deal.seller_id, True, session)
        await reputation_service.update_successful_deals(deal.buyer_id, False, session)
        
        # Помечаем лот как проданный
        listing.status = ListingStatus.SOLD
        await session.commit()
        
        # Убрали уведомления админу о комиссии - теперь прямые переводы без комиссии
        
        await callback.message.edit_text(get_seller_confirmation_success())
        await callback.answer("✅ Подтверждено!")


@router.callback_query(F.data.startswith("seller_reject_"))
async def callback_seller_reject(callback: CallbackQuery, state: FSMContext):
    """Продавец отклоняет оплату"""
    deal_id = int(callback.data.split("_")[2])
    
    await callback.message.edit_text(
        "❌ <b>Отклонение оплаты</b>\n\n"
        "Введите причину отклонения:"
    )
    
    await state.update_data(deal_id=deal_id)
    await state.set_state("seller_reject_reason")
    await callback.answer()


@router.message(F.state == "seller_reject_reason")
async def process_reject_reason(message: Message, state: FSMContext, bot: Bot):
    """Обработка причины отклонения"""
    reason = message.text.strip()
    data = await state.get_data()
    deal_id = data.get('deal_id')
    seller_id = message.from_user.id
    
    async with async_session_maker() as session:
        deal_stmt = select(Deal).where(Deal.id == deal_id)
        deal_result = await session.execute(deal_stmt)
        deal = deal_result.scalar_one_or_none()
        
        if not deal:
            await message.answer("Сделка не найдена")
            await state.clear()
            return
        
        user_stmt = select(User).where(User.telegram_id == seller_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user or deal.seller_id != user.id:
            await message.answer("Ошибка доступа")
            await state.clear()
            return
        
        # Обновляем сделку
        deal.status = DealStatus.REJECTED
        deal.seller_rejected_at = datetime.utcnow()
        deal.seller_rejection_reason = reason
        await session.commit()
        
        # Уведомляем покупателя
        buyer_user_stmt = select(User).where(User.id == deal.buyer_id)
        buyer_user_result = await session.execute(buyer_user_stmt)
        buyer_user = buyer_user_result.scalar_one_or_none()
        
        if buyer_user:
            from utils.keyboards import get_dispute_keyboard
            from utils.messages import get_deal_rejected_message
            
            await bot.send_message(
                buyer_user.telegram_id,
                get_deal_rejected_message(reason),
                reply_markup=get_dispute_keyboard(deal_id)
            )
        
        await message.answer(
            "✅ Отклонение отправлено покупателю.\n"
            "Спор может быть открыт для модерации."
        )
        await state.clear()


@router.callback_query(F.data == "my_listings")
async def callback_my_listings(callback: CallbackQuery):
    """Мои лоты продавца"""
    seller_id = callback.from_user.id
    
    async with async_session_maker() as session:
        # Получаем пользователя
        user_stmt = select(User).where(User.telegram_id == seller_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await callback.answer("Пользователь не найден", show_alert=True)
            return
        
        # Получаем все лоты продавца
        stmt = select(Listing).where(
            Listing.seller_id == user.id
        ).order_by(Listing.created_at.desc()).limit(20)
        
        result = await session.execute(stmt)
        listings = result.scalars().all()
        
        if not listings:
            try:
                await callback.message.edit_text(
                    "📦 <b>Мои лоты</b>\n\n"
                    "У вас пока нет лотов.\n\n"
                    "Создайте первый лот через кнопку 'Продать аккаунт'.",
                    reply_markup=get_main_menu_keyboard(user.role.value)
                )
            except:
                await callback.message.answer(
                    "📦 <b>Мои лоты</b>\n\n"
                    "У вас пока нет лотов.\n\n"
                    "Создайте первый лот через кнопку 'Продать аккаунт'.",
                    reply_markup=get_main_menu_keyboard(user.role.value)
                )
            await callback.answer()
            return
        
        # Показываем первый лот
        listing = listings[0]
        
        # Получаем категорию
        cat_stmt = select(Category).where(Category.id == listing.category_id)
        cat_result = await session.execute(cat_stmt)
        category = cat_result.scalar_one_or_none()
        
        status_names = {
            ListingStatus.MODERATION: "⏳ На модерации",
            ListingStatus.ACTIVE: "✅ Активен",
            ListingStatus.SOLD: "💰 Продан",
            ListingStatus.ARCHIVED: "🗑️ Архив"
        }
        
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="🗑️ Удалить", callback_data=f"delete_my_listing_{listing.id}")
            ],
            [
                InlineKeyboardButton(text="📋 Следующий", callback_data=f"next_my_listing_{listing.id}")
            ],
            [
                InlineKeyboardButton(text="🔙 Главное меню", callback_data="main_menu")
            ]
        ])
        
        text = (
            f"📦 <b>Мои лоты</b>\n\n"
            f"Лот #{listing.id}\n"
            f"📦 Название: {listing.title}\n"
            f"📁 Категория: {category.name_ru if category else 'Неизвестно'}\n"
            f"💰 Цена: {listing.price} {listing.currency}\n"
            f"📊 Статус: {status_names.get(listing.status, 'Неизвестно')}\n"
            f"👁️ Просмотров: {listing.views_count}\n"
            f"📅 Создан: {listing.created_at.strftime('%d.%m.%Y %H:%M') if listing.created_at else 'Неизвестно'}\n\n"
            f"Лот 1 из {len(listings)}"
        )
        
        try:
            await callback.message.edit_text(text, reply_markup=keyboard)
        except:
            await callback.message.answer(text, reply_markup=keyboard)
        await callback.answer()


@router.callback_query(F.data.startswith("next_my_listing_"))
async def callback_next_my_listing(callback: CallbackQuery):
    """Следующий лот в списке моих лотов"""
    seller_id = callback.from_user.id
    current_listing_id = int(callback.data.split("_")[3])
    
    async with async_session_maker() as session:
        # Получаем пользователя
        user_stmt = select(User).where(User.telegram_id == seller_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await callback.answer("Пользователь не найден", show_alert=True)
            return
        
        # Получаем все лоты продавца
        stmt = select(Listing).where(
            Listing.seller_id == user.id
        ).order_by(Listing.created_at.desc())
        
        result = await session.execute(stmt)
        listings = result.scalars().all()
        
        if not listings:
            await callback.answer("Нет лотов", show_alert=True)
            return
        
        # Находим текущий и берем следующий
        current_index = None
        for idx, listing in enumerate(listings):
            if listing.id == current_listing_id:
                current_index = idx
                break
        
        if current_index is None or current_index >= len(listings) - 1:
            await callback.answer("Это последний лот", show_alert=True)
            return
        
        listing = listings[current_index + 1]
        
        # Получаем категорию
        cat_stmt = select(Category).where(Category.id == listing.category_id)
        cat_result = await session.execute(cat_stmt)
        category = cat_result.scalar_one_or_none()
        
        status_names = {
            ListingStatus.MODERATION: "⏳ На модерации",
            ListingStatus.ACTIVE: "✅ Активен",
            ListingStatus.SOLD: "💰 Продан",
            ListingStatus.ARCHIVED: "🗑️ Архив"
        }
        
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="🗑️ Удалить", callback_data=f"delete_my_listing_{listing.id}")
            ],
            [
                InlineKeyboardButton(text="📋 Следующий", callback_data=f"next_my_listing_{listing.id}")
            ],
            [
                InlineKeyboardButton(text="🔙 Главное меню", callback_data="main_menu")
            ]
        ])
        
        text = (
            f"📦 <b>Мои лоты</b>\n\n"
            f"Лот #{listing.id}\n"
            f"📦 Название: {listing.title}\n"
            f"📁 Категория: {category.name_ru if category else 'Неизвестно'}\n"
            f"💰 Цена: {listing.price} {listing.currency}\n"
            f"📊 Статус: {status_names.get(listing.status, 'Неизвестно')}\n"
            f"👁️ Просмотров: {listing.views_count}\n"
            f"📅 Создан: {listing.created_at.strftime('%d.%m.%Y %H:%M') if listing.created_at else 'Неизвестно'}\n\n"
            f"Лот {current_index + 2} из {len(listings)}"
        )
        
        try:
            await callback.message.edit_text(text, reply_markup=keyboard)
        except:
            await callback.message.answer(text, reply_markup=keyboard)
        await callback.answer()


@router.callback_query(F.data.startswith("delete_my_listing_"))
async def callback_delete_my_listing(callback: CallbackQuery):
    """Удалить свой лот"""
    seller_id = callback.from_user.id
    listing_id = int(callback.data.split("_")[3])
    
    async with async_session_maker() as session:
        # Получаем пользователя
        user_stmt = select(User).where(User.telegram_id == seller_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await callback.answer("Пользователь не найден", show_alert=True)
            return
        
        # Получаем лот
        listing_stmt = select(Listing).where(Listing.id == listing_id)
        listing_result = await session.execute(listing_stmt)
        listing = listing_result.scalar_one_or_none()
        
        if not listing:
            await callback.answer("Лот не найден", show_alert=True)
            return
        
        # Проверяем, что пользователь является владельцем лота
        if listing.seller_id != user.id:
            await callback.answer("❌ Это не ваш лот!", show_alert=True)
            return
        
        # Проверяем, есть ли активные сделки
        deal_stmt = select(Deal).where(
            Deal.listing_id == listing_id,
            Deal.status.in_([DealStatus.PENDING, DealStatus.CONFIRMED])
        )
        deal_result = await session.execute(deal_stmt)
        active_deals = deal_result.scalars().all()
        
        if active_deals:
            await callback.answer("❌ Нельзя удалить лот с активными сделками", show_alert=True)
            return
        
        # Удаляем лот
        await session.delete(listing)
        await session.commit()
        
        await callback.answer("✅ Лот удален")
        
        # Возвращаемся к списку лотов
        await callback_my_listings(callback)

