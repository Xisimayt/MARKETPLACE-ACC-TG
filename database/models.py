"""
Модели базы данных
"""
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column, Integer, BigInteger, String, Float, Boolean, DateTime, 
    Text, JSON, ForeignKey, Enum as SQLEnum
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from database.connection import Base


class UserRole(str, enum.Enum):
    """Роли пользователей"""
    BUYER = "buyer"
    SELLER = "seller"
    MODERATOR = "moderator"
    ADMIN = "admin"


class ListingStatus(str, enum.Enum):
    """Статусы лотов"""
    ACTIVE = "active"
    SOLD = "sold"
    ARCHIVED = "archived"
    MODERATION = "moderation"


class DealStatus(str, enum.Enum):
    """Статусы сделок"""
    PENDING = "pending"  # Ожидание чека
    RECEIPT_UPLOADED = "receipt_uploaded"  # Чек загружен, ожидание подтверждения
    CONFIRMED = "confirmed"  # Продавец подтвердил
    REJECTED = "rejected"  # Продавец отклонил
    DISPUTE = "dispute"  # Открыт спор
    COMPLETED = "completed"  # Сделка завершена
    CANCELLED = "cancelled"  # Отменена


class DisputeStatus(str, enum.Enum):
    """Статусы споров"""
    OPEN = "open"
    IN_REVIEW = "in_review"
    RESOLVED = "resolved"
    CLOSED = "closed"


# PaymentMethod moved to utils/validation.py as string constants


class User(Base):
    """Пользователь"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    telegram_id = Column(BigInteger, unique=True, index=True, nullable=False)
    username = Column(String(255), nullable=True)
    first_name = Column(String(255), nullable=True)
    last_name = Column(String(255), nullable=True)
    phone = Column(String(20), nullable=True)
    role = Column(SQLEnum(UserRole), default=UserRole.BUYER, nullable=False)
    reputation_score = Column(Float, default=0.0, nullable=False)
    successful_sales = Column(Integer, default=0, nullable=False)
    successful_purchases = Column(Integer, default=0, nullable=False)
    banned_until = Column(DateTime, nullable=True)
    is_verified = Column(Boolean, default=False, nullable=False)
    
    # Баланс в боте
    balance = Column(Float, default=0.0, nullable=False)  # Баланс пользователя в RUB
    lolz_username = Column(String(255), nullable=True)  # Логин LolzTeam для вывода средств
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    listings = relationship("Listing", back_populates="seller")
    deals_as_buyer = relationship("Deal", foreign_keys="Deal.buyer_id", back_populates="buyer")
    deals_as_seller = relationship("Deal", foreign_keys="Deal.seller_id", back_populates="seller")
    reviews_given = relationship("Review", foreign_keys="Review.from_user_id", back_populates="from_user")
    reviews_received = relationship("Review", foreign_keys="Review.to_user_id", back_populates="to_user")


class Category(Base):
    """Категория товаров"""
    __tablename__ = "categories"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, nullable=False, index=True)
    name_ru = Column(String(255), nullable=False)
    name_en = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    icon = Column(String(10), nullable=True)  # Emoji
    parent_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    
    # Relationships
    listings = relationship("Listing", back_populates="category")


class Listing(Base):
    """Лот (аккаунт на продажу)"""
    __tablename__ = "listings"
    
    id = Column(Integer, primary_key=True, index=True)
    seller_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Float, nullable=False)
    currency = Column(String(10), default="RUB", nullable=False)
    
    # Медиа файлы (JSON массив URL)
    media_urls = Column(JSON, default=[], nullable=False)
    
    # Данные аккаунта (зашифрованы)
    account_data_encrypted = Column(Text, nullable=True)  # Зашифрованные логин/пароль
    
    # Почта и пароль от почты (зашифрованы)
    email_encrypted = Column(Text, nullable=True)  # Зашифрованная почта
    email_password_encrypted = Column(Text, nullable=True)  # Зашифрованный пароль от почты
    
    # Дополнительная информация
    tags = Column(JSON, default=[], nullable=False)  # ["2FA", "с почтой", "проверено"]
    is_verified = Column(Boolean, default=False, nullable=False)  # Проверено модератором
    
    status = Column(SQLEnum(ListingStatus), default=ListingStatus.MODERATION, nullable=False, index=True)
    views_count = Column(Integer, default=0, nullable=False)
    
    # Система поднятия лотов (boost)
    boost_until = Column(DateTime, nullable=True, index=True)  # До какого времени лот поднят
    boost_payment_status = Column(String(20), default="pending", nullable=False)  # "pending", "paid", "completed"
    boost_payment_receipt = Column(String(500), nullable=True)  # Чек об оплате поднятия
    
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    seller = relationship("User", back_populates="listings")
    category = relationship("Category", back_populates="listings")
    deals = relationship("Deal", back_populates="listing")


class Deal(Base):
    """Сделка"""
    __tablename__ = "deals"
    
    id = Column(Integer, primary_key=True, index=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False, index=True)
    buyer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    seller_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    status = Column(SQLEnum(DealStatus), default=DealStatus.PENDING, nullable=False, index=True)
    
    # Эскроу (Escrow) - система удержания средств
    escrow_status = Column(String(20), default="pending", nullable=False)  # "pending", "paid_to_admin", "transferred_to_seller", "refunded"
    admin_payment_confirmed_at = Column(DateTime, nullable=True)  # Когда админ подтвердил получение средств
    seller_payment_sent_at = Column(DateTime, nullable=True)  # Когда админ перевел продавцу
    
    # Чек оплаты
    receipt_url = Column(String(500), nullable=True)
    receipt_file_id = Column(String(200), nullable=True)  # Telegram file_id
    
    # Данные аккаунта хранятся в listing, не в deal
    
    # Временные метки
    receipt_uploaded_at = Column(DateTime, nullable=True)
    seller_confirmed_at = Column(DateTime, nullable=True)
    seller_rejected_at = Column(DateTime, nullable=True)
    seller_rejection_reason = Column(Text, nullable=True)
    buyer_received_at = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, nullable=True)
    
    # Таймеры
    payment_timeout_at = Column(DateTime, nullable=True)
    reminder_sent_at = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    listing = relationship("Listing", back_populates="deals")
    buyer = relationship("User", foreign_keys=[buyer_id], back_populates="deals_as_buyer")
    seller = relationship("User", foreign_keys=[seller_id], back_populates="deals_as_seller")
    reviews = relationship("Review", back_populates="deal")
    disputes = relationship("Dispute", back_populates="deal")
    admin_transactions = relationship("AdminTransaction", back_populates="deal")


class Review(Base):
    """Отзыв"""
    __tablename__ = "reviews"
    
    id = Column(Integer, primary_key=True, index=True)
    deal_id = Column(Integer, ForeignKey("deals.id"), nullable=False, index=True)
    from_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    to_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    rating = Column(Integer, nullable=False)  # 1-5
    text = Column(Text, nullable=True)
    
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    
    # Relationships
    deal = relationship("Deal", back_populates="reviews")
    from_user = relationship("User", foreign_keys=[from_user_id], back_populates="reviews_given")
    to_user = relationship("User", foreign_keys=[to_user_id], back_populates="reviews_received")


class Dispute(Base):
    """Спор"""
    __tablename__ = "disputes"
    
    id = Column(Integer, primary_key=True, index=True)
    deal_id = Column(Integer, ForeignKey("deals.id"), nullable=False, index=True)
    initiator_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    description = Column(Text, nullable=False)
    status = Column(SQLEnum(DisputeStatus), default=DisputeStatus.OPEN, nullable=False, index=True)
    
    admin_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    admin_resolution = Column(Text, nullable=True)
    admin_resolved_at = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    deal = relationship("Deal", back_populates="disputes")
    initiator = relationship("User", foreign_keys=[initiator_id])


class AuditLog(Base):
    """Лог аудита"""
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)  # "deal_created", "receipt_uploaded", etc.
    meta = Column(JSON, nullable=True)  # Дополнительные данные
    ip_address = Column(String(45), nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)


class AdminTransaction(Base):
    """Транзакции админа (комиссии со сделок)"""
    __tablename__ = "admin_transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    deal_id = Column(Integer, ForeignKey("deals.id"), nullable=True, index=True)
    amount = Column(Float, nullable=False)  # Сумма комиссии
    currency = Column(String(10), default="RUB", nullable=False)
    transaction_type = Column(String(50), nullable=False)  # "commission", "withdrawal"
    status = Column(String(20), default="pending", nullable=False)  # "pending", "completed", "cancelled"
    description = Column(Text, nullable=True)
    withdrawal_requisites = Column(JSON, nullable=True)  # Реквизиты для вывода
    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)
    completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    deal = relationship("Deal")


class CategorySuggestion(Base):
    """Предложения категорий от пользователей"""
    __tablename__ = "category_suggestions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(255), nullable=False)  # Название категории (латиница)
    name_ru = Column(String(255), nullable=False)  # Название на русском
    icon = Column(String(10), nullable=True)  # Emoji
    description = Column(Text, nullable=True)  # Описание/обоснование
    status = Column(String(20), default="pending", nullable=False, index=True)  # "pending", "approved", "rejected"
    admin_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # Кто обработал (ссылается на users.id, не на telegram_id)
    processed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)
    
    # Relationships
    user = relationship("User", foreign_keys=[user_id])
    admin = relationship("User", foreign_keys=[admin_id])

