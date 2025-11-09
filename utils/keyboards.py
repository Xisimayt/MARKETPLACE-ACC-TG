"""
Клавиатуры бота
"""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from typing import List, Optional


def get_main_menu_keyboard(user_role: str = None) -> InlineKeyboardMarkup:
    """Главное меню"""
    buttons = [
        [
            InlineKeyboardButton(text="📢 Продать аккаунт", callback_data="sell_account"),
            InlineKeyboardButton(text="🛒 Купить аккаунт", callback_data="buy_account")
        ],
        [
            InlineKeyboardButton(text="💳 Баланс", callback_data="balance_menu"),
            InlineKeyboardButton(text="🔍 Поиск", callback_data="search_listings")
        ],
        [
            InlineKeyboardButton(text="📦 Мои лоты", callback_data="my_listings"),
            InlineKeyboardButton(text="💬 Поддержка", callback_data="support")
        ]
    ]
    
    buttons.append([
        InlineKeyboardButton(text="👥 Мой профиль", callback_data="my_profile")
    ])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_categories_keyboard(categories: List[dict], page: int = 0, per_page: int = 8) -> InlineKeyboardMarkup:
    """Клавиатура категорий"""
    start = page * per_page
    end = start + per_page
    page_categories = categories[start:end]
    
    buttons = []
    for i in range(0, len(page_categories), 2):
        row = []
        for cat in page_categories[i:i+2]:
            text = f"{cat.get('icon', '📁')} {cat['name_ru']}"
            row.append(InlineKeyboardButton(
                text=text,
                callback_data=f"category_{cat['id']}"
            ))
        buttons.append(row)
    
    # Навигация
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text="◀️ Назад", callback_data=f"categories_page_{page-1}"))
    if end < len(categories):
        nav_buttons.append(InlineKeyboardButton(text="Вперёд ▶️", callback_data=f"categories_page_{page+1}"))
    
    if nav_buttons:
        buttons.append(nav_buttons)
    
    # Кнопка предложить категорию
    buttons.append([InlineKeyboardButton(text="💡 Предложить категорию", callback_data="suggest_category")])
    
    buttons.append([InlineKeyboardButton(text="🔙 Главное меню", callback_data="main_menu")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_listing_keyboard(listing_id: int, category_id: int = None, current_index: int = 0, total_count: int = 0, is_owner: bool = False) -> InlineKeyboardMarkup:
    """Клавиатура для карточки товара"""
    buttons = [
        [
            InlineKeyboardButton(text="🛒 Купить", callback_data=f"buy_{listing_id}")
        ],
        [
            InlineKeyboardButton(text="🚩 Пожаловаться", callback_data=f"report_{listing_id}"),
            InlineKeyboardButton(text="👤 Профиль продавца", callback_data=f"seller_profile_{listing_id}")
        ],
        [
            InlineKeyboardButton(text="🔍 Поиск", callback_data="search_listings")
        ]
    ]
    
    # Кнопки навигации по лотам (если есть несколько лотов)
    if category_id and total_count > 1:
        nav_buttons = []
        if current_index > 0:
            nav_buttons.append(InlineKeyboardButton(text="◀️ Назад", callback_data=f"prev_listing_{category_id}_{current_index}"))
        if current_index < total_count - 1:
            nav_buttons.append(InlineKeyboardButton(text="Вперед ▶️", callback_data=f"next_listing_{category_id}_{current_index}"))
        if nav_buttons:
            buttons.append(nav_buttons)
    
    if is_owner:
        buttons.append([
            InlineKeyboardButton(text="✏️ Редактировать", callback_data=f"edit_listing_{listing_id}"),
            InlineKeyboardButton(text="🗑️ Удалить", callback_data=f"delete_listing_{listing_id}")
        ])
    
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_catalog")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_payment_methods_keyboard() -> InlineKeyboardMarkup:
    """Выбор способа оплаты"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💳 Карта", callback_data="payment_card"),
            InlineKeyboardButton(text="🪙 USDT", callback_data="payment_usdt")
        ],
        [
            InlineKeyboardButton(text="💜 ЮMoney", callback_data="payment_yumoney"),
            InlineKeyboardButton(text="📱 Digital", callback_data="payment_digital")
        ],
        [
            InlineKeyboardButton(text="➕ Другое", callback_data="payment_other")
        ],
        [
            InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_purchase")
        ]
    ])
    return keyboard


def get_receipt_upload_keyboard(deal_id: int) -> InlineKeyboardMarkup:
    """Клавиатура для загрузки чека"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📸 Загрузить чек", callback_data=f"upload_receipt_{deal_id}")
        ],
        [
            InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_deal_{deal_id}")
        ]
    ])
    return keyboard


def get_seller_confirmation_keyboard(deal_id: int) -> InlineKeyboardMarkup:
    """Клавиатура для подтверждения продавцом"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"seller_confirm_{deal_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"seller_reject_{deal_id}")
        ],
        [
            InlineKeyboardButton(text="📋 Посмотреть чек", callback_data=f"view_receipt_{deal_id}"),
            InlineKeyboardButton(text="✉️ Попросить доп. чек", callback_data=f"request_receipt_{deal_id}")
        ]
    ])
    return keyboard


def get_dispute_keyboard(deal_id: int) -> InlineKeyboardMarkup:
    """Клавиатура для открытия спора"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⚖️ Открыть спор", callback_data=f"open_dispute_{deal_id}")
        ],
        [
            InlineKeyboardButton(text="📸 Загрузить новый чек", callback_data=f"upload_receipt_{deal_id}")
        ],
        [
            InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_deal_{deal_id}")
        ]
    ])
    return keyboard


def get_review_keyboard(deal_id: int) -> InlineKeyboardMarkup:
    """Клавиатура для отзыва"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⭐ 1", callback_data=f"review_{deal_id}_1"),
            InlineKeyboardButton(text="⭐ 2", callback_data=f"review_{deal_id}_2"),
            InlineKeyboardButton(text="⭐ 3", callback_data=f"review_{deal_id}_3"),
            InlineKeyboardButton(text="⭐ 4", callback_data=f"review_{deal_id}_4"),
            InlineKeyboardButton(text="⭐ 5", callback_data=f"review_{deal_id}_5")
        ],
        [
            InlineKeyboardButton(text="⏭️ Пропустить", callback_data=f"skip_review_{deal_id}")
        ]
    ])
    return keyboard


def get_admin_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура админ-панели"""
    buttons = [
        [
            InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats"),
            InlineKeyboardButton(text="📋 Лоты на модерации", callback_data="admin_moderation")
        ],
        [
            InlineKeyboardButton(text="📦 Все лоты", callback_data="admin_all_listings"),
            InlineKeyboardButton(text="👥 Пользователи", callback_data="admin_users")
        ],
        [
            InlineKeyboardButton(text="📝 Логи", callback_data="admin_logs")
        ],
        [
            InlineKeyboardButton(text="🔙 Главное меню", callback_data="main_menu")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_admin_keyboard_old() -> InlineKeyboardMarkup:
    """Админ-панель"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats"),
            InlineKeyboardButton(text="💰 Баланс", callback_data="admin_balance")
        ],
        [
            InlineKeyboardButton(text="👥 Пользователи", callback_data="admin_users"),
            InlineKeyboardButton(text="⚖️ Споры", callback_data="admin_disputes")
        ],
        [
            InlineKeyboardButton(text="📋 Лоты на модерации", callback_data="admin_moderation"),
            InlineKeyboardButton(text="📝 Логи", callback_data="admin_logs")
        ],
        [
            InlineKeyboardButton(text="📦 Все лоты", callback_data="admin_all_listings"),
            InlineKeyboardButton(text="💳 Ожидают подтверждения", callback_data="admin_escrow_pending")
        ],
        [
            InlineKeyboardButton(text="💸 Вывести средства", callback_data="admin_withdraw"),
            InlineKeyboardButton(text="📈 Транзакции", callback_data="admin_transactions")
        ]
    ])
    return keyboard


def get_yes_no_keyboard(callback_prefix: str, item_id: int) -> InlineKeyboardMarkup:
    """Да/Нет клавиатура"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да", callback_data=f"{callback_prefix}_yes_{item_id}"),
            InlineKeyboardButton(text="❌ Нет", callback_data=f"{callback_prefix}_no_{item_id}")
        ]
    ])
    return keyboard

