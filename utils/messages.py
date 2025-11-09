"""
Текстовые шаблоны сообщений
"""
from typing import Optional, Dict, Any


def get_start_message() -> str:
    """Приветственное сообщение"""
    return (
        "👋 Добро пожаловать!\n\n"
        "Этот бот позволяет безопасно покупать и продавать аккаунты "
        "(игровые, соцсети, сервисы и т.д.).\n\n"
        "Выберите действие:"
    )


def get_listing_card(listing: Dict[str, Any], seller: Dict[str, Any]) -> str:
    """Карточка товара"""
    title = listing.get('title', 'Без названия')
    price = listing.get('price', 0)
    currency = listing.get('currency', 'RUB')
    category = listing.get('category_name', 'Без категории')
    reputation = seller.get('reputation_score', 0.0)
    sales = seller.get('successful_sales', 0)
    
    currency_symbol = {
        'RUB': '₽',
        'USD': '$',
        'EUR': '€',
        'USDT': 'USDT'
    }.get(currency, currency)
    
    text = (
        f"📦 <b>{title}</b>\n\n"
        f"💰 Цена: {price}{currency_symbol}\n"
        f"📁 Категория: {category}\n"
        f"⭐ Репутация продавца: {reputation:.1f} ({sales} продаж)\n"
    )
    
    if listing.get('description'):
        text += f"\n📝 Описание:\n{listing['description'][:200]}...\n"
    
    tags = listing.get('tags', [])
    if tags:
        text += f"\n🏷️ Теги: {', '.join(tags)}\n"
    
    if listing.get('is_verified'):
        text += "\n✅ Проверено модератором"
    
    return text


def get_purchase_instructions() -> str:
    """Инструкции для покупки"""
    return (
        "🛒 <b>Процесс покупки</b>\n\n"
        "1️⃣ Нажмите «Купить 🛒», чтобы перейти к оплате\n"
        "2️⃣ Выберите способ оплаты\n"
        "3️⃣ <b>Обязательно загрузите чек/скрин оплаты</b>\n"
        "⚠️ <b>Без чека данные не выдаются!</b>\n\n"
        "После загрузки чека продавец получит уведомление и подтвердит получение средств."
    )


def get_payment_requisites_message(requisites: Dict[str, str], masked: bool = False) -> str:
    """Реквизиты для оплаты"""
    payment_type = requisites.get('type', 'unknown')
    value = requisites.get('full_value', requisites.get('masked_value', ''))
    
    type_names = {
        'card': '💳 Банковская карта',
        'usdt': '🪙 USDT (TRC20/ERC20)',
        'yumoney': '💜 ЮMoney',
        'digital': '📱 Digital кошелёк',
        'telegram_pay': '📱 Telegram Pay',
        'other': '➕ Другое'
    }
    
    text = (
        f"💳 <b>Реквизиты для оплаты</b>\n\n"
        f"{type_names.get(payment_type, 'Оплата')}: <code>{value}</code>\n\n"
        f"⚠️ <b>После оплаты данные аккаунта будут выданы автоматически.</b>\n\n"
        f"После оплаты загрузите чек/скриншот:"
    )
    
    return text


def get_receipt_uploaded_message(timeout_hours: int = 6) -> str:
    """Сообщение после загрузки чека"""
    return (
        "✅ <b>Чек принят!</b>\n\n"
        f"Ожидаем подтверждения продавца.\n"
        f"⏰ Статус: <b>ОЖИДАНИЕ</b> (таймер {timeout_hours}ч)\n\n"
        "Продавец получил уведомление и скоро подтвердит получение средств."
    )


def get_seller_notification(listing_title: str, deal_id: int) -> str:
    """Уведомление продавцу о покупке"""
    return (
        f"🛒 <b>Ваш аккаунт купили!</b>\n\n"
        f"Лот: <b>{listing_title}</b>\n"
        f"ID сделки: #{deal_id}\n\n"
        "Покупатель загрузил чек оплаты.\n"
        "Просмотрите чек и подтвердите получение средств:"
    )


def get_deal_confirmed_message() -> str:
    """Сообщение при подтверждении сделки"""
    return (
        "✅ <b>Оплата подтверждена!</b>\n\n"
        "Продавец подтвердил получение средств.\n"
        "Данные аккаунта отправлены в личные сообщения.\n\n"
        "Пожалуйста, оставьте отзыв о сделке."
    )


def get_deal_rejected_message(reason: Optional[str] = None) -> str:
    """Сообщение при отклонении сделки"""
    text = (
        "❌ <b>Продавец отклонил оплату</b>\n\n"
    )
    
    if reason:
        text += f"Причина: {reason}\n\n"
    
    text += (
        "Вы можете:\n"
        "• Загрузить новый чек\n"
        "• Открыть спор для модерации"
    )
    
    return text


def get_seller_confirmation_success() -> str:
    """Сообщение продавцу при подтверждении"""
    return (
        "✅ <b>Вы подтвердили получение средств</b>\n\n"
        "Данные аккаунта автоматически отправлены покупателю.\n"
        "Сделка завершена."
    )


def get_listing_created_message(listing_id: int, category: str) -> str:
    """Сообщение после создания лота"""
    return (
        f"✅ <b>Ваш лот успешно создан!</b>\n\n"
        f"ID: #{listing_id}\n"
        f"Категория: {category}\n\n"
        "Лот отправлен на модерацию. После проверки он появится в каталоге."
    )


def get_profile_message(user: Dict[str, Any], show_balance: bool = False) -> str:
    """Профиль пользователя
    
    Args:
        user: Данные пользователя
        show_balance: Показывать ли баланс (только для личного профиля)
    """
    # Определяем роль для отображения
    role_value = user.get('role', 'buyer')
    # Приводим к нижнему регистру для сравнения
    role_value_lower = str(role_value).lower()
    role_display = {
        'buyer': 'Пользователь',
        'seller': 'Продавец',
        'moderator': 'Модератор',
        'admin': 'Администратор'
    }.get(role_value_lower, 'Пользователь')
    
    # Заголовок зависит от того, личный это профиль или публичный
    if show_balance:
        text = (
            f"👤 <b>Ваш профиль</b>\n\n"
            f"👤 Имя: {user.get('first_name', 'Не указано')}\n"
            f"👤 Роль: {role_display}\n"
            f"💰 Баланс: {user.get('balance', 0.0):.2f} ₽\n"
        )
    else:
        text = (
            f"👤 Имя: {user.get('first_name', 'Не указано')}\n"
            f"👤 Роль: {role_display}\n"
        )
    
    text += (
        f"⭐ Репутация: {user.get('reputation_score', 0.0):.1f}\n"
        f"✅ Успешных продаж: {user.get('successful_sales', 0)}\n"
        f"🛒 Успешных покупок: {user.get('successful_purchases', 0)}\n"
    )
    
    if user.get('lolz_username'):
        text += f"\n🔗 LolzTeam: {user.get('lolz_username')}"
    
    if user.get('is_verified'):
        text += "\n✅ Аккаунт верифицирован"
    
    if user.get('banned_until'):
        text += f"\n⚠️ Заблокирован до: {user['banned_until']}"
    
    return text


def get_support_message() -> str:
    """Сообщение поддержки"""
    return (
        "💬 <b>Поддержка</b>\n\n"
        "Если у вас возникли вопросы или проблемы:\n\n"
        "• Напишите нам: @Xisimayt\n"
        "• Или используйте кнопку 'Пожаловаться' для жалобы\n\n"
        "<b>Важно:</b>\n"
        "• Все сделки проходят напрямую между покупателем и продавцом\n"
        "• Обязательно загружайте чек при покупке"
    )


def get_terms_of_service() -> str:
    """Условия использования"""
    return (
        "📋 <b>Условия использования</b>\n\n"
        "Используя этот бот, вы соглашаетесь со следующими условиями:\n\n"
        "• Все сделки проходят напрямую между покупателем и продавцом\n"
        "• Администрация не несет ответственности за транзакции между пользователями\n"
        "• Все данные хранятся в зашифрованном виде\n"
        "• При нарушении правил аккаунт может быть заблокирован"
    )


def get_error_message(error: str) -> str:
    """Сообщение об ошибке"""
    return f"❌ <b>Ошибка</b>\n\n{error}\n\nПопробуйте позже или обратитесь в поддержку."


def get_dispute_opened_message(dispute_id: int) -> str:
    """Сообщение об открытии спора"""
    return (
        f"⚖️ <b>Спор открыт</b>\n\n"
        f"ID спора: #{dispute_id}\n\n"
        "Модератор рассмотрит ваш спор в ближайшее время.\n"
        "Вы получите уведомление о решении."
    )

