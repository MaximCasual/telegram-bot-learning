import sys
import os

# Добавляем корневую директорию в путь для импортов
current_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(current_dir)

from aiogram import F, Router, Bot
from aiogram.types import Message, CallbackQuery, ContentType
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InputMediaPhoto, InputMediaVideo, InputMediaDocument
import keyboards as kb
from validators.text_validator import input_validator
from validators.file_validator import file_validator
from utils.errors import catch_errors
from utils.utils import AppealService, format_appeal_for_user
import services
from config import Config

router = Router()


class AppealStates(StatesGroup):
    waiting_for_anonymous = State()
    waiting_for_message = State()
    waiting_for_media = State()


@router.message(Command("start"))
@catch_errors
async def cmd_start(message: Message):
    await message.answer(
        "👋 <b>Добро пожаловать в систему обращений к ректору университета!</b>\n\n"
        "Здесь вы можете отправить обращение непосредственно ректору "
        "с возможностью прикрепления фото, видео и документов.\n\n"
        "Вы можете отправить обращение анонимно или от своего имени.",
        reply_markup=kb.get_main_menu(),
        parse_mode="HTML"
    )


@router.message(F.text == "📝 Оставить обращение")
@catch_errors
async def start_appeal(message: Message, state: FSMContext):
    await message.answer(
        "Выберите тип обращения:",
        reply_markup=kb.get_anonymous_choice()
    )
    await state.set_state(AppealStates.waiting_for_anonymous)


@router.callback_query(F.data.startswith("anonymous_"))
@catch_errors
async def process_anonymous_choice(callback: CallbackQuery, state: FSMContext):
    is_anonymous = callback.data == "anonymous_yes"
    await state.update_data(is_anonymous=is_anonymous)

    anonymous_text = "анонимно" if is_anonymous else "от своего имени"

    # Редактируем сообщение без клавиатуры
    await callback.message.edit_text(
        f"Вы выбрали обращение {anonymous_text}.\n\n"
        f"📝 Теперь напишите текст вашего обращения к ректору:",
        reply_markup=None  # Убираем инлайн-клавиатуру
    )

    # Отправляем новое сообщение с Reply-клавиатурой
    await callback.message.answer(
        "Напишите текст обращения:",
        reply_markup=kb.get_cancel_keyboard()
    )

    await callback.answer()
    await state.set_state(AppealStates.waiting_for_message)


@router.message(AppealStates.waiting_for_message, F.text)
@catch_errors
async def process_appeal_text(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Создание обращения отменено.", reply_markup=kb.get_main_menu())
        return

    is_valid, validation_msg = input_validator.validate_text(message.text)
    if not is_valid:
        await message.answer(validation_msg, reply_markup=kb.get_cancel_keyboard())
        return

    # Сохраняем текст и переходим к следующему шагу
    await state.update_data(message_text=message.text.strip())

    supported_formats = ", ".join(Config.SUPPORTED_FILE_TYPES).upper().replace('.', '')
    max_size_mb = Config.MAX_FILE_SIZE // 1024 // 1024

    await message.answer(
        f"✅ Текст обращения сохранен!\n\n"
        f"📎 Теперь вы можете прикрепить файлы:\n"
        f"• Максимальный размер: {max_size_mb}MB\n"
        f"• Поддерживаемые форматы: {supported_formats}\n\n"
        f"Или нажмите '✅ Завершить обращение', чтобы отправить без файлов.",
        reply_markup=kb.get_media_keyboard()
    )
    await state.set_state(AppealStates.waiting_for_media)


@router.message(AppealStates.waiting_for_message)
@catch_errors
async def wrong_message_format(message: Message):
    await message.answer(
        "❌ Пожалуйста, введите текстовое обращение.",
        reply_markup=kb.get_cancel_keyboard()
    )


@router.message(AppealStates.waiting_for_media,
                F.content_type.in_({ContentType.PHOTO, ContentType.VIDEO, ContentType.DOCUMENT}))
@catch_errors
async def process_appeal_media(message: Message, state: FSMContext):
    user_data = await state.get_data()

    # Проверка файла
    is_valid, validation_msg = file_validator.validate_file(message)
    if not is_valid:
        await message.answer(validation_msg)
        return

    # Инициализируем списки медиа, если их еще нет
    photos = user_data.get('photos', [])
    videos = user_data.get('videos', [])
    documents = user_data.get('documents', [])

    # Обрабатываем медиафайлы
    if message.photo:
        photos.append(message.photo[-1].file_id)
        await state.update_data(photos=photos)
        await message.answer(f"✅ Фото добавлено. Всего фото: {len(photos)}")

    elif message.video:
        videos.append({
            'file_id': message.video.file_id,
            'file_name': message.video.file_name or 'video.mp4'
        })
        await state.update_data(videos=videos)
        await message.answer(f"✅ Видео добавлено. Всего видео: {len(videos)}")

    elif message.document:
        documents.append({
            'file_id': message.document.file_id,
            'file_name': message.document.file_name or 'document'
        })
        await state.update_data(documents=documents)
        await message.answer(f"✅ Документ добавлен. Всего документов: {len(documents)}")

    # Показываем текущую статистику
    total_files = len(photos) + len(videos) + len(documents)
    await message.answer(
        f"📊 Прикреплено файлов: {total_files}\n"
        f"📷 Фото: {len(photos)}\n"
        f"🎥 Видео: {len(videos)}\n"
        f"📄 Документы: {len(documents)}\n\n"
        "Можете продолжить добавлять файлы или нажать '✅ Завершить обращение'.",
        reply_markup=kb.get_media_keyboard()
    )


# Обработчик кнопки "✅ Завершить обращение"
@router.message(AppealStates.waiting_for_media, F.text == "✅ Завершить обращение")
@catch_errors
async def finish_appeal_with_files(message: Message, state: FSMContext, bot: Bot):
    await finish_appeal(message, state, bot, with_files=True)


# Обработчик кнопки "❌ Отменить прикрепление файлов"
@router.message(AppealStates.waiting_for_media, F.text == "❌ Отменить прикрепление файлов")
@catch_errors
async def finish_appeal_without_files(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Создание обращения отменено.", reply_markup=kb.get_main_menu())

# Общая функция завершения обращения
async def finish_appeal(message: Message, state: FSMContext, bot: Bot, with_files: bool = True):
    user_data = await state.get_data()

    # Получаем данные из состояния
    message_text = user_data.get('message_text', '')
    is_anonymous = user_data.get('is_anonymous', False)

    if not message_text:
        await message.answer("❌ Текст обращения не найден. Пожалуйста, начните заново.")
        await state.clear()
        return


    if with_files:
        # Получаем файлы из состояния
        photos = user_data.get('photos', [])
        videos = user_data.get('videos', [])
        documents = user_data.get('documents', [])

        # Создаем структуру для хранения всех файлов
        media_files = {
            'photos': photos,
            'videos': videos,
            'documents': documents
        }

        # appeal_service.send_appeal() если нужно

        # Сохраняем обращение в базу с файлами
        db = services.db
        appeal_service = services.appeal_service
        appeal = await db.add_appeal(
            user_id=message.from_user.id,
            user_name=message.from_user.full_name,
            message_text=message_text,
            media_type='multiple' if (photos or videos or documents) else None,
            media_file_id=None,
            is_anonymous=is_anonymous,
            media_files=media_files if (photos or videos or documents) else None
        )

        if appeal:
            # Отправляем обращение ректору с файлами
            success = await appeal_service.send_appeal_to_rector(
                appeal, Config.RECTOR_TELEGRAM_ID, photos, videos, documents
            )

            if success:
                await message.answer(
                    "✅ Ваше обращение успешно отправлено ректору!\n\n"
                    f"📝 Текст: {message_text}\n"
                    f"📎 Файлов прикреплено: {len(photos) + len(videos) + len(documents)}\n\n"
                    "Вы получите уведомление, когда на Ваше обращение будет дан ответ.",
                    reply_markup=kb.get_main_menu()
                )
            else:
                await message.answer(
                    "❌ Произошла ошибка при отправке обращения. Пожалуйста, попробуйте позже.",
                    reply_markup=kb.get_main_menu()
                )
        else:
            await message.answer(
                "❌ Ошибка при сохранении обращения. Пожалуйста, попробуйте позже.",
                reply_markup=kb.get_main_menu()
            )
    else:
        # Сохраняем обращение без файлов
        db = services.db
        appeal_service = services.appeal_service
        appeal = await db.add_appeal(
            user_id=message.from_user.id,
            user_name=message.from_user.full_name,
            message_text=message_text,
            media_type=None,
            media_file_id=None,
            is_anonymous=is_anonymous,
            media_files=None
        )

        if appeal:
            success = await appeal_service.send_appeal_to_rector(appeal, Config.RECTOR_TELEGRAM_ID)

            if success:
                await message.answer(
                    "✅ Ваше обращение успешно отправлено ректору!\n\n"
                    "Вы получите уведомление, когда на Ваше обращение будет дан ответ.",
                    reply_markup=kb.get_main_menu()
                )
            else:
                await message.answer(
                    "❌ Произошла ошибка при отправке обращения. Пожалуйста, попробуйте позже.",
                    reply_markup=kb.get_main_menu()
                )
        else:
            await message.answer(
                "❌ Ошибка при сохранении обращения. Пожалуйста, попробуйте позже.",
                reply_markup=kb.get_main_menu()
            )

    await state.clear()


@router.message(AppealStates.waiting_for_media)
@catch_errors
async def wrong_media_format(message: Message):
    await message.answer(
        "❌ Пожалуйста, прикрепите файл (фото, видео или документ) или используйте кнопки ниже.",
        reply_markup=kb.get_media_keyboard()
    )


@router.message(F.text == "ℹ️ Помощь")
@catch_errors
async def show_help(message: Message):
    supported_formats = ", ".join(Config.SUPPORTED_FILE_TYPES).upper().replace('.', '')
    max_size_mb = Config.MAX_FILE_SIZE // 1024 // 1024
    await message.answer(
        "ℹ️ <b>Помощь по использованию бота</b>\n\n"
        "• Для отправки обращения нажмите '📝 Оставить обращение'\n"
        "• Вы можете отправить обращение анонимно или от своего имени\n"
        "• Можно прикрепить несколько файлов к одному обращению\n"
        f"• Максимальный размер файла: {max_size_mb}MB\n"
        f"• Поддерживаемые форматы: {supported_formats}\n"
        "• Ответ на обращение придет Вам в этот бот\n\n"
        "Если возникли проблемы, обратитесь в техническую поддержку.",
        parse_mode="HTML"
    )


@router.message(F.text == "📞 Контакты")
@catch_errors
async def show_contacts(message: Message):
    await message.answer(
        "📞 <b>Контакты университета</b>\n\n"
        "📍 <b>Адрес:</b> г. Благовещенск, Игнатьевское шоссе, д. 21\n"
        "📞 <b>Телефон:</b> +7 (800) 234-5-104\n"
        "🌐 <b>Сайт:</b> https://amursu.ru\n"
        "🕐 <b>Часы работы:</b> Пн-Пт 9:00-18:00",
        parse_mode="HTML"
    )


@router.message(Command("my_appeals"))
@catch_errors
async def show_user_appeals(message: Message):
    db = services.db
    appeals = await db.get_all_appeals()
    user_appeals = [a for a in appeals if a.user_id == message.from_user.id]

    if not user_appeals:
        await message.answer("У вас пока нет отправленных обращений.")
        return

    user_appeals.sort(key=lambda x: x.created_at, reverse=True)

    for appeal in user_appeals[:5]:  # Показываем последние 5 обращений
        text = format_appeal_for_user(appeal)
        await message.answer(text)


@router.message(Command("cancel"))
@router.message(F.text == "❌ Отмена")
@catch_errors
async def cancel_handler(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is None:
        return

    await state.clear()
    await message.answer(
        "❌ Операция отменена.",
        reply_markup=kb.get_main_menu()
    )