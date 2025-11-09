"""
Обработчики для работы с балансом
"""
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database.connection import async_session_maker
from database.models import User
from services.lolzteam import get_lolzteam_service
from config import settings
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import logging
import time

logger = logging.getLogger(__name__)

router = Router()


class DepositStates(StatesGroup):
    """Состояния для пополнения баланса"""
    amount = State()


class WithdrawStates(StatesGroup):
    """Состояния для вывода средств"""
    lolz_username = State()
    amount = State()


@router.callback_query(F.data == "balance_menu")
async def callback_balance_menu(callback: CallbackQuery):
    """Меню баланса"""
    user_id = callback.from_user.id
    
    async with async_session_maker() as session:
        user_stmt = select(User).where(User.telegram_id == user_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await callback.answer("Пользователь не найден", show_alert=True)
            return
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="💳 Пополнить", callback_data="deposit_balance")
            ],
            [
                InlineKeyboardButton(text="💸 Вывести", callback_data="withdraw_balance")
            ],
            [
                InlineKeyboardButton(text="🔙 Главное меню", callback_data="main_menu")
            ]
        ])
        
        try:
            await callback.message.edit_text(
                f"💰 <b>Ваш баланс</b>\n\n"
                f"Текущий баланс: <b>{user.balance:.2f} ₽</b>\n\n"
                f"Выберите действие:",
                reply_markup=keyboard
            )
        except:
            await callback.message.answer(
                f"💰 <b>Ваш баланс</b>\n\n"
                f"Текущий баланс: <b>{user.balance:.2f} ₽</b>\n\n"
                f"Выберите действие:",
                reply_markup=keyboard
            )
        await callback.answer()


@router.callback_query(F.data == "deposit_balance")
async def callback_deposit_balance(callback: CallbackQuery, state: FSMContext):
    """Пополнение баланса"""
    user_id = callback.from_user.id
    logger.info(f"Пополнение баланса запрошено пользователем {user_id}")
    
    async with async_session_maker() as session:
        user_stmt = select(User).where(User.telegram_id == user_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await callback.answer("Пользователь не найден", show_alert=True)
            return
        
        try:
            await callback.message.edit_text(
                f"💳 <b>Пополнение баланса</b>\n\n"
                f"Введите сумму для пополнения (минимум 100 ₽):\n\n"
                f"⚠️ Комиссия при пополнении: {settings.DEPOSIT_COMMISSION_PERCENT}%"
            )
        except:
            await callback.message.answer(
                f"💳 <b>Пополнение баланса</b>\n\n"
                f"Введите сумму для пополнения (минимум 100 ₽):\n\n"
                f"⚠️ Комиссия при пополнении: {settings.DEPOSIT_COMMISSION_PERCENT}%"
            )
        
        # Устанавливаем состояние через FSM
        await state.set_state(DepositStates.amount)
        logger.info(f"Состояние FSM установлено для пользователя {user_id}: {await state.get_state()}")
        await callback.answer()


@router.message(DepositStates.amount)
async def process_deposit_amount(message: Message, state: FSMContext, bot: Bot):
    """Обработка суммы пополнения"""
    current_state = await state.get_state()
    logger.info(f"Обработчик deposit_amount вызван! Сообщение: {message.text}, состояние: {current_state}, user_id: {message.from_user.id}")
    
    # Игнорируем команды
    if message.text and message.text.startswith("/"):
        return
    
    if not message.text:
        await message.answer("❌ Пожалуйста, введите сумму для пополнения:")
        return
    
    try:
        amount = float(message.text.replace(',', '.'))
        
        if amount < 100:
            await message.answer("❌ Минимальная сумма пополнения: 100 ₽. Попробуйте еще раз:")
            return
        
        user_id = message.from_user.id
        
        async with async_session_maker() as session:
            user_stmt = select(User).where(User.telegram_id == user_id)
            user_result = await session.execute(user_stmt)
            user = user_result.scalar_one_or_none()
            
            if not user:
                await message.answer("Ошибка: пользователь не найден")
                await state.clear()
                return
            
            # Рассчитываем сумму с комиссией (сколько нужно заплатить)
            commission = amount * (settings.DEPOSIT_COMMISSION_PERCENT / 100)
            amount_to_pay = amount + commission  # Сумма к оплате = сумма пополнения + комиссия
            final_amount = amount  # К зачислению = исходная сумма (без комиссии)
            
            # Создаем платеж через LolzTeam API
            logger.info(f"Создание платежа через LolzTeam для пользователя {user.id}, сумма к оплате: {amount_to_pay}")
            lolzteam = get_lolzteam_service()
            payment_data = await lolzteam.create_payment_link(
                amount=amount_to_pay,  # Передаем сумму с комиссией
                user_id=user.id,
                description=f"Пополнение баланса пользователя {user.telegram_id}"
            )
            
            logger.info(f"Результат создания платежа: {payment_data}")
            
            if not payment_data:
                # Если API не настроен, создаем тестовый платеж
                logger.warning("LolzTeam API не настроен или вернул ошибку, используем тестовый режим")
                payment_data = {
                    "payment_id": f"test_{user.id}_{int(time.time())}",
                    "payment_url": "https://lolzteam.com/payment/test"
                }
            
            # Сохраняем данные платежа в FSM
            await state.update_data(
                deposit_amount=amount,  # Исходная сумма пополнения
                deposit_amount_to_pay=amount_to_pay,  # Сумма к оплате (с комиссией)
                payment_id=payment_data.get("payment_id"),
                payment_url=payment_data.get("payment_url")
            )
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="💳 Оплатить через LolzTeam", url=payment_data.get("payment_url", "https://lolzteam.com"))
                ],
                [
                    InlineKeyboardButton(text="✅ Проверить оплату", callback_data="check_deposit_payment")
                ],
                [
                    InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_deposit")
                ]
            ])
            
            await message.answer(
                f"💳 <b>Пополнение баланса</b>\n\n"
                f"Сумма пополнения: <b>{amount:.2f} ₽</b>\n"
                f"Комиссия ({settings.DEPOSIT_COMMISSION_PERCENT}%): <b>{commission:.2f} ₽</b>\n"
                f"<b>К оплате: {amount_to_pay:.2f} ₽</b>\n\n"
                f"После оплаты на ваш баланс будет зачислено: <b>{final_amount:.2f} ₽</b>\n\n"
                f"Нажмите кнопку ниже для оплаты:\n\n"
                f"⏳ <i>Платеж будет проверен автоматически после оплаты</i>",
                reply_markup=keyboard
            )
            
            await state.set_state("deposit_pending")
            
    except ValueError:
        await message.answer("❌ Неверный формат суммы. Введите число:")


@router.callback_query(F.data == "check_deposit_payment")
async def callback_check_deposit_payment(callback: CallbackQuery, state: FSMContext, bot: Bot):
    """Проверка оплаты пополнения"""
    data = await state.get_data()
    payment_id = data.get("payment_id")
    deposit_amount = data.get("deposit_amount")  # Исходная сумма пополнения
    
    if not payment_id:
        await callback.answer("Ошибка: данные платежа не найдены", show_alert=True)
        return
    
    user_id = callback.from_user.id
    
    async with async_session_maker() as session:
        user_stmt = select(User).where(User.telegram_id == user_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await callback.answer("Пользователь не найден", show_alert=True)
            return
        
        # Проверяем статус платежа через LolzTeam API
        lolzteam = get_lolzteam_service()
        payment_status = await lolzteam.check_payment_status(payment_id)
        
        # Если API не настроен, в тестовом режиме сразу зачисляем
        if not settings.LOLZTEAM_API_KEY or settings.LOLZTEAM_API_KEY == "ваш_api_ключ_lolzteam":
            logger.warning("LolzTeam API не настроен, зачисляем средства (тестовый режим)")
            # Зачисляем исходную сумму (без вычета комиссии, так как комиссия уже включена в сумму к оплате)
            user.balance += deposit_amount
            await session.commit()
            
            # Зачисляем комиссию админу
            from database.models import AdminTransaction
            commission = deposit_amount * (settings.DEPOSIT_COMMISSION_PERCENT / 100)
            admin_transaction = AdminTransaction(
                deal_id=None,
                amount=commission,
                currency="RUB",
                transaction_type="commission",
                status="completed",
                description=f"Комиссия с пополнения пользователя {user.telegram_id}"
            )
            session.add(admin_transaction)
            await session.commit()
            
            try:
                await callback.message.edit_text(
                    f"✅ <b>Платеж подтвержден!</b>\n\n"
                    f"Зачислено: <b>{deposit_amount:.2f} ₽</b>\n"
                    f"Ваш баланс: <b>{user.balance:.2f} ₽</b>\n\n"
                    f"⚠️ <b>Тестовый режим</b> - API LolzTeam не настроен"
                )
            except:
                await callback.message.answer(
                    f"✅ <b>Платеж подтвержден!</b>\n\n"
                    f"Зачислено: <b>{deposit_amount:.2f} ₽</b>\n"
                    f"Ваш баланс: <b>{user.balance:.2f} ₽</b>\n\n"
                    f"⚠️ <b>Тестовый режим</b> - API LolzTeam не настроен"
                )
            await state.clear()
            await callback.answer("✅ Средства зачислены!")
            return
        
        if not payment_status:
            await callback.answer("Не удалось проверить статус платежа. Попробуйте позже.", show_alert=True)
            return
        
        status = payment_status.get("status", "pending")
        
        if status == "paid" or status == "completed":
            # Зачисляем исходную сумму (без вычета комиссии, так как комиссия уже включена в сумму к оплате)
            user.balance += deposit_amount
            await session.commit()
            
            # Зачисляем комиссию админу
            from database.models import AdminTransaction
            commission = deposit_amount * (settings.DEPOSIT_COMMISSION_PERCENT / 100)
            admin_transaction = AdminTransaction(
                deal_id=None,
                amount=commission,
                currency="RUB",
                transaction_type="commission",
                status="completed",
                description=f"Комиссия с пополнения пользователя {user.telegram_id}"
            )
            session.add(admin_transaction)
            await session.commit()
            
            try:
                await callback.message.edit_text(
                    f"✅ <b>Платеж подтвержден!</b>\n\n"
                    f"Зачислено: <b>{deposit_amount:.2f} ₽</b>\n"
                    f"Ваш баланс: <b>{user.balance:.2f} ₽</b>"
                )
            except:
                await callback.message.answer(
                    f"✅ <b>Платеж подтвержден!</b>\n\n"
                    f"Зачислено: <b>{deposit_amount:.2f} ₽</b>\n"
                    f"Ваш баланс: <b>{user.balance:.2f} ₽</b>"
                )
            await state.clear()
            await callback.answer("✅ Средства зачислены!")
        else:
            await callback.answer("Платеж еще не подтвержден. Попробуйте позже.", show_alert=True)


@router.callback_query(F.data == "cancel_deposit")
async def callback_cancel_deposit(callback: CallbackQuery, state: FSMContext):
    """Отмена пополнения"""
    await state.clear()
    await callback.message.edit_text("❌ Пополнение отменено.")
    await callback.answer()


@router.callback_query(F.data == "withdraw_balance")
async def callback_withdraw_balance(callback: CallbackQuery, state: FSMContext):
    """Вывод средств"""
    user_id = callback.from_user.id
    
    async with async_session_maker() as session:
        user_stmt = select(User).where(User.telegram_id == user_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await callback.answer("Пользователь не найден", show_alert=True)
            return
        
        if user.balance <= 0:
            await callback.answer("На балансе нет средств для вывода", show_alert=True)
            return
        
        # Проверяем, указан ли LolzTeam логин
        if not user.lolz_username:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="🔙 Назад", callback_data="balance_menu")
                ]
            ])
            try:
                await callback.message.edit_text(
                    f"💸 <b>Вывод средств</b>\n\n"
                    f"Для вывода средств укажите ваш логин в LolzTeam:\n\n"
                    f"Введите логин:",
                    reply_markup=keyboard
                )
            except:
                await callback.message.answer(
                    f"💸 <b>Вывод средств</b>\n\n"
                    f"Для вывода средств укажите ваш логин в LolzTeam:\n\n"
                    f"Введите логин:",
                    reply_markup=keyboard
                )
            await state.set_state(WithdrawStates.lolz_username)
            await callback.answer()
            return
        
        # Если логин уже указан, показываем меню с возможностью изменить
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✏️ Изменить логин", callback_data="change_lolz_username")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="balance_menu")
            ]
        ])
        
        try:
            await callback.message.edit_text(
                f"💸 <b>Вывод средств</b>\n\n"
                f"Ваш баланс: <b>{user.balance:.2f} ₽</b>\n"
                f"LolzTeam логин: <b>{user.lolz_username}</b>\n\n"
                f"Введите сумму для вывода (минимум 100 ₽):",
                reply_markup=keyboard
            )
        except:
            await callback.message.answer(
                f"💸 <b>Вывод средств</b>\n\n"
                f"Ваш баланс: <b>{user.balance:.2f} ₽</b>\n"
                f"LolzTeam логин: <b>{user.lolz_username}</b>\n\n"
                f"Введите сумму для вывода (минимум 100 ₽):",
                reply_markup=keyboard
            )
        
        await state.set_state(WithdrawStates.amount)
        await callback.answer()


@router.callback_query(F.data == "change_lolz_username")
async def callback_change_lolz_username(callback: CallbackQuery, state: FSMContext):
    """Изменить логин LolzTeam"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🔙 Назад", callback_data="withdraw_balance")
        ]
    ])
    
    try:
        await callback.message.edit_text(
            f"💸 <b>Изменение логина LolzTeam</b>\n\n"
            f"Введите новый логин LolzTeam:",
            reply_markup=keyboard
        )
    except:
        await callback.message.answer(
            f"💸 <b>Изменение логина LolzTeam</b>\n\n"
            f"Введите новый логин LolzTeam:",
            reply_markup=keyboard
        )
    
    await state.set_state(WithdrawStates.lolz_username)
    await callback.answer()


@router.message(WithdrawStates.lolz_username)
async def process_withdraw_lolz_username(message: Message, state: FSMContext):
    """Обработка логина LolzTeam"""
    # Игнорируем команды
    if message.text and message.text.startswith("/"):
        return
    
    if not message.text:
        await message.answer("❌ Пожалуйста, введите логин LolzTeam:")
        return
    
    username = message.text.strip()
    
    user_id = message.from_user.id
    
    async with async_session_maker() as session:
        user_stmt = select(User).where(User.telegram_id == user_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            await message.answer("Ошибка: пользователь не найден")
            await state.clear()
            return
        
        user.lolz_username = username
        await session.commit()
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✏️ Изменить логин", callback_data="change_lolz_username")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="balance_menu")
            ]
        ])
        
        await message.answer(
            f"✅ Логин сохранен: <b>{username}</b>\n\n"
            f"Ваш баланс: <b>{user.balance:.2f} ₽</b>\n\n"
            f"Введите сумму для вывода (минимум 100 ₽):",
            reply_markup=keyboard
        )
        
        await state.set_state(WithdrawStates.amount)


@router.message(WithdrawStates.amount)
async def process_withdraw_amount(message: Message, state: FSMContext, bot: Bot):
    """Обработка суммы вывода"""
    # Игнорируем команды
    if message.text and message.text.startswith("/"):
        return
    
    if not message.text:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✏️ Изменить логин", callback_data="change_lolz_username")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="balance_menu")
            ]
        ])
        await message.answer("❌ Пожалуйста, введите сумму для вывода:", reply_markup=keyboard)
        return
    
    try:
        amount = float(message.text.replace(',', '.'))
        
        if amount < 100:
            await message.answer("❌ Минимальная сумма вывода: 100 ₽. Попробуйте еще раз:")
            return
        
        user_id = message.from_user.id
        
        async with async_session_maker() as session:
            user_stmt = select(User).where(User.telegram_id == user_id)
            user_result = await session.execute(user_stmt)
            user = user_result.scalar_one_or_none()
            
            if not user:
                await message.answer("Ошибка: пользователь не найден")
                await state.clear()
                return
            
            if user.balance < amount:
                await message.answer(
                    f"❌ Недостаточно средств. Ваш баланс: {user.balance:.2f} ₽. Попробуйте еще раз:"
                )
                return
            
            if not user.lolz_username:
                await message.answer("Ошибка: логин LolzTeam не указан")
                await state.clear()
                return
            
            # Списываем средства с баланса
            user.balance -= amount
            await session.commit()
            
            # Переводим средства через LolzTeam API
            lolzteam = get_lolzteam_service()
            transfer_result = await lolzteam.transfer_to_user(
                username=user.lolz_username,
                amount=amount,
                description=f"Вывод средств пользователя {user.telegram_id}"
            )
            
            # Если API не настроен, в тестовом режиме считаем успешным
            if not settings.LOLZTEAM_API_KEY or settings.LOLZTEAM_API_KEY == "ваш_api_ключ_lolzteam":
                logger.warning("LolzTeam API не настроен, вывод выполнен (тестовый режим)")
                # В тестовом режиме не возвращаем средства, считаем что вывод успешен
            elif not transfer_result:
                # Возвращаем средства, если перевод не удался
                user.balance += amount
                await session.commit()
                
                await message.answer(
                    "❌ Ошибка при выводе средств. Средства возвращены на баланс.\n"
                    "Попробуйте позже или обратитесь в поддержку."
                )
                await state.clear()
                return
            
            # Уведомляем админов
            for admin_id in settings.ADMIN_IDS:
                try:
                    await bot.send_message(
                        admin_id,
                        f"💸 <b>Вывод средств</b>\n\n"
                        f"Пользователь: @{user.username or user.telegram_id}\n"
                        f"LolzTeam: {user.lolz_username}\n"
                        f"Сумма: {amount:.2f} ₽\n"
                        f"Статус: ✅ Выполнено"
                    )
                except:
                    pass
            
            await message.answer(
                f"✅ <b>Средства выведены!</b>\n\n"
                f"Сумма: <b>{amount:.2f} ₽</b>\n"
                f"Получатель: <b>{user.lolz_username}</b>\n"
                f"Ваш баланс: <b>{user.balance:.2f} ₽</b>\n\n"
                f"Средства будут зачислены на ваш аккаунт LolzTeam в течение нескольких минут."
            )
            
            await state.clear()
            
    except ValueError:
        await message.answer("❌ Неверный формат суммы. Введите число:")

