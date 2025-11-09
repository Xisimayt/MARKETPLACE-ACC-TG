"""
Обработчики для админа
"""
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database.connection import async_session_maker
from database.models import (
    User, Listing, Deal, Dispute, AuditLog, AdminTransaction, UserRole, ListingStatus, DealStatus, DisputeStatus, Category
)
from utils.keyboards import get_admin_keyboard
from config import settings
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

router = Router()


def is_admin(user_id: int) -> bool:
    """Проверка, является ли пользователь админом"""
    return user_id in settings.ADMIN_IDS


@router.message(F.text == "/admin")
async def cmd_admin(message: Message):
    """Админ-панель"""
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели")
        return
    
    await message.answer(
        "👑 <b>Админ-панель</b>\n\n"
        "Выберите действие:",
        reply_markup=get_admin_keyboard()
    )


@router.callback_query(F.data == "admin_menu")
async def callback_admin_menu(callback: CallbackQuery):
    """Возврат в админ-меню"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    await callback.message.edit_text(
        "👑 <b>Админ-панель</b>\n\n"
        "Выберите действие:",
        reply_markup=get_admin_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "admin_stats")
async def callback_admin_stats(callback: CallbackQuery):
    """Статистика"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    async with async_session_maker() as session:
        # Статистика пользователей
        users_count = await session.scalar(select(func.count(User.id)))
        sellers_count = await session.scalar(
            select(func.count(User.id)).where(User.role == UserRole.SELLER)
        )
        
        # Статистика лотов
        listings_count = await session.scalar(select(func.count(Listing.id)))
        active_listings = await session.scalar(
            select(func.count(Listing.id)).where(Listing.status == ListingStatus.ACTIVE)
        )
        
        # Статистика сделок
        deals_count = await session.scalar(select(func.count(Deal.id)))
        completed_deals = await session.scalar(
            select(func.count(Deal.id)).where(Deal.status == DealStatus.CONFIRMED)
        )
        
        # Споры
        disputes_count = await session.scalar(select(func.count(Dispute.id)))
        open_disputes = await session.scalar(
            select(func.count(Dispute.id)).where(Dispute.status == DisputeStatus.OPEN)
        )
        
        # Баланс админа (комиссии)
        total_commission = await session.scalar(
            select(func.sum(AdminTransaction.amount)).where(
                AdminTransaction.transaction_type == "commission",
                AdminTransaction.status == "completed"
            )
        ) or 0.0
        
        pending_withdrawals = await session.scalar(
            select(func.sum(AdminTransaction.amount)).where(
                AdminTransaction.transaction_type == "withdrawal",
                AdminTransaction.status == "pending"
            )
        ) or 0.0
        
        available_balance = total_commission - pending_withdrawals
        
        text = (
            "📊 <b>Статистика</b>\n\n"
            f"👥 Пользователей: {users_count}\n"
            f"📢 Продавцов: {sellers_count}\n\n"
            f"📦 Всего лотов: {listings_count}\n"
            f"✅ Активных: {active_listings}\n\n"
            f"💼 Всего сделок: {deals_count}\n"
            f"✅ Завершено: {completed_deals}\n\n"
            f"⚖️ Споров: {disputes_count}\n"
            f"🔴 Открытых: {open_disputes}\n\n"
            f"💰 <b>Баланс:</b>\n"
            f"Всего заработано: {total_commission:.2f} ₽\n"
            f"Доступно: {available_balance:.2f} ₽\n"
            f"В обработке: {pending_withdrawals:.2f} ₽"
        )
        
        await callback.message.edit_text(text, reply_markup=get_admin_keyboard())
        await callback.answer()


@router.callback_query(F.data == "admin_disputes")
async def callback_admin_disputes(callback: CallbackQuery):
    """Список споров"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    async with async_session_maker() as session:
        stmt = select(Dispute).where(
            Dispute.status.in_([DisputeStatus.OPEN, DisputeStatus.IN_REVIEW])
        ).order_by(Dispute.created_at.desc()).limit(10)
        
        result = await session.execute(stmt)
        disputes = result.scalars().all()
        
        if not disputes:
            await callback.message.edit_text(
                "⚖️ <b>Споры</b>\n\n"
                "Нет открытых споров.",
                reply_markup=get_admin_keyboard()
            )
            await callback.answer()
            return
        
        text = "⚖️ <b>Открытые споры</b>\n\n"
        for dispute in disputes:
            text += f"#{dispute.id} - Сделка #{dispute.deal_id}\n"
            text += f"Статус: {dispute.status.value}\n\n"
        
        await callback.message.edit_text(text, reply_markup=get_admin_keyboard())
        await callback.answer()


@router.callback_query(F.data == "admin_moderation")
async def callback_admin_moderation(callback: CallbackQuery, bot: Bot):
    """Лоты на модерации"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    try:
        async with async_session_maker() as session:
            stmt = select(Listing).where(
                Listing.status == ListingStatus.MODERATION
            ).order_by(Listing.created_at.desc()).limit(10)
            
            result = await session.execute(stmt)
            listings = result.scalars().all()
            
            if not listings:
                try:
                    await callback.message.edit_text(
                        "📋 <b>Модерация</b>\n\n"
                        "✅ Нет лотов на модерации.",
                        reply_markup=get_admin_keyboard()
                    )
                except:
                    await callback.message.answer(
                        "📋 <b>Модерация</b>\n\n"
                        "✅ Нет лотов на модерации.",
                        reply_markup=get_admin_keyboard()
                    )
                await callback.answer()
                return
            
            # Показываем первый лот с деталями
            listing = listings[0]
            
            # Получаем продавца и категорию
            seller_stmt = select(User).where(User.id == listing.seller_id)
            seller_result = await session.execute(seller_stmt)
            seller = seller_result.scalar_one_or_none()
            
            from database.models import Category
            cat_stmt = select(Category).where(Category.id == listing.category_id)
            cat_result = await session.execute(cat_stmt)
            category = cat_result.scalar_one_or_none()
            
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Одобрить", callback_data=f"approve_listing_{listing.id}"),
                    InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_listing_{listing.id}")
                ],
                [
                    InlineKeyboardButton(text="📋 Следующий", callback_data=f"next_moderation_{listing.id}")
                ],
                [
                    InlineKeyboardButton(text="🔙 Назад", callback_data="admin_back")
                ]
            ])
            
            text = (
                f"📋 <b>Лот на модерации</b>\n\n"
                f"ID: #{listing.id}\n"
                f"📦 Название: {listing.title}\n"
                f"📁 Категория: {category.name_ru if category else 'Неизвестно'}\n"
                f"💰 Цена: {listing.price} {listing.currency}\n"
                f"👤 Продавец: @{seller.username if seller and seller.username else (seller.telegram_id if seller else 'Неизвестно')}\n"
                f"📝 Описание: {listing.description[:200] if listing.description else 'Нет описания'}...\n"
                f"📅 Создан: {listing.created_at.strftime('%d.%m.%Y %H:%M') if listing.created_at else 'Неизвестно'}\n\n"
                f"Всего на модерации: {len(listings)}"
            )
            
            try:
                await callback.message.edit_text(text, reply_markup=keyboard)
            except:
                await callback.message.answer(text, reply_markup=keyboard)
            await callback.answer()
    except Exception as e:
        await callback.answer(f"Ошибка: {str(e)}", show_alert=True)


@router.callback_query(F.data.startswith("approve_listing_"))
async def callback_approve_listing(callback: CallbackQuery, bot: Bot):
    """Одобрить лот"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    listing_id = int(callback.data.split("_")[2])
    
    async with async_session_maker() as session:
        stmt = select(Listing).where(Listing.id == listing_id)
        result = await session.execute(stmt)
        listing = result.scalar_one_or_none()
        
        if not listing:
            await callback.answer("Лот не найден", show_alert=True)
            return
        
        listing.status = ListingStatus.ACTIVE
        listing.is_verified = True
        await session.commit()
        
        # Уведомляем продавца
        user_stmt = select(User).where(User.id == listing.seller_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if user:
            try:
                await bot.send_message(
                    user.telegram_id,
                    f"✅ <b>Ваш лот одобрен!</b>\n\n"
                    f"Лот #{listing_id} '{listing.title}' успешно опубликован и доступен для покупки."
                )
            except:
                pass
        
        await callback.answer("✅ Лот одобрен!")
        
        # Возвращаемся к списку модерации
        await callback_admin_moderation(callback, bot)


@router.callback_query(F.data.startswith("reject_listing_"))
async def callback_reject_listing(callback: CallbackQuery, bot: Bot):
    """Отклонить лот"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    listing_id = int(callback.data.split("_")[2])
    
    async with async_session_maker() as session:
        stmt = select(Listing).where(Listing.id == listing_id)
        result = await session.execute(stmt)
        listing = result.scalar_one_or_none()
        
        if not listing:
            await callback.answer("Лот не найден", show_alert=True)
            return
        
        listing.status = ListingStatus.ARCHIVED
        await session.commit()
        
        await callback.answer("❌ Лот отклонен")
        
        # Возвращаемся к списку модерации
        await callback_admin_moderation(callback, bot)


@router.callback_query(F.data.startswith("next_moderation_"))
async def callback_next_moderation(callback: CallbackQuery, bot: Bot):
    """Следующий лот на модерации"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    current_listing_id = int(callback.data.split("_")[2])
    
    try:
        async with async_session_maker() as session:
            # Получаем все лоты на модерации
            stmt = select(Listing).where(
                Listing.status == ListingStatus.MODERATION
            ).order_by(Listing.created_at.desc())
            
            result = await session.execute(stmt)
            listings = result.scalars().all()
            
            if not listings:
                await callback.answer("Нет лотов на модерации", show_alert=True)
                return
            
            # Находим текущий лот и берем следующий
            current_index = None
            for idx, listing in enumerate(listings):
                if listing.id == current_listing_id:
                    current_index = idx
                    break
            
            if current_index is None or current_index >= len(listings) - 1:
                await callback.answer("Это последний лот", show_alert=True)
                return
            
            # Берем следующий лот
            listing = listings[current_index + 1]
            
            # Получаем продавца и категорию
            seller_stmt = select(User).where(User.id == listing.seller_id)
            seller_result = await session.execute(seller_stmt)
            seller = seller_result.scalar_one_or_none()
            
            cat_stmt = select(Category).where(Category.id == listing.category_id)
            cat_result = await session.execute(cat_stmt)
            category = cat_result.scalar_one_or_none()
            
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Одобрить", callback_data=f"approve_listing_{listing.id}"),
                    InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_listing_{listing.id}")
                ],
                [
                    InlineKeyboardButton(text="📋 Следующий", callback_data=f"next_moderation_{listing.id}")
                ],
                [
                    InlineKeyboardButton(text="🔙 Назад", callback_data="admin_back")
                ]
            ])
            
            text = (
                f"📋 <b>Лот на модерации</b>\n\n"
                f"ID: #{listing.id}\n"
                f"📦 Название: {listing.title}\n"
                f"📁 Категория: {category.name_ru if category else 'Неизвестно'}\n"
                f"💰 Цена: {listing.price} {listing.currency}\n"
                f"👤 Продавец: @{seller.username if seller and seller.username else (seller.telegram_id if seller else 'Неизвестно')}\n"
                f"📝 Описание: {listing.description[:200] if listing.description else 'Нет описания'}...\n"
                f"📅 Создан: {listing.created_at.strftime('%d.%m.%Y %H:%M') if listing.created_at else 'Неизвестно'}\n\n"
                f"Лот {current_index + 2} из {len(listings)}"
            )
            
            try:
                await callback.message.edit_text(text, reply_markup=keyboard)
            except:
                await callback.message.answer(text, reply_markup=keyboard)
            await callback.answer()
    except Exception as e:
        await callback.answer(f"Ошибка: {str(e)}", show_alert=True)


@router.callback_query(F.data == "admin_logs")
async def callback_admin_logs(callback: CallbackQuery):
    """Просмотр логов"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    try:
        async with async_session_maker() as session:
            # Получаем последние логи
            stmt = select(AuditLog).order_by(
                AuditLog.created_at.desc()
            ).limit(50)
            
            result = await session.execute(stmt)
            logs = result.scalars().all()
            
            if not logs:
                try:
                    await callback.message.edit_text(
                        "📝 <b>Логи системы</b>\n\n"
                        "Пока нет записей в логах.",
                        reply_markup=get_admin_keyboard()
                    )
                except:
                    await callback.message.answer(
                        "📝 <b>Логи системы</b>\n\n"
                        "Пока нет записей в логах.",
                        reply_markup=get_admin_keyboard()
                    )
                await callback.answer()
                return
            
            # Группируем логи по действиям
            action_counts = {}
            for log in logs:
                action = log.action
                action_counts[action] = action_counts.get(action, 0) + 1
            
            text = "📝 <b>Логи системы</b>\n\n"
            text += f"Всего записей: {len(logs)}\n\n"
            text += "<b>Статистика по действиям:</b>\n"
            
            for action, count in sorted(action_counts.items(), key=lambda x: x[1], reverse=True):
                action_name = {
                    'deal_created': 'Сделки созданы',
                    'receipt_uploaded': 'Чеки загружены',
                    'deal_confirmed': 'Сделки подтверждены',
                    'listing_created': 'Лоты созданы',
                    'listing_approved': 'Лоты одобрены',
                    'listing_rejected': 'Лоты отклонены',
                    'dispute_opened': 'Споры открыты',
                    'user_banned': 'Пользователи забанены'
                }.get(action, action)
                text += f"• {action_name}: {count}\n"
            
            text += "\n<b>Последние 10 записей:</b>\n\n"
            
            for log in logs[:10]:
                action_name = {
                    'deal_created': '💼 Сделка создана',
                    'receipt_uploaded': '📄 Чек загружен',
                    'deal_confirmed': '✅ Сделка подтверждена',
                    'listing_created': '📦 Лот создан',
                    'listing_approved': '✅ Лот одобрен',
                    'listing_rejected': '❌ Лот отклонен',
                    'dispute_opened': '⚖️ Спор открыт',
                    'user_banned': '🚫 Пользователь забанен'
                }.get(log.action, f"📋 {log.action}")
                
                text += f"{action_name}\n"
                if log.meta:
                    meta_str = str(log.meta)[:50]
                    text += f"   {meta_str}...\n"
                text += f"   {log.created_at.strftime('%d.%m.%Y %H:%M') if log.created_at else ''}\n\n"
            
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="🔙 Назад", callback_data="admin_back")
                ]
            ])
            
            try:
                await callback.message.edit_text(text, reply_markup=keyboard)
            except:
                await callback.message.answer(text, reply_markup=keyboard)
            await callback.answer()
    except Exception as e:
        await callback.answer(f"Ошибка: {str(e)}", show_alert=True)


@router.callback_query(F.data == "admin_back")
async def callback_admin_back(callback: CallbackQuery):
    """Возврат в админ-панель"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    try:
        await callback.message.edit_text(
            "👑 <b>Админ-панель</b>\n\n"
            "Выберите действие:",
            reply_markup=get_admin_keyboard()
        )
    except:
        await callback.message.answer(
            "👑 <b>Админ-панель</b>\n\n"
            "Выберите действие:",
            reply_markup=get_admin_keyboard()
        )
    await callback.answer()


@router.callback_query(F.data == "admin_balance")
async def callback_admin_balance(callback: CallbackQuery):
    """Баланс админа"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    async with async_session_maker() as session:
        # Общая сумма комиссий
        total_commission = await session.scalar(
            select(func.sum(AdminTransaction.amount)).where(
                AdminTransaction.transaction_type == "commission",
                AdminTransaction.status == "completed"
            )
        ) or 0.0
        
        # Выведено
        withdrawn = await session.scalar(
            select(func.sum(AdminTransaction.amount)).where(
                AdminTransaction.transaction_type == "withdrawal",
                AdminTransaction.status == "completed"
            )
        ) or 0.0
        
        # В обработке
        pending = await session.scalar(
            select(func.sum(AdminTransaction.amount)).where(
                AdminTransaction.transaction_type == "withdrawal",
                AdminTransaction.status == "pending"
            )
        ) or 0.0
        
        # Доступно
        available = total_commission - withdrawn - pending
        
        # Последние транзакции
        recent_stmt = select(AdminTransaction).where(
            AdminTransaction.transaction_type == "commission"
        ).order_by(AdminTransaction.created_at.desc()).limit(5)
        
        recent_result = await session.execute(recent_stmt)
        recent = recent_result.scalars().all()
        
        text = (
            f"💰 <b>Баланс админа</b>\n\n"
            f"💵 Всего заработано: {total_commission:.2f} ₽\n"
            f"✅ Выведено: {withdrawn:.2f} ₽\n"
            f"⏳ В обработке: {pending:.2f} ₽\n"
            f"💳 Доступно: <b>{available:.2f} ₽</b>\n\n"
            f"📋 <b>Последние комиссии:</b>\n"
        )
        
        if recent:
            for trans in recent:
                text += f"• {trans.amount:.2f} ₽ - Сделка #{trans.deal_id}\n"
        else:
            text += "Пока нет транзакций"
        
        await callback.message.edit_text(text, reply_markup=get_admin_keyboard())
        await callback.answer()


@router.callback_query(F.data == "admin_transactions")
async def callback_admin_transactions(callback: CallbackQuery):
    """История транзакций"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    async with async_session_maker() as session:
        stmt = select(AdminTransaction).order_by(
            AdminTransaction.created_at.desc()
        ).limit(20)
        
        result = await session.execute(stmt)
        transactions = result.scalars().all()
        
        if not transactions:
            await callback.message.edit_text(
                "📈 <b>Транзакции</b>\n\n"
                "Пока нет транзакций.",
                reply_markup=get_admin_keyboard()
            )
            await callback.answer()
            return
        
        text = "📈 <b>История транзакций</b>\n\n"
        
        for trans in transactions[:10]:
            type_emoji = "💰" if trans.transaction_type == "commission" else "💸"
            status_emoji = "✅" if trans.status == "completed" else "⏳" if trans.status == "pending" else "❌"
            text += f"{type_emoji} {trans.amount:.2f} {trans.currency} - {status_emoji}\n"
            text += f"   Сделка #{trans.deal_id} • {trans.created_at.strftime('%d.%m.%Y %H:%M')}\n\n"
        
        await callback.message.edit_text(text, reply_markup=get_admin_keyboard())
        await callback.answer()


@router.callback_query(F.data == "admin_escrow_pending")
async def callback_admin_escrow_pending(callback: CallbackQuery, bot: Bot):
    """Сделки, ожидающие подтверждения оплаты админом"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    async with async_session_maker() as session:
        # Находим сделки, где чек загружен, но админ еще не подтвердил получение средств
        stmt = select(Deal).where(
            Deal.escrow_status == "pending",
            Deal.receipt_file_id.isnot(None),
            Deal.status == DealStatus.PENDING
        ).order_by(Deal.receipt_uploaded_at.desc()).limit(10)
        
        result = await session.execute(stmt)
        deals = result.scalars().all()
        
        if not deals:
            try:
                await callback.message.edit_text(
                    "💳 <b>Ожидают подтверждения</b>\n\n"
                    "✅ Нет сделок, ожидающих подтверждения оплаты.",
                    reply_markup=get_admin_keyboard()
                )
            except:
                await callback.message.answer(
                    "💳 <b>Ожидают подтверждения</b>\n\n"
                    "✅ Нет сделок, ожидающих подтверждения оплаты.",
                    reply_markup=get_admin_keyboard()
                )
            await callback.answer()
            return
        
        # Показываем первую сделку
        deal = deals[0]
        
        # Получаем лот, покупателя и продавца
        listing_stmt = select(Listing).where(Listing.id == deal.listing_id)
        listing_result = await session.execute(listing_stmt)
        listing = listing_result.scalar_one_or_none()
        
        buyer_stmt = select(User).where(User.id == deal.buyer_id)
        buyer_result = await session.execute(buyer_stmt)
        buyer = buyer_result.scalar_one_or_none()
        
        seller_stmt = select(User).where(User.id == deal.seller_id)
        seller_result = await session.execute(seller_stmt)
        seller = seller_result.scalar_one_or_none()
        
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Подтвердить оплату", callback_data=f"admin_confirm_payment_{deal.id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"admin_reject_payment_{deal.id}")
            ],
            [
                InlineKeyboardButton(text="📋 Следующий", callback_data=f"next_escrow_{deal.id}")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="admin_back")
            ]
        ])
        
        text = (
            f"💳 <b>Ожидает подтверждения оплаты</b>\n\n"
            f"Сделка: #{deal.id}\n"
            f"Лот: {listing.title if listing else 'Неизвестно'}\n"
            f"💰 Сумма: {listing.price if listing else 0} {listing.currency if listing else 'RUB'}\n"
            f"👤 Покупатель: @{buyer.username if buyer and buyer.username else (buyer.telegram_id if buyer else 'Неизвестно')}\n"
            f"👤 Продавец: @{seller.username if seller and seller.username else (seller.telegram_id if seller else 'Неизвестно')}\n"
            f"📅 Чек загружен: {deal.receipt_uploaded_at.strftime('%d.%m.%Y %H:%M') if deal.receipt_uploaded_at else 'Неизвестно'}\n\n"
            f"Всего ожидает: {len(deals)}"
        )
        
        # Если есть чек, отправляем его
        if deal.receipt_file_id:
            try:
                await callback.message.delete()
                await callback.message.answer_photo(
                    deal.receipt_file_id,
                    caption=text,
                    reply_markup=keyboard
                )
            except:
                try:
                    await callback.message.edit_text(text, reply_markup=keyboard)
                except:
                    await callback.message.answer(text, reply_markup=keyboard)
        else:
            try:
                await callback.message.edit_text(text, reply_markup=keyboard)
            except:
                await callback.message.answer(text, reply_markup=keyboard)
        
        await callback.answer()


@router.callback_query(F.data.startswith("admin_confirm_payment_"))
async def callback_admin_confirm_payment(callback: CallbackQuery, bot: Bot):
    """Админ подтверждает получение средств от покупателя"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    deal_id = int(callback.data.split("_")[3])
    
    async with async_session_maker() as session:
        deal_stmt = select(Deal).where(Deal.id == deal_id)
        deal_result = await session.execute(deal_stmt)
        deal = deal_result.scalar_one_or_none()
        
        if not deal:
            await callback.answer("Сделка не найдена", show_alert=True)
            return
        
        # Обновляем статус эскроу
        deal.escrow_status = "paid_to_admin"
        deal.admin_payment_confirmed_at = datetime.utcnow()
        await session.commit()
        
        # Получаем лот и продавца
        listing_stmt = select(Listing).where(Listing.id == deal.listing_id)
        listing_result = await session.execute(listing_stmt)
        listing = listing_result.scalar_one_or_none()
        
        seller_stmt = select(User).where(User.id == deal.seller_id)
        seller_result = await session.execute(seller_stmt)
        seller = seller_result.scalar_one_or_none()
        
        # Уведомляем продавца
        if seller and listing:
            from utils.keyboards import get_seller_deal_keyboard
            from utils.messages import get_seller_notification
            try:
                await bot.send_message(
                    seller.telegram_id,
                    get_seller_notification(listing.title, deal.id),
                    reply_markup=get_seller_deal_keyboard(deal.id)
                )
            except:
                pass
        
        await callback.answer("✅ Оплата подтверждена! Продавец получил уведомление.")
        
        # Возвращаемся к списку
        await callback_admin_escrow_pending(callback, bot)


@router.callback_query(F.data.startswith("admin_reject_payment_"))
async def callback_admin_reject_payment(callback: CallbackQuery, bot: Bot):
    """Админ отклоняет оплату"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    deal_id = int(callback.data.split("_")[3])
    
    async with async_session_maker() as session:
        deal_stmt = select(Deal).where(Deal.id == deal_id)
        deal_result = await session.execute(deal_stmt)
        deal = deal_result.scalar_one_or_none()
        
        if not deal:
            await callback.answer("Сделка не найдена", show_alert=True)
            return
        
        # Обновляем статус
        deal.escrow_status = "refunded"
        deal.status = DealStatus.CANCELLED
        await session.commit()
        
        # Уведомляем покупателя
        buyer_stmt = select(User).where(User.id == deal.buyer_id)
        buyer_result = await session.execute(buyer_stmt)
        buyer = buyer_result.scalar_one_or_none()
        
        if buyer:
            try:
                await bot.send_message(
                    buyer.telegram_id,
                    f"❌ <b>Оплата отклонена</b>\n\n"
                    f"Сделка #{deal_id} была отклонена админом.\n"
                    f"Пожалуйста, проверьте правильность чека и попробуйте снова."
                )
            except:
                pass
        
        await callback.answer("❌ Оплата отклонена")
        await callback_admin_escrow_pending(callback, bot)


@router.callback_query(F.data == "admin_all_listings")
async def callback_admin_all_listings(callback: CallbackQuery, bot: Bot):
    """Все лоты - управление"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    async with async_session_maker() as session:
        # Получаем все лоты (последние 20)
        stmt = select(Listing).order_by(
            Listing.created_at.desc()
        ).limit(20)
        
        result = await session.execute(stmt)
        listings = result.scalars().all()
        
        if not listings:
            try:
                await callback.message.edit_text(
                    "📦 <b>Все лоты</b>\n\n"
                    "Пока нет лотов.",
                    reply_markup=get_admin_keyboard()
                )
            except:
                await callback.message.answer(
                    "📦 <b>Все лоты</b>\n\n"
                    "Пока нет лотов.",
                    reply_markup=get_admin_keyboard()
                )
            await callback.answer()
            return
        
        # Показываем первый лот
        listing = listings[0]
        
        # Получаем продавца и категорию
        seller_stmt = select(User).where(User.id == listing.seller_id)
        seller_result = await session.execute(seller_stmt)
        seller = seller_result.scalar_one_or_none()
        
        cat_stmt = select(Category).where(Category.id == listing.category_id)
        cat_result = await session.execute(cat_stmt)
        category = cat_result.scalar_one_or_none()
        
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="⬆️ Поднять", callback_data=f"admin_boost_{listing.id}"),
                InlineKeyboardButton(text="❌ Убрать", callback_data=f"admin_hide_{listing.id}")
            ],
            [
                InlineKeyboardButton(text="🗑️ Удалить", callback_data=f"admin_delete_{listing.id}"),
                InlineKeyboardButton(text="👤 Инфо о продавце", callback_data=f"admin_seller_info_{listing.id}")
            ],
            [
                InlineKeyboardButton(text="📋 Следующий", callback_data=f"next_admin_listing_{listing.id}"),
                InlineKeyboardButton(text="🔙 В админ-панель", callback_data="admin_menu")
            ]
        ])
        
        status_emoji = {
            ListingStatus.ACTIVE: "✅",
            ListingStatus.MODERATION: "⏳",
            ListingStatus.SOLD: "💰",
            ListingStatus.ARCHIVED: "🗑️"
        }
        
        boost_info = ""
        if listing.boost_until:
            from datetime import datetime
            if listing.boost_until > datetime.utcnow():
                boost_info = f"\n⬆️ Поднят до: {listing.boost_until.strftime('%d.%m.%Y %H:%M')}"
            else:
                boost_info = "\n⬆️ Поднятие истекло"
        
        text = (
            f"📦 <b>Лот #{listing.id}</b>\n\n"
            f"{status_emoji.get(listing.status, '📋')} Статус: {listing.status.value}\n"
            f"📦 Название: {listing.title}\n"
            f"📁 Категория: {category.name_ru if category else 'Неизвестно'}\n"
            f"💰 Цена: {listing.price} {listing.currency}\n"
            f"👤 Продавец: @{seller.username if seller and seller.username else (seller.telegram_id if seller else 'Неизвестно')}\n"
            f"📅 Создан: {listing.created_at.strftime('%d.%m.%Y %H:%M') if listing.created_at else 'Неизвестно'}\n"
            f"👁️ Просмотров: {listing.views_count}\n"
            f"{boost_info}\n\n"
            f"Лот 1 из {len(listings)}"
        )
        
        try:
            await callback.message.edit_text(text, reply_markup=keyboard)
        except:
            await callback.message.answer(text, reply_markup=keyboard)
        await callback.answer()


@router.callback_query(F.data.startswith("admin_boost_"))
async def callback_admin_boost(callback: CallbackQuery, bot: Bot):
    """Поднять лот"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    listing_id = int(callback.data.split("_")[2])
    
    async with async_session_maker() as session:
        listing_stmt = select(Listing).where(Listing.id == listing_id)
        listing_result = await session.execute(listing_stmt)
        listing = listing_result.scalar_one_or_none()
        
        if not listing:
            await callback.answer("Лот не найден", show_alert=True)
            return
        
        # Поднимаем лот на 24 часа
        from datetime import datetime, timedelta
        listing.boost_until = datetime.utcnow() + timedelta(hours=24)
        await session.commit()
        
        await callback.answer("✅ Лот поднят на 24 часа!")
        await callback_admin_all_listings(callback, bot)


@router.callback_query(F.data.startswith("admin_hide_"))
async def callback_admin_hide(callback: CallbackQuery, bot: Bot):
    """Убрать лот (архивировать)"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    listing_id = int(callback.data.split("_")[2])
    
    async with async_session_maker() as session:
        listing_stmt = select(Listing).where(Listing.id == listing_id)
        listing_result = await session.execute(listing_stmt)
        listing = listing_result.scalar_one_or_none()
        
        if not listing:
            await callback.answer("Лот не найден", show_alert=True)
            return
        
        listing.status = ListingStatus.ARCHIVED
        await session.commit()
        
        await callback.answer("✅ Лот убран в архив")
        await callback_admin_all_listings(callback, bot)


@router.callback_query(F.data.startswith("admin_delete_"))
async def callback_admin_delete(callback: CallbackQuery, bot: Bot):
    """Удалить лот полностью"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    listing_id = int(callback.data.split("_")[2])
    
    async with async_session_maker() as session:
        listing_stmt = select(Listing).where(Listing.id == listing_id)
        listing_result = await session.execute(listing_stmt)
        listing = listing_result.scalar_one_or_none()
        
        if not listing:
            await callback.answer("Лот не найден", show_alert=True)
            return
        
        # Проверяем, есть ли активные сделки
        from database.models import Deal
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
        await callback_admin_all_listings(callback, bot)


@router.callback_query(F.data.startswith("admin_seller_info_"))
async def callback_admin_seller_info(callback: CallbackQuery):
    """Информация о продавце"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    listing_id = int(callback.data.split("_")[3])
    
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
        
        # Получаем количество лотов продавца
        from database.models import Listing
        listings_count_stmt = select(func.count(Listing.id)).where(Listing.seller_id == seller.id)
        listings_count_result = await session.execute(listings_count_stmt)
        listings_count = listings_count_result.scalar() or 0
        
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
        
        text = f"👤 <b>Информация о продавце</b>\n\n{get_profile_message(user_data, show_balance=True)}"
        text += f"\n\n📊 <b>Статистика:</b>"
        text += f"\n📦 Всего лотов: {listings_count}"
        
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="🔙 К лотам", callback_data="admin_all_listings")
            ]
        ])
        
        try:
            await callback.message.edit_text(text, reply_markup=keyboard)
        except:
            await callback.message.answer(text, reply_markup=keyboard)
        await callback.answer()


@router.callback_query(F.data.startswith("next_admin_listing_"))
async def callback_next_admin_listing(callback: CallbackQuery, bot: Bot):
    """Следующий лот в админ панели"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    current_listing_id = int(callback.data.split("_")[3])
    
    async with async_session_maker() as session:
        # Получаем все лоты
        stmt = select(Listing).order_by(Listing.created_at.desc())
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
        
        # Получаем продавца и категорию
        seller_stmt = select(User).where(User.id == listing.seller_id)
        seller_result = await session.execute(seller_stmt)
        seller = seller_result.scalar_one_or_none()
        
        cat_stmt = select(Category).where(Category.id == listing.category_id)
        cat_result = await session.execute(cat_stmt)
        category = cat_result.scalar_one_or_none()
        
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="⬆️ Поднять", callback_data=f"admin_boost_{listing.id}"),
                InlineKeyboardButton(text="❌ Убрать", callback_data=f"admin_hide_{listing.id}")
            ],
            [
                InlineKeyboardButton(text="🗑️ Удалить", callback_data=f"admin_delete_{listing.id}"),
                InlineKeyboardButton(text="👤 Инфо о продавце", callback_data=f"admin_seller_info_{listing.id}")
            ],
            [
                InlineKeyboardButton(text="📋 Следующий", callback_data=f"next_admin_listing_{listing.id}"),
                InlineKeyboardButton(text="🔙 В админ-панель", callback_data="admin_menu")
            ]
        ])
        
        status_emoji = {
            ListingStatus.ACTIVE: "✅",
            ListingStatus.MODERATION: "⏳",
            ListingStatus.SOLD: "💰",
            ListingStatus.ARCHIVED: "🗑️"
        }
        
        boost_info = ""
        if listing.boost_until:
            from datetime import datetime
            if listing.boost_until > datetime.utcnow():
                boost_info = f"\n⬆️ Поднят до: {listing.boost_until.strftime('%d.%m.%Y %H:%M')}"
            else:
                boost_info = "\n⬆️ Поднятие истекло"
        
        text = (
            f"📦 <b>Лот #{listing.id}</b>\n\n"
            f"{status_emoji.get(listing.status, '📋')} Статус: {listing.status.value}\n"
            f"📦 Название: {listing.title}\n"
            f"📁 Категория: {category.name_ru if category else 'Неизвестно'}\n"
            f"💰 Цена: {listing.price} {listing.currency}\n"
            f"👤 Продавец: @{seller.username if seller and seller.username else (seller.telegram_id if seller else 'Неизвестно')}\n"
            f"📅 Создан: {listing.created_at.strftime('%d.%m.%Y %H:%M') if listing.created_at else 'Неизвестно'}\n"
            f"👁️ Просмотров: {listing.views_count}\n"
            f"{boost_info}\n\n"
            f"Лот {current_index + 2} из {len(listings)}"
        )
        
        try:
            await callback.message.edit_text(text, reply_markup=keyboard)
        except:
            await callback.message.answer(text, reply_markup=keyboard)
        await callback.answer()


@router.callback_query(F.data == "admin_withdraw")
async def callback_admin_withdraw(callback: CallbackQuery, state: FSMContext):
    """Вывод средств"""
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    async with async_session_maker() as session:
        # Проверяем доступный баланс (комиссии со сделок)
        total_commission = await session.scalar(
            select(func.sum(AdminTransaction.amount)).where(
                AdminTransaction.transaction_type == "commission",
                AdminTransaction.status == "completed"
            )
        ) or 0.0
        
        withdrawn = await session.scalar(
            select(func.sum(AdminTransaction.amount)).where(
                AdminTransaction.transaction_type == "withdrawal",
                AdminTransaction.status.in_(["completed", "pending"])
            )
        ) or 0.0
        
        available = total_commission - withdrawn
        
        # Если нет комиссий, разрешаем ввод любой суммы (для тестирования)
        if available <= 0:
            available = 999999.0  # Максимальная сумма для вывода, если нет комиссий
        
        await callback.message.edit_text(
            f"💸 <b>Вывод средств</b>\n\n"
            f"Доступно: <b>{available:.2f} ₽</b>\n\n"
            f"Введите сумму для вывода (максимум {available:.2f} ₽):"
        )
        
        await state.update_data(available_balance=available)
        await state.set_state("admin_withdraw_amount")
        await callback.answer()


@router.message(F.state == "admin_withdraw_amount")
async def process_withdraw_amount(message: Message, state: FSMContext, bot: Bot):
    """Обработка суммы вывода"""
    # Игнорируем команды
    if message.text and message.text.startswith("/"):
        return
    
    if not message.text:
        await message.answer("❌ Пожалуйста, введите сумму для вывода:")
        return
    
    try:
        amount = float(message.text.replace(',', '.'))
        data = await state.get_data()
        available = data.get('available_balance', 0)
        
        if amount <= 0:
            await message.answer("❌ Сумма должна быть больше 0. Попробуйте еще раз:")
            return
        
        if amount > available:
            await message.answer(f"❌ Недостаточно средств. Доступно: {available:.2f} ₽. Попробуйте еще раз:")
            return
        
        await state.update_data(withdraw_amount=amount)
        
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="💳 Карта", callback_data="withdraw_method_card"),
                InlineKeyboardButton(text="🪙 USDT", callback_data="withdraw_method_usdt")
            ],
            [
                InlineKeyboardButton(text="💜 ЮMoney", callback_data="withdraw_method_yumoney")
            ],
            [
                InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_withdraw")
            ]
        ])
        
        await message.answer(
            f"✅ Сумма: {amount:.2f} ₽\n\n"
            f"Выберите способ вывода:",
            reply_markup=keyboard
        )
        
        await state.set_state("admin_withdraw_method")
    except ValueError:
        await message.answer("❌ Неверный формат суммы. Введите число:")


@router.callback_query(F.data.startswith("withdraw_method_"), F.state == "admin_withdraw_method")
async def process_withdraw_method(callback: CallbackQuery, state: FSMContext):
    """Обработка способа вывода"""
    method = callback.data.split("_")[2]
    
    method_names = {
        'card': '💳 Банковская карта',
        'usdt': '🪙 USDT',
        'yumoney': '💜 ЮMoney'
    }
    
    await state.update_data(withdraw_method=method)
    
    await callback.message.edit_text(
        f"✅ Способ: {method_names.get(method, method)}\n\n"
        f"Введите реквизиты для вывода:"
    )
    
    await state.set_state("admin_withdraw_requisites")
    await callback.answer()


@router.message(F.state == "admin_withdraw_requisites")
async def process_withdraw_requisites(message: Message, state: FSMContext, bot: Bot):
    """Обработка реквизитов вывода"""
    # Игнорируем команды
    if message.text and message.text.startswith("/"):
        return
    
    if not message.text:
        await message.answer("❌ Пожалуйста, введите реквизиты для вывода:")
        return
    
    requisites = message.text.strip()
    data = await state.get_data()
    amount = data.get('withdraw_amount')
    method = data.get('withdraw_method')
    
    if not amount or not method:
        await message.answer("❌ Ошибка: данные не найдены. Начните вывод заново.")
        await state.clear()
        return
    
    async with async_session_maker() as session:
        # Создаем транзакцию на вывод (deal_id теперь nullable, можно NULL)
        withdrawal = AdminTransaction(
            deal_id=None,  # Для вывода средств не нужна привязка к сделке
            amount=amount,
            currency="RUB",
            transaction_type="withdrawal",
            status="pending",
            description=f"Вывод средств: {method}",
            withdrawal_requisites={
                'method': method,
                'requisites': requisites
            }
        )
        session.add(withdrawal)
        await session.commit()
        await session.refresh(withdrawal)
        
        method_names = {
            'card': '💳 Банковская карта',
            'usdt': '🪙 USDT',
            'yumoney': '💜 ЮMoney'
        }
        
        await message.answer(
            f"✅ <b>Заявка на вывод создана</b>\n\n"
            f"ID: #{withdrawal.id}\n"
            f"Сумма: {amount:.2f} ₽\n"
            f"Способ: {method_names.get(method, method)}\n"
            f"Реквизиты: {requisites}\n\n"
            f"Статус: ⏳ В обработке\n\n"
            f"Заявка будет обработана вручную."
        )
        
        await state.clear()


@router.callback_query(F.data == "cancel_withdraw")
async def callback_cancel_withdraw(callback: CallbackQuery, state: FSMContext):
    """Отмена вывода"""
    await state.clear()
    await callback.message.edit_text(
        "❌ Вывод отменен",
        reply_markup=get_admin_keyboard()
    )
    await callback.answer()

