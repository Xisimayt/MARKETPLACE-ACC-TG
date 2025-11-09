"""
Сервис репутации
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database.models import User, Review, Deal
from typing import Optional


class ReputationService:
    """Сервис управления репутацией"""
    
    @staticmethod
    async def calculate_reputation(user_id: int, session: AsyncSession) -> float:
        """Рассчитать репутацию пользователя"""
        # Получаем все отзывы
        stmt = select(Review).where(Review.to_user_id == user_id)
        result = await session.execute(stmt)
        reviews = result.scalars().all()
        
        if not reviews:
            return 0.0
        
        # Средний рейтинг
        total_rating = sum(r.rating for r in reviews)
        avg_rating = total_rating / len(reviews)
        
        # Бонус за количество успешных сделок
        user_stmt = select(User).where(User.id == user_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if user:
            # Обновляем репутацию
            user.reputation_score = avg_rating
            await session.commit()
        
        return avg_rating
    
    @staticmethod
    async def add_review(
        deal_id: int,
        from_user_id: int,
        to_user_id: int,
        rating: int,
        text: Optional[str],
        session: AsyncSession
    ) -> Review:
        """Добавить отзыв"""
        review = Review(
            deal_id=deal_id,
            from_user_id=from_user_id,
            to_user_id=to_user_id,
            rating=rating,
            text=text
        )
        session.add(review)
        await session.commit()
        await session.refresh(review)
        
        # Пересчитываем репутацию
        await ReputationService.calculate_reputation(to_user_id, session)
        
        return review
    
    @staticmethod
    async def update_successful_deals(user_id: int, is_seller: bool, session: AsyncSession):
        """Обновить счетчик успешных сделок"""
        user_stmt = select(User).where(User.id == user_id)
        result = await session.execute(user_stmt)
        user = result.scalar_one_or_none()
        
        if user:
            if is_seller:
                user.successful_sales += 1
            else:
                user.successful_purchases += 1
            await session.commit()


reputation_service = ReputationService()

