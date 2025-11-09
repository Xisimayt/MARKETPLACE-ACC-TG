"""
Обработчики для покупателя
"""
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database.connection import async_session_maker
from database.models import (
    User, Listing, Deal, Category, DealStatus, ListingStatus
)
from utils.keyboards import (
    get_categories_keyboard, get_listing_keyboard, get_payment_methods_keyboard,
    get_receipt_upload_keyboard, get_dispute_keyboard, get_review_keyboard
)
from utils.messages import (
    get_listing_card, get_purchase_instructions, get_payment_requisites_message,
    get_receipt_uploaded_message, get_deal_confirmed_message, get_deal_rejected_message
)
from services.file_storage import file_storage
from utils.timers import TimerService
from datetime import datetime, timedelta
from config import settings

router = Router()


@router.callback_query(F.data == "buy_account")
async def callback_buy_account(callback: CallbackQuery):
    """Показать категории для покупки"""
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
        
        keyboard = get_categories_keyboard(categories_data)
        
        try:
            await callback.message.edit_text(
                "🛒 <b>Выберите категорию</b>\n\n"
                "Выберите категорию, чтобы просмотреть доступные аккаунты:",
                reply_markup=keyboard
            )
        except:
            await callback.message.answer(
                "🛒 <b>Выберите категорию</b>\n\n"
                "Выберите категорию, чтобы просмотреть доступные аккаунты:",
                reply_markup=keyboard
            )
        await callback.answer()


@router.callback_query(F.data.startswith("category_"))
async def callback_category(callback: CallbackQuery, state: FSMContext):
    """Показать лоты в категории"""
    # Проверяем, не находится ли пользователь в процессе создания лота
    current_state = await state.get_state()
    if current_state and "CreateListingStates" in str(current_state):
        # Пользователь создает лот, этот обработчик не должен срабатывать
        await callback.answer()
        return
    
    category_id = int(callback.data.split("_")[1])
    
    async with async_session_maker() as session:
        # Получаем категорию
        cat_stmt = select(Category).where(Category.id == category_id)
        cat_result = await session.execute(cat_stmt)
        category = cat_result.scalar_one_or_none()
        
        if not category:
            await callback.answer("Категория не найдена", show_alert=True)
            return
        
        # Получаем активные лоты (сортировка: сначала поднятые, потом по дате)
        from datetime import datetime
        stmt = select(Listing).where(
            Listing.category_id == category_id,
            Listing.status == ListingStatus.ACTIVE
        ).order_by(
            Listing.boost_until.desc().nullslast(),
            Listing.created_at.desc()
        ).limit(10)
        
        result = await session.execute(stmt)
        listings = result.scalars().all()
        
        if not listings:
            try:
                await callback.message.edit_text(
                    f"📁 <b>{category.name_ru}</b>\n\n"
                    "В этой категории пока нет активных лотов.",
                    reply_markup=get_categories_keyboard([])
                )
            except:
                await callback.message.answer(
                    f"📁 <b>{category.name_ru}</b>\n\n"
                    "В этой категории пока нет активных лотов.",
                    reply_markup=get_categories_keyboard([])
                )
            await callback.answer()
            return
        
        # Показываем первый лот
        current_index = 0
        listing = listings[current_index]
        
        # Получаем продавца
        seller_stmt = select(User).where(User.id == listing.seller_id)
        seller_result = await session.execute(seller_stmt)
        seller = seller_result.scalar_one_or_none()
        
        seller_data = {
            'reputation_score': seller.reputation_score if seller else 0.0,
            'successful_sales': seller.successful_sales if seller else 0
        }
        
        listing_data = {
            'title': listing.title,
            'price': listing.price,
            'currency': listing.currency,
            'category_name': category.name_ru,
            'description': listing.description,
            'tags': listing.tags or [],
            'is_verified': listing.is_verified
        }
        
        text = get_listing_card(listing_data, seller_data)
        
        # Если есть медиа, отправляем фото
        if listing.media_urls and len(listing.media_urls) > 0:
            try:
                await callback.message.delete()
            except:
                pass
            await callback.message.answer_photo(
                listing.media_urls[0],
                caption=text,
                reply_markup=get_listing_keyboard(listing.id, category_id, current_index, len(listings))
            )
        else:
            try:
                await callback.message.edit_text(
                    text,
                    reply_markup=get_listing_keyboard(listing.id, category_id, current_index, len(listings))
                )
            except:
                await callback.message.answer(
                    text,
                    reply_markup=get_listing_keyboard(listing.id, category_id, current_index, len(listings))
                )
        
        await callback.answer()


@router.callback_query(F.data.startswith("prev_listing_"))
async def callback_prev_listing(callback: CallbackQuery):
    """Предыдущий лот"""
    parts = callback.data.split("_")
    category_id = int(parts[2])
    current_index = int(parts[3])
    
    if current_index <= 0:
        await callback.answer("Это первый лот", show_alert=True)
        return
    
    new_index = current_index - 1
    await show_listing_by_index(callback, category_id, new_index)


@router.callback_query(F.data.startswith("next_listing_"))
async def callback_next_listing(callback: CallbackQuery):
    """Следующий лот"""
    parts = callback.data.split("_")
    category_id = int(parts[2])
    current_index = int(parts[3])
    
    async with async_session_maker() as session:
        # Получаем все лоты в категории (сортировка: сначала поднятые, потом по дате)
        from datetime import datetime
        stmt = select(Listing).where(
            Listing.category_id == category_id,
            Listing.status == ListingStatus.ACTIVE
        ).order_by(
            Listing.boost_until.desc().nullslast(),
            Listing.created_at.desc()
        )
        
        result = await session.execute(stmt)
        listings = result.scalars().all()
        
        if current_index >= len(listings) - 1:
            await callback.answer("Это последний лот", show_alert=True)
            return
    
    new_index = current_index + 1
    await show_listing_by_index(callback, category_id, new_index)


async def show_listing_by_index(callback: CallbackQuery, category_id: int, index: int):
    """Показать лот по индексу"""
    async with async_session_maker() as session:
        # Получаем категорию
        cat_stmt = select(Category).where(Category.id == category_id)
        cat_result = await session.execute(cat_stmt)
        category = cat_result.scalar_one_or_none()
        
        if not category:
            await callback.answer("Категория не найдена", show_alert=True)
            return
        
        # Получаем все лоты (сортировка: сначала поднятые, потом по дате)
        from datetime import datetime
        stmt = select(Listing).where(
            Listing.category_id == category_id,
            Listing.status == ListingStatus.ACTIVE
        ).order_by(
            Listing.boost_until.desc().nullslast(),
            Listing.created_at.desc()
        )
        
        result = await session.execute(stmt)
        listings = result.scalars().all()
        
        if not listings or index < 0 or index >= len(listings):
            await callback.answer("Лот не найден", show_alert=True)
            return
        
        listing = listings[index]
        
        # Получаем продавца
        seller_stmt = select(User).where(User.id == listing.seller_id)
        seller_result = await session.execute(seller_stmt)
        seller = seller_result.scalar_one_or_none()
        
        seller_data = {
            'reputation_score': seller.reputation_score if seller else 0.0,
            'successful_sales': seller.successful_sales if seller else 0
        }
        
        listing_data = {
            'title': listing.title,
            'price': listing.price,
            'currency': listing.currency,
            'category_name': category.name_ru,
            'description': listing.description,
            'tags': listing.tags or [],
            'is_verified': listing.is_verified
        }
        
        from utils.messages import get_listing_card
        from utils.keyboards import get_listing_keyboard
        text = get_listing_card(listing_data, seller_data)
        
        # Если есть медиа, отправляем фото
        if listing.media_urls and len(listing.media_urls) > 0:
            try:
                await callback.message.delete()
            except:
                pass
            await callback.message.answer_photo(
                listing.media_urls[0],
                caption=text,
                reply_markup=get_listing_keyboard(listing.id, category_id, index, len(listings))
            )
        else:
            try:
                await callback.message.edit_text(
                    text,
                    reply_markup=get_listing_keyboard(listing.id, category_id, index, len(listings))
                )
            except:
                await callback.message.answer(
                    text,
                    reply_markup=get_listing_keyboard(listing.id, category_id, index, len(listings))
                )
        
        await callback.answer()


@router.callback_query(F.data.startswith("buy_"))
async def callback_buy(callback: CallbackQuery):
    """Начать покупку"""
    listing_id = int(callback.data.split("_")[1])
    buyer_id = callback.from_user.id
    
    async with async_session_maker() as session:
        # Получаем лот
        stmt = select(Listing).where(Listing.id == listing_id)
        result = await session.execute(stmt)
        listing = result.scalar_one_or_none()
        
        if not listing or listing.status != ListingStatus.ACTIVE:
            await callback.answer("Лот не найден или недоступен", show_alert=True)
            return
        
        # Проверяем, не является ли покупатель продавцом
        user_stmt = select(User).where(User.telegram_id == buyer_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await callback.answer("Ошибка: пользователь не найден", show_alert=True)
            return
        
        if listing.seller_id == user.id:
            await callback.answer("Вы не можете купить свой собственный лот", show_alert=True)
            return
        
        # Проверяем баланс покупателя
        if user.balance < listing.price:
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="💳 Пополнить баланс", callback_data="deposit_balance")
                ],
                [
                    InlineKeyboardButton(text="🔙 Назад", callback_data=f"category_{listing.category_id}")
                ]
            ])
            
            try:
                await callback.message.edit_text(
                    f"❌ <b>Недостаточно средств</b>\n\n"
                    f"Ваш баланс: <b>{user.balance:.2f} ₽</b>\n"
                    f"Цена лота: <b>{listing.price:.2f} ₽</b>\n"
                    f"Не хватает: <b>{listing.price - user.balance:.2f} ₽</b>\n\n"
                    f"Пополните баланс для покупки:",
                    reply_markup=keyboard
                )
            except:
                await callback.message.answer(
                    f"❌ <b>Недостаточно средств</b>\n\n"
                    f"Ваш баланс: <b>{user.balance:.2f} ₽</b>\n"
                    f"Цена лота: <b>{listing.price:.2f} ₽</b>\n"
                    f"Не хватает: <b>{listing.price - user.balance:.2f} ₽</b>\n\n"
                    f"Пополните баланс для покупки:",
                    reply_markup=keyboard
                )
            await callback.answer()
            return
        
        # Списываем средства с баланса покупателя
        user.balance -= listing.price
        
        # Зачисляем средства продавцу
        seller_stmt = select(User).where(User.id == listing.seller_id)
        seller_result = await session.execute(seller_stmt)
        seller = seller_result.scalar_one_or_none()
        
        if seller:
            seller.balance += listing.price
        
        # Создаем сделку
        deal = Deal(
            listing_id=listing_id,
            buyer_id=user.id,
            seller_id=listing.seller_id,
            status=DealStatus.CONFIRMED,  # Сразу подтверждена, так как оплата прошла
            escrow_status="completed"
        )
        session.add(deal)
        await session.commit()
        await session.refresh(deal)
        
        # Отправляем данные аккаунта покупателю
        from utils.encryption import decrypt_account_data, get_encryption_service
        account_data = decrypt_account_data(listing.account_data_encrypted)
        encryption_service = get_encryption_service()
        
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
        
        message_text = (
            f"✅ <b>Покупка успешна!</b>\n\n"
            f"Лот: {listing.title}\n"
            f"Цена: {listing.price:.2f} ₽\n\n"
            f"<b>Данные аккаунта:</b>\n"
            f"Логин: <code>{account_data.get('login', '')}</code>\n"
            f"Пароль: <code>{account_data.get('password', '')}</code>\n"
        )
        
        if email:
            message_text += f"\n📧 Почта: <code>{email}</code>\n"
        if email_password:
            message_text += f"🔐 Пароль от почты: <code>{email_password}</code>\n"
        
        message_text += f"\nСделка #{deal.id} завершена."
        
        # Уведомляем продавца
        if seller:
            try:
                await callback.bot.send_message(
                    seller.telegram_id,
                    f"💰 <b>Получена оплата</b>\n\n"
                    f"Лот: {listing.title}\n"
                    f"Сумма: {listing.price:.2f} ₽\n"
                    f"Ваш баланс: {seller.balance:.2f} ₽\n\n"
                    f"Сделка #{deal.id}"
                )
            except:
                pass
        
        # Просим оставить отзыв
        from utils.keyboards import get_review_keyboard
        
        try:
            await callback.message.edit_text(message_text)
            await callback.message.answer(
                "Пожалуйста, оставьте отзыв о сделке:",
                reply_markup=get_review_keyboard(deal.id)
            )
        except:
            await callback.message.answer(message_text)
            await callback.message.answer(
                "Пожалуйста, оставьте отзыв о сделке:",
                reply_markup=get_review_keyboard(deal.id)
            )
        
        # Помечаем лот как проданный
        listing.status = ListingStatus.SOLD
        
        # Обновляем счетчики успешных сделок
        from services.reputation import reputation_service
        await reputation_service.update_successful_deals(deal.seller_id, True, session)  # Продавец
        await reputation_service.update_successful_deals(deal.buyer_id, False, session)  # Покупатель
        
        await session.commit()
        
        await callback.answer("✅ Покупка успешна!")




@router.callback_query(F.data.startswith("report_"))
async def callback_report(callback: CallbackQuery):
    """Пожаловаться на лот"""
    listing_id = int(callback.data.split("_")[1])
    
    async with async_session_maker() as session:
        listing_stmt = select(Listing).where(Listing.id == listing_id)
        listing_result = await session.execute(listing_stmt)
        listing = listing_result.scalar_one_or_none()
        
        if not listing:
            await callback.answer("Лот не найден", show_alert=True)
            return
        
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="📝 Написать в поддержку", url="https://t.me/Xisimayt")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data=f"category_{listing.category_id}")
            ]
        ])
        
        try:
            await callback.message.edit_text(
                f"🚩 <b>Пожаловаться на лот</b>\n\n"
                f"Лот: #{listing_id}\n"
                f"Название: {listing.title}\n\n"
                f"Если вы обнаружили нарушение правил, пожалуйста, свяжитесь с поддержкой:",
                reply_markup=keyboard
            )
        except:
            await callback.message.answer(
                f"🚩 <b>Пожаловаться на лот</b>\n\n"
                f"Лот: #{listing_id}\n"
                f"Название: {listing.title}\n\n"
                f"Если вы обнаружили нарушение правил, пожалуйста, свяжитесь с поддержкой:",
                reply_markup=keyboard
            )
        await callback.answer()


@router.callback_query(F.data.startswith("seller_profile_"))
async def callback_seller_profile(callback: CallbackQuery):
    """Профиль продавца"""
    listing_id = int(callback.data.split("_")[2])
    
    async with async_session_maker() as session:
        listing_stmt = select(Listing).where(Listing.id == listing_id)
        listing_result = await session.execute(listing_stmt)
        listing = listing_result.scalar_one_or_none()
        
        if not listing:
            await callback.answer("Лот не найден", show_alert=True)
            return
        
        seller_stmt = select(User).where(User.id == listing.seller_id)
        seller_result = await session.execute(seller_stmt)
        seller = seller_result.scalar_one_or_none()
        
        if not seller:
            await callback.answer("Продавец не найден", show_alert=True)
            return
        
        from utils.messages import get_profile_message
        user_data = {
            'first_name': seller.first_name,
            'username': seller.username,
            'role': seller.role.value,
            'reputation_score': seller.reputation_score,
            'successful_sales': seller.successful_sales,
            'successful_purchases': seller.successful_purchases,
            'is_verified': seller.is_verified,
            'banned_until': seller.banned_until
        }
        
        text = f"👤 <b>Профиль продавца</b>\n\n{get_profile_message(user_data, show_balance=False)}"
        
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data=f"category_{listing.category_id}")
            ]
        ])
        
        try:
            await callback.message.edit_text(text, reply_markup=keyboard)
        except:
            await callback.message.answer(text, reply_markup=keyboard)
        await callback.answer()


@router.callback_query(F.data == "search_listings")
async def callback_search_listings(callback: CallbackQuery, state: FSMContext):
    """Поиск лотов"""
    try:
        await callback.message.edit_text(
            "🔍 <b>Поиск лотов</b>\n\n"
            "Введите название или описание лота для поиска:",
        )
    except:
        await callback.message.answer(
            "🔍 <b>Поиск лотов</b>\n\n"
            "Введите название или описание лота для поиска:",
        )
    await state.set_state("search_query")
    await callback.answer()


@router.message(F.state == "search_query")
async def process_search_query(message: Message, state: FSMContext):
    """Обработка поискового запроса"""
    query = message.text.strip()
    
    if not query or len(query) < 2:
        await message.answer("❌ Поисковый запрос должен содержать минимум 2 символа")
        return
    
    async with async_session_maker() as session:
        # Поиск по названию и описанию
        stmt = select(Listing).where(
            Listing.status == ListingStatus.ACTIVE,
            (Listing.title.ilike(f"%{query}%") | Listing.description.ilike(f"%{query}%"))
        ).order_by(Listing.created_at.desc()).limit(10)
        
        result = await session.execute(stmt)
        listings = result.scalars().all()
        
        if not listings:
            await message.answer(
                f"❌ По запросу '{query}' ничего не найдено.\n\n"
                "Попробуйте изменить поисковый запрос."
            )
            await state.clear()
            return
        
        text = f"🔍 <b>Результаты поиска: '{query}'</b>\n\n"
        text += f"Найдено лотов: {len(listings)}\n\n"
        
        for listing in listings[:5]:
            text += f"• #{listing.id} - {listing.title}\n"
            text += f"  💰 {listing.price} {listing.currency}\n\n"
        
        if len(listings) > 5:
            text += f"... и еще {len(listings) - 5} лотов"
        
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="🔙 Главное меню", callback_data="main_menu")
            ]
        ])
        
        await message.answer(text, reply_markup=keyboard)
        await state.clear()


@router.message(F.photo | F.document)
async def handle_receipt_upload(message: Message, bot: Bot):
    """Обработка загрузки чека"""
    buyer_id = message.from_user.id
    
    async with async_session_maker() as session:
        # Находим активную сделку
        user_stmt = select(User).where(User.telegram_id == buyer_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await message.answer("Ошибка: пользователь не найден")
            return
        
        deal_stmt = select(Deal).where(
            Deal.buyer_id == user.id,
            Deal.status == DealStatus.PENDING
        ).order_by(Deal.created_at.desc()).limit(1)
        
        deal_result = await session.execute(deal_stmt)
        deal = deal_result.scalar_one_or_none()
        
        if not deal:
            await message.answer("Сначала начните покупку через кнопку 'Купить'")
            return
        
        # Сохраняем чек
        file_id = message.photo[-1].file_id if message.photo else message.document.file_id
        
        file_path = await file_storage.save_receipt(file_id, bot, deal.id)
        
        if not file_path:
            await message.answer("Ошибка при сохранении чека. Попробуйте еще раз.")
            return
        
        # Обновляем сделку
        deal.receipt_url = file_path
        deal.receipt_file_id = file_id
        deal.receipt_uploaded_at = datetime.utcnow()
        deal.status = DealStatus.RECEIPT_UPLOADED
        deal.escrow_status = "completed"  # Прямые переводы
        await session.commit()
        
        # Уведомляем продавца напрямую
        listing_stmt = select(Listing).where(Listing.id == deal.listing_id)
        listing_result = await session.execute(listing_stmt)
        listing = listing_result.scalar_one_or_none()
        
        from utils.keyboards import get_seller_confirmation_keyboard
        from utils.messages import get_seller_notification
        
        seller_user_stmt = select(User).where(User.id == deal.seller_id)
        seller_user_result = await session.execute(seller_user_stmt)
        seller_user = seller_user_result.scalar_one_or_none()
        
        if seller_user:
            await bot.send_message(
                seller_user.telegram_id,
                get_seller_notification(listing.title if listing else "Аккаунт", deal.id),
                reply_markup=get_seller_confirmation_keyboard(deal.id)
            )
        
        # Запускаем таймер
        timer_service = TimerService(bot)
        await timer_service.start_payment_timer(deal.id)
        
        # Уведомляем покупателя
        await message.answer(
            get_receipt_uploaded_message(settings.PAYMENT_TIMEOUT_HOURS)
        )


@router.callback_query(F.data.startswith("review_"))
async def callback_review(callback: CallbackQuery):
    """Оценка сделки"""
    parts = callback.data.split("_")
    deal_id = int(parts[1])
    rating = int(parts[2])
    
    if rating < 1 or rating > 5:
        await callback.answer("Неверная оценка", show_alert=True)
        return
    
    async with async_session_maker() as session:
        # Получаем сделку
        deal_stmt = select(Deal).where(Deal.id == deal_id)
        deal_result = await session.execute(deal_stmt)
        deal = deal_result.scalar_one_or_none()
        
        if not deal:
            await callback.answer("Сделка не найдена", show_alert=True)
            return
        
        # Получаем пользователя
        user_stmt = select(User).where(User.telegram_id == callback.from_user.id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await callback.answer("Пользователь не найден", show_alert=True)
            return
        
        # Определяем, кто кому оставляет отзыв
        if deal.buyer_id == user.id:
            to_user_id = deal.seller_id
        elif deal.seller_id == user.id:
            to_user_id = deal.buyer_id
        else:
            await callback.answer("У вас нет прав для оценки этой сделки", show_alert=True)
            return
        
        # Проверяем, не оставлял ли уже отзыв
        from database.models import Review
        review_stmt = select(Review).where(
            Review.deal_id == deal_id,
            Review.from_user_id == user.id
        )
        review_result = await session.execute(review_stmt)
        existing_review = review_result.scalar_one_or_none()
        
        if existing_review:
            await callback.answer("Вы уже оставили отзыв по этой сделке", show_alert=True)
            return
        
        # Создаем отзыв
        from services.reputation import reputation_service
        review = await reputation_service.add_review(
            deal_id=deal_id,
            from_user_id=user.id,
            to_user_id=to_user_id,
            rating=rating,
            text=None,
            session=session
        )
        
        await callback.message.edit_text(
            f"✅ <b>Спасибо за отзыв!</b>\n\n"
            f"Вы оценили сделку #{deal_id} на {rating} звезд."
        )
        await callback.answer("✅ Отзыв сохранен!")


@router.callback_query(F.data.startswith("skip_review_"))
async def callback_skip_review(callback: CallbackQuery):
    """Пропустить отзыв"""
    deal_id = int(callback.data.split("_")[2])
    
    try:
        await callback.message.edit_text(
            f"⏭️ <b>Отзыв пропущен</b>\n\n"
            f"Вы можете оставить отзыв позже."
        )
    except:
        await callback.message.answer(
            f"⏭️ <b>Отзыв пропущен</b>\n\n"
            f"Вы можете оставить отзыв позже."
        )
    await callback.answer()


@router.callback_query(F.data.startswith("upload_receipt_"))
async def callback_upload_receipt(callback: CallbackQuery, state: FSMContext):
    """Запрос на загрузку чека"""
    deal_id = int(callback.data.split("_")[2])
    
    await callback.message.edit_text(
        "📸 <b>Загрузка чека</b>\n\n"
        "Отправьте фото или скриншот чека об оплате:"
    )
    await state.update_data(deal_id=deal_id)
    await state.set_state("upload_receipt")
    await callback.answer()


@router.message(F.state == "upload_receipt")
async def process_receipt_upload(message: Message, state: FSMContext, bot: Bot):
    """Обработка загрузки чека через кнопку"""
    if not (message.photo or message.document):
        await message.answer("❌ Пожалуйста, отправьте фото или документ с чеком")
        return
    
    data = await state.get_data()
    deal_id = data.get('deal_id')
    
    if not deal_id:
        await message.answer("❌ Ошибка: сделка не найдена. Начните покупку заново.")
        await state.clear()
        return
    
    async with async_session_maker() as session:
        deal_stmt = select(Deal).where(Deal.id == deal_id)
        deal_result = await session.execute(deal_stmt)
        deal = deal_result.scalar_one_or_none()
        
        if not deal:
            await message.answer("❌ Сделка не найдена")
            await state.clear()
            return
        
        # Сохраняем чек
        file_id = message.photo[-1].file_id if message.photo else message.document.file_id
        
        file_path = await file_storage.save_receipt(file_id, bot, deal.id)
        
        if not file_path:
            await message.answer("Ошибка при сохранении чека. Попробуйте еще раз.")
            return
        
        # Обновляем сделку
        deal.receipt_url = file_path
        deal.receipt_file_id = file_id
        deal.receipt_uploaded_at = datetime.utcnow()
        deal.status = DealStatus.RECEIPT_UPLOADED
        deal.escrow_status = "completed"
        await session.commit()
        
        # Уведомляем продавца
        listing_stmt = select(Listing).where(Listing.id == deal.listing_id)
        listing_result = await session.execute(listing_stmt)
        listing = listing_result.scalar_one_or_none()
        
        from utils.keyboards import get_seller_confirmation_keyboard
        from utils.messages import get_seller_notification
        seller_stmt = select(User).where(User.id == deal.seller_id)
        seller_result = await session.execute(seller_stmt)
        seller = seller_result.scalar_one_or_none()
        
        if seller and listing:
            try:
                await bot.send_message(
                    seller.telegram_id,
                    get_seller_notification(listing.title, deal.id),
                    reply_markup=get_seller_confirmation_keyboard(deal.id)
                )
            except:
                pass
        
        await message.answer(
            get_receipt_uploaded_message(settings.PAYMENT_TIMEOUT_HOURS)
        )
        await state.clear()

