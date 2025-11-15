from typing import List, Optional
from aiogram import Bot
from aiogram.types import Message, InputMediaPhoto, InputMediaVideo, InputMediaDocument
from config import Config
from database import Database
import logging


logger = logging.getLogger(__name__)


class AppealService:
    def __init__(self, bot: Bot, db: Database):
        self.bot = bot
        self.db = db

    async def send_appeal_to_rector(self, appeal, rector_telegram_id, photos=None, videos=None, documents=None):
        """Отправляет обращение ректору с поддержкой множественных файлов"""
        try:
            text = format_appeal_for_admin(appeal)

            # Если переданы отдельные списки файлов (для новой логики)
            if photos is not None or videos is not None or documents is not None:
                photos = photos or []
                videos = videos or []
                documents = documents or []
            else:
                # Если файлы хранятся в appeal.media_files (для существующих обращений)
                if appeal.media_files and isinstance(appeal.media_files, dict):
                    photos = appeal.media_files.get('photos', [])
                    videos = appeal.media_files.get('videos', [])
                    documents = appeal.media_files.get('documents', [])
                else:
                    photos = []
                    videos = []
                    documents = []

            # Если есть файлы, отправляем альбомом
            if photos or videos or documents:
                # Сначала отправляем текст обращения
                await self.bot.send_message(
                    chat_id=rector_telegram_id,
                    text=text
                )

                # Затем отправляем файлы
                # Фото можно отправить альбомом
                if photos:
                    media_group = []
                    for i, photo_id in enumerate(photos):
                        if i == 0:
                            # Первое фото с подписью
                            media_group.append(InputMediaPhoto(media=photo_id, caption="📷 Прикрепленные фото"))
                        else:
                            media_group.append(InputMediaPhoto(media=photo_id))

                    if len(media_group) <= 10:  # Максимум 10 фото в альбоме
                        await self.bot.send_media_group(
                            chat_id=rector_telegram_id,
                            media=media_group
                        )
                    else:
                        # Если фото больше 10, разбиваем на несколько альбомов
                        for i in range(0, len(photos), 10):
                            chunk = photos[i:i + 10]
                            media_chunk = []
                            for j, photo_id in enumerate(chunk):
                                if j == 0 and i == 0:
                                    media_chunk.append(InputMediaPhoto(media=photo_id, caption="📷 Прикрепленные фото"))
                                else:
                                    media_chunk.append(InputMediaPhoto(media=photo_id))
                            await self.bot.send_media_group(
                                chat_id=rector_telegram_id,
                                media=media_chunk
                            )

                # Видео отправляем по одному
                if videos:
                    for video in videos:
                        if isinstance(video, dict):
                            file_id = video.get('file_id')
                            file_name = video.get('file_name', 'Видео')
                        else:
                            file_id = video
                            file_name = 'Видео'

                        await self.bot.send_video(
                            chat_id=rector_telegram_id,
                            video=file_id,
                            caption=f"🎥 {file_name}"
                        )

                # Документы отправляем по одному
                if documents:
                    for doc in documents:
                        if isinstance(doc, dict):
                            file_id = doc.get('file_id')
                            file_name = doc.get('file_name', 'Документ')
                        else:
                            file_id = doc
                            file_name = 'Документ'

                        await self.bot.send_document(
                            chat_id=rector_telegram_id,
                            document=file_id,
                            caption=f"📄 {file_name}"
                        )

                # Отправляем итоговое сообщение о количестве файлов
                total_files = len(photos) + len(videos) + len(documents)
                await self.bot.send_message(
                    chat_id=rector_telegram_id,
                    text=f"📎 Всего прикреплено файлов: {total_files}\n"
                        f"📷 Фото: {len(photos)}\n"
                        f"🎥 Видео: {len(videos)}\n"
                        f"📄 Документы: {len(documents)}"
                )
            else:
                # Если файлов нет, просто отправляем текст
                await self.bot.send_message(
                    chat_id=rector_telegram_id,
                    text=text
                )
            return True
        except Exception as e:
            logger.error(f"❌ Ошибка отправки ректору: {e}")
            return False



def format_appeal_for_admin(appeal):
    """Форматирует обращение для админа"""
    status_icons = {
        'new': '🆕',
        'in_progress': '📝',
        'answered': '✅',
        'closed': '🔒'
    }

    anonymous_text = " (анонимно)" if appeal.is_anonymous else ""
    status_icon = status_icons.get(appeal.status, '📄')

    text = f"{status_icon} Обращение #{appeal.id}\n"
    text += f"👤 От: {appeal.user_name}{anonymous_text}\n"
    text += f"🆔 User ID: {appeal.user_id}\n"
    text += f"🕐 {appeal.created_at.strftime('%d.%m.%Y %H:%M')}\n"
    text += f"📝 Сообщение:\n{appeal.message_text}\n"

    if appeal.admin_answer:
        text += f"\n📨 Ответ администратора:\n{appeal.admin_answer}\n"
        text += f"🕐 Ответ дан: {appeal.answered_at.strftime('%d.%m.%Y %H:%M')}"

    return text


def format_appeal_for_user(appeal):
    """Форматирует обращение для пользователя"""
    status_texts = {
        'new': '🆕 На рассмотрении',
        'in_progress': '📝 В работе',
        'answered': '✅ Ответ дан',
        'closed': '🔒 Закрыто'
    }

    text = f"📄 Ваше обращение #{appeal.id}\n"
    text += f"Статус: {status_texts.get(appeal.status, 'Неизвестно')}\n"
    text += f"🕐 Дата: {appeal.created_at.strftime('%d.%m.%Y %H:%M')}\n"
    text += f"📝 Сообщение:\n{appeal.message_text}\n"

    if appeal.admin_answer:
        text += f"\n📨 Ответ ректората:\n{appeal.admin_answer}\n"
        text += f"🕐 Ответ дан: {appeal.answered_at.strftime('%d.%m.%Y %H:%M')}"

    return text