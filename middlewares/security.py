"""
Middleware безопасности
"""
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from typing import Callable, Awaitable, Any
from database.connection import async_session_maker
from database.models import User
from sqlalchemy import select
from datetime import datetime


class SecurityMiddleware(BaseMiddleware):
    """Middleware для проверки безопасности"""
    
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any]
    ) -> Any:
        """Проверка безопасности"""
        
        # Получаем user_id из события
        user_id = None
        if hasattr(event, 'from_user') and event.from_user:
            user_id = event.from_user.id
        elif hasattr(event, 'message') and event.message and event.message.from_user:
            user_id = event.message.from_user.id
        elif hasattr(event, 'callback_query') and event.callback_query:
            user_id = event.callback_query.from_user.id
        
        if user_id:
            # Проверяем, не забанен ли пользователь
            async with async_session_maker() as session:
                stmt = select(User).where(User.telegram_id == user_id)
                result = await session.execute(stmt)
                user = result.scalar_one_or_none()
                
                if user and user.banned_until:
                    if user.banned_until > datetime.utcnow():
                        # Пользователь забанен
                        if hasattr(event, 'answer'):
                            await event.answer(
                                f"❌ Вы заблокированы до {user.banned_until.strftime('%d.%m.%Y %H:%M')}"
                            )
                        return
        
        return await handler(event, data)

