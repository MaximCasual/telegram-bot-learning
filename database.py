from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, BigInteger, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base
from datetime import datetime
import json
from config import Config
import logging


logger = logging.getLogger(__name__)


Base = declarative_base()


class Appeal(Base):
    __tablename__ = 'appeals'

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    user_name = Column(String(255))
    message_text = Column(Text)
    media_type = Column(String(50))  # photo, video, document, multiple, None
    media_file_id = Column(String(255))  # Для обратной совместимости
    media_files = Column(Text, nullable=True)  # Храним JSON как текст
    is_anonymous = Column(Boolean, default=False)
    status = Column(String(50), default='new', index=True)  # new, in_progress, answered, closed
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    admin_id = Column(BigInteger, nullable=True)
    admin_answer = Column(Text, nullable=True)
    answered_at = Column(DateTime, nullable=True)


# Класс для работы с БД
class Database:
    def __init__(self, database_url: str, cache=None):
        try:
            self.engine = create_async_engine(database_url)
            self.async_session = async_sessionmaker(
                self.engine,
                class_=AsyncSession,
                expire_on_commit=False
            )
            self.cache = cache  # Redis cache instance
            logger.info("✅ База данных инициализирована")

        except Exception as e:
            logger.error(f"❌ Ошибка инициализации БД: {e}")
            raise

    async def create_tables(self):
        try:
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                logger.info("✅ Таблицы БД созданы")
        except Exception as e:
            logger.error(f"❌ Ошибка создания таблиц: {e}")
            raise

    async def add_appeal(self, user_id: int, user_name: str, message_text: str,
                         media_type: str = None, media_file_id: str = None,
                         is_anonymous: bool = False, media_files: dict = None):
        try:
            async with self.async_session() as session:
                # Сериализуем media_files в JSON строку
                media_files_json = json.dumps(media_files) if media_files else None

                appeal = Appeal(
                    user_id=user_id,
                    user_name=user_name,
                    message_text=message_text,
                    media_type=media_type,
                    media_file_id=media_file_id,
                    media_files=media_files_json,
                    is_anonymous=is_anonymous
                )
                session.add(appeal)
                await session.commit()
                await session.refresh(appeal)

                # Десериализуем media_files обратно для возвращаемого объекта
                if appeal.media_files and isinstance(appeal.media_files, str):
                    appeal.media_files = json.loads(appeal.media_files)

                # Инвалидируем кэш
                if self.cache:
                    await self.cache.delete(self.cache.create_key('all_appeals', 'all'))
                    await self.cache.delete(self.cache.create_key('all_appeals', 'new'))

                logger.info(f"✅ Обращение #{appeal.id} создано для пользователя {user_id}")
                return appeal

        except Exception as e:
            logger.error(f"❌ Ошибка создания обращения для пользователя {user_id}: {e}")
            return None

    async def get_appeal(self, appeal_id: int):
        try:
            if self.cache and self.cache.is_available:
                cache_key = self.cache.create_key('appeal', appeal_id)
                cached_appeal = await self.cache.get(cache_key)
                if cached_appeal:
                    appeal = Appeal()
                    for key, value in cached_appeal.items():
                        if key == 'media_files' and value and isinstance(value, str):
                            value = json.loads(value)
                        # ИСПРАВЛЕНИЕ: преобразуем строки дат обратно в datetime
                        elif key == 'created_at' and value:
                            value = datetime.fromisoformat(value)
                        elif key == 'answered_at' and value:
                            value = datetime.fromisoformat(value)
                        setattr(appeal, key, value)
                    return appeal

            async with self.async_session() as session:
                result = await session.get(Appeal, appeal_id)
                if result:
                    if result.media_files and isinstance(result.media_files, str):
                        result.media_files = json.loads(result.media_files)

                    if self.cache and self.cache.is_available:
                        media_files_for_cache = json.dumps(result.media_files) if result.media_files else None

                        cache_data = {
                            'id': result.id,
                            'user_id': result.user_id,
                            'user_name': result.user_name,
                            'message_text': result.message_text,
                            'media_type': result.media_type,
                            'media_file_id': result.media_file_id,
                            'media_files': media_files_for_cache,
                            'is_anonymous': result.is_anonymous,
                            'status': result.status,
                            'created_at': result.created_at.isoformat(),
                            'admin_id': result.admin_id,
                            'admin_answer': result.admin_answer,
                            'answered_at': result.answered_at.isoformat() if result.answered_at else None
                        }
                        await self.cache.set(cache_key, cache_data)

                return result
        except Exception as e:
            logger.error(f"❌ Ошибка получения обращения #{appeal_id}: {e}")
            return None

    async def get_all_appeals(self, status: str = None):
        try:
            if self.cache and self.cache.is_available:
                cache_key = self.cache.create_key('all_appeals', status or 'all')
                cached_appeals = await self.cache.get(cache_key)
                if cached_appeals:
                    appeals = []
                    for appeal_data in cached_appeals:
                        appeal = Appeal()
                        for key, value in appeal_data.items():
                            if key == 'media_files' and value and isinstance(value, str):
                                value = json.loads(value)
                            # ИСПРАВЛЕНИЕ: преобразуем строки дат обратно в datetime
                            elif key == 'created_at' and value:
                                value = datetime.fromisoformat(value)
                            elif key == 'answered_at' and value:
                                value = datetime.fromisoformat(value)
                            setattr(appeal, key, value)
                        appeals.append(appeal)
                    return appeals

            async with self.async_session() as session:
                query = select(Appeal).order_by(Appeal.created_at.desc())
                if status:
                    query = query.where(Appeal.status == status)
                result = await session.execute(query)
                appeals = result.scalars().all()

                for appeal in appeals:
                    if appeal.media_files and isinstance(appeal.media_files, str):
                        appeal.media_files = json.loads(appeal.media_files)

                if self.cache and self.cache.is_available:
                    cache_data = []
                    for appeal in appeals:
                        media_files_for_cache = json.dumps(appeal.media_files) if appeal.media_files else None

                        appeal_data = {
                            'id': appeal.id,
                            'user_id': appeal.user_id,
                            'user_name': appeal.user_name,
                            'message_text': appeal.message_text,
                            'media_type': appeal.media_type,
                            'media_file_id': appeal.media_file_id,
                            'media_files': media_files_for_cache,
                            'is_anonymous': appeal.is_anonymous,
                            'status': appeal.status,
                            'created_at': appeal.created_at.isoformat(),
                            'admin_id': appeal.admin_id,
                            'admin_answer': appeal.admin_answer,
                            'answered_at': appeal.answered_at.isoformat() if appeal.answered_at else None
                        }
                        cache_data.append(appeal_data)

                    await self.cache.set(cache_key, cache_data)

                return appeals

        except Exception as e:
            logger.error(f"❌ Ошибка получения списка обращений: {e}")
            return []

    async def update_appeal_status(self, appeal_id: int, status: str, admin_id: int = None):
        try:
            async with self.async_session() as session:
                appeal = await session.get(Appeal, appeal_id)
                if appeal:
                    appeal.status = status
                    if admin_id:
                        appeal.admin_id = admin_id
                    await session.commit()

                    # Десериализуем media_files после обновления
                    if appeal.media_files:
                        appeal.media_files = json.loads(appeal.media_files)

                    logger.info(f"✅ Статус обращения #{appeal_id} изменен на {status}")
                    return appeal
                return None
        except Exception as e:
            logger.error(f"❌ Ошибка обновления статуса обращения #{appeal_id}: {e}")
            return None

    async def add_admin_answer(self, appeal_id: int, admin_id: int, answer_text: str):
        try:
            async with self.async_session() as session:
                appeal = await session.get(Appeal, appeal_id)
                if appeal:
                    appeal.admin_id = admin_id
                    appeal.admin_answer = answer_text
                    if appeal.status != 'in_progress':
                        appeal.status = 'answered'
                    appeal.answered_at = datetime.utcnow()
                    await session.commit()

                    # Десериализуем media_files после обновления
                    if appeal.media_files:
                        appeal.media_files = json.loads(appeal.media_files)

                    logger.info(f"✅ Ответ на обращение #{appeal_id} добавлен администратором {admin_id}")
                    return appeal
                return None
        except Exception as e:
            logger.error(f"❌ Ошибка добавления ответа к обращению #{appeal_id}: {e}")
            return None


# Экземпляр базы данных теперь создается с передачей database_url извне (см. main.py)