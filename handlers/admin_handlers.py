import sys
import os

# Добавляем корневую директорию в путь для импортов
current_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(current_dir)

from aiogram import F, Router, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

import keyboards as kb
from utils.utils import AppealService, format_appeal_for_admin, format_appeal_for_user
import services
from config import Config
from validators.text_validator import input_validator
from utils.errors import catch_errors
import logging


logger = logging.getLogger(__name__)

router = Router()


class AdminStates(StatesGroup):
    waiting_for_answer = State()


def is_admin(user_id: int) -> bool:
    return user_id in Config.ADMIN_IDS


@router.message(Command("admin"))
@catch_errors
async def cmd_admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ Доступ запрещен.")
        return

    db = services.db
    appeals = await db.get_all_appeals()
    new_appeals = len([a for a in appeals if a.status == 'new'])
    total_appeals = len(appeals)

    await message.answer(
        f"👨‍💼 <b>Панель администратора</b>\n\n"
        f"📊 Статистика:\n"
        f"• Всего обращений: {total_appeals}\n"
        f"• Новых обращений: {new_appeals}\n"
        f"• Отвеченных: {len([a for a in appeals if a.status == 'answered'])}\n\n"
        f"Выберите действие:",
        reply_markup=kb.get_admin_menu(),
        parse_mode="HTML"
    )


@router.message(F.text == "📊 Статистика")
@catch_errors
async def show_stats(message: Message):
    if not is_admin(message.from_user.id):
        return

    db = services.db
    appeals = await db.get_all_appeals()
    stats = {
        'new': 0,
        'in_progress': 0,
        'answered': 0,
        'closed': 0,
        'anonymous': 0
    }

    for appeal in appeals:
        stats[appeal.status] += 1
        if appeal.is_anonymous:
            stats['anonymous'] += 1

    await message.answer(
        f"📊 <b>Статистика обращений</b>\n\n"
        f"🆕 Новые: {stats['new']}\n"
        f"📝 В работе: {stats['in_progress']}\n"
        f"✅ Отвеченные: {stats['answered']}\n"
        f"🔒 Закрытые: {stats['closed']}\n"
        f"🎭 Анонимные: {stats['anonymous']}\n"
        f"📈 Всего: {len(appeals)}",
        parse_mode="HTML"
    )


@router.message(F.text == "📨 Новые обращения")
@catch_errors
async def show_new_appeals(message: Message):
    if not is_admin(message.from_user.id):
        return

    db = services.db
    appeals = await db.get_all_appeals('new')
    if not appeals:
        await message.answer("✅ Новых обращений нет.")
        return

    await message.answer(
        f"🆕 Новые обращения ({len(appeals)}):",
        reply_markup=kb.get_appeals_list_keyboard(appeals)
    )


@router.message(F.text == "📝 В работе")
@catch_errors
async def show_in_progress_appeals(message: Message):
    if not is_admin(message.from_user.id):
        return

    db = services.db
    all_appeals = await db.get_all_appeals()
    appeals = [appeal for appeal in all_appeals if appeal.status == 'in_progress']

    if not appeals:
        await message.answer("✅ Нет обращений в работе.")
        return

    await message.answer(
        f"📝 Обращения в работе ({len(appeals)}):",
        reply_markup=kb.get_appeals_list_keyboard(appeals)
    )

@router.message(F.text == "📋 Все обращения")
@catch_errors
async def show_all_appeals(message: Message):
    if not is_admin(message.from_user.id):
        return

    db = services.db
    appeals = await db.get_all_appeals()
    if not appeals:
        await message.answer("📭 Обращений нет.")
        return

    await message.answer(
        f"📋 Все обращения ({len(appeals)}):",
        reply_markup=kb.get_appeals_list_keyboard(appeals)
    )


@router.message(F.text == "🔙 В главное меню")
@catch_errors
async def back_to_main_menu(message: Message):
    await message.answer(
        "🔙 Возврат в главное меню",
        reply_markup=kb.get_main_menu()
    )


@router.callback_query(F.data == "admin_menu")
@catch_errors
async def admin_menu_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещен.")
        return

    db = services.db
    appeals = await db.get_all_appeals()
    new_appeals = len([a for a in appeals if a.status == 'new'])

    await callback.message.edit_text(
        f"👨‍💼 <b>Панель администратора</b>\n\n"
        f"🆕 Новых обращений: <b>{new_appeals}</b>\n"
        f"📈 Всего обращений: <b>{len(appeals)}</b>\n\n"
        f"Выберите действие:",
        reply_markup=kb.get_back_to_admin_menu(),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("view_appeal_"))
@catch_errors
async def view_appeal(callback: CallbackQuery, bot: Bot):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещен.")
        return

    appeal_id = int(callback.data.split("_")[2])
    db = services.db
    appeal = await db.get_appeal(appeal_id)

    if not appeal:
        await callback.answer("❌ Обращение не найдено.")
        return

    text = format_appeal_for_admin(appeal)

    # Если сообщение содержит медиа, отправляем новое сообщение
    if appeal.media_type and appeal.media_file_id:
        if appeal.media_type == 'photo':
            await bot.send_photo(
                chat_id=callback.from_user.id,
                photo=appeal.media_file_id,
                caption=text,
                reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
            )
        elif appeal.media_type == 'video':
            await bot.send_video(
                chat_id=callback.from_user.id,
                video=appeal.media_file_id,
                caption=text,
                reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
            )
        elif appeal.media_type == 'document':
            await bot.send_document(
                chat_id=callback.from_user.id,
                document=appeal.media_file_id,
                caption=text,
                reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
            )
    else:
        # Если это текстовое сообщение, редактируем его
        await callback.message.edit_text(
            text,
            reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
        )

    await callback.answer()


@router.callback_query(F.data.startswith("answer_"))
@catch_errors
async def start_answer(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещен.")
        return

    appeal_id = int(callback.data.split("_")[1])
    await state.update_data(appeal_id=appeal_id)

    # Отправляем новое сообщение для ввода ответа
    await callback.message.answer(
        f"✍️ Введите ответ на обращение #{appeal_id}:",
        reply_markup=kb.get_cancel_admin_keyboard()
    )
    await state.set_state(AdminStates.waiting_for_answer)
    await callback.answer()


@router.message(AdminStates.waiting_for_answer, F.text)
@catch_errors
async def process_admin_answer(message: Message, state: FSMContext, bot: Bot):
    if message.text == "❌ Отмена ответа":
        await state.clear()
        await message.answer("❌ Отмена ответа.", reply_markup=kb.get_admin_menu())
        return

    is_valid, validation_msg = input_validator.validate_text(message.text)
    if not is_valid:
        await message.answer(validation_msg)
        return

    user_data = await state.get_data()
    appeal_id = user_data['appeal_id']

    db = services.db
    appeal = await db.add_admin_answer(
        appeal_id=appeal_id,
        admin_id=message.from_user.id,
        answer_text=message.text
    )

    if appeal:
        # Отправляем ответ пользователю
        try:
            answer_text = format_appeal_for_user(appeal)
            await bot.send_message(
                chat_id=appeal.user_id,
                text=answer_text
            )

            # Сообщение для администратора в зависимости от статуса
            if appeal.status == 'in_progress':
                status_message = "Статус обращения: <b>'В работе'</b>"
            else:
                status_message = "Статус обращения: <b>'Отвеченное'</b>"

            await message.answer(
                f"✅ Ответ на обращение <b>#{appeal_id}</b> успешно отправлен пользователю!\n{status_message}",
                reply_markup=kb.get_admin_menu(),
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"❌ Ошибка при отправке ответа: {e}")
            status_info = "Статус обращения: 'В работе'" if appeal.status == 'in_progress' else "Статус обращения: 'Отвеченное'"
            await message.answer(
                f"✅ Ответ на обращение <b>#{appeal_id}</b> сохранен ({status_info}), "
                f"но не удалось отправить пользователю. "
                f"Возможно, пользователь заблокировал бота.",
                reply_markup=kb.get_admin_menu(),
                parse_mode="HTML"
            )
    else:
        await message.answer(
            f"❌ Ошибка при сохранении ответа на обращение #{appeal_id}.",
            reply_markup=kb.get_admin_menu()
        )

    await state.clear()


@router.callback_query(F.data.startswith("inprogress_"))
@catch_errors
async def set_in_progress(callback: CallbackQuery, bot: Bot):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещен.")
        return

    appeal_id = int(callback.data.split("_")[1])
    db = services.db
    appeal = await db.update_appeal_status(appeal_id, 'in_progress', callback.from_user.id)

    if appeal:
        text = format_appeal_for_admin(appeal)

        # Проверяем, есть ли медиа в сообщении
        if appeal.media_type and appeal.media_file_id:
            # Если есть медиа, отправляем новое сообщение
            if appeal.media_type == 'photo':
                await bot.send_photo(
                    chat_id=callback.from_user.id,
                    photo=appeal.media_file_id,
                    caption=text,
                    reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
                )
            elif appeal.media_type == 'video':
                await bot.send_video(
                    chat_id=callback.from_user.id,
                    video=appeal.media_file_id,
                    caption=text,
                    reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
                )
            elif appeal.media_type == 'document':
                await bot.send_document(
                    chat_id=callback.from_user.id,
                    document=appeal.media_file_id,
                    caption=text,
                    reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
                )
        else:
            # Если нет медиа, редактируем существующее сообщение
            await callback.message.edit_text(
                text,
                reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
            )

        await callback.answer("📝 Статус изменен на 'В работе'")
    else:
        await callback.answer("❌ Ошибка")


@router.callback_query(F.data.startswith("close_"))
@catch_errors
async def close_appeal(callback: CallbackQuery, bot: Bot):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещен.")
        return

    appeal_id = int(callback.data.split("_")[1])
    db = services.db
    appeal = await db.update_appeal_status(appeal_id, 'closed', callback.from_user.id)

    if appeal:
        text = format_appeal_for_admin(appeal)

        # Проверяем, есть ли медиа в сообщении
        if appeal.media_type and appeal.media_file_id:
            # Если есть медиа, отправляем новое сообщение
            if appeal.media_type == 'photo':
                await bot.send_photo(
                    chat_id=callback.from_user.id,
                    photo=appeal.media_file_id,
                    caption=text,
                    reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
                )
            elif appeal.media_type == 'video':
                await bot.send_video(
                    chat_id=callback.from_user.id,
                    video=appeal.media_file_id,
                    caption=text,
                    reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
                )
            elif appeal.media_type == 'document':
                await bot.send_document(
                    chat_id=callback.from_user.id,
                    document=appeal.media_file_id,
                    caption=text,
                    reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
                )
        else:
            # Если нет медиа, редактируем существующее сообщение
            await callback.message.edit_text(
                text,
                reply_markup=kb.get_appeal_actions_keyboard(appeal_id)
            )

        await callback.answer("🔒 Обращение закрыто")
    else:
        await callback.answer("❌ Ошибка")


@router.callback_query(F.data == "back_to_list")
@catch_errors
async def back_to_list(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещен.")
        return
    db = services.db
    appeals = await db.get_all_appeals()
    await callback.message.edit_text(
        f"📋 Все обращения ({len(appeals)}):",
        reply_markup=kb.get_appeals_list_keyboard(appeals)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("page_"))
@catch_errors
async def change_page(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещен.")
        return

    page = int(callback.data.split("_")[1])
    db = services.db
    appeals = await db.get_all_appeals()

    await callback.message.edit_reply_markup(
        reply_markup=kb.get_appeals_list_keyboard(appeals, page)
    )
    await callback.answer()


@router.message(AdminStates.waiting_for_answer)
@catch_errors
async def wrong_answer_format(message: Message):
    await message.answer("❌ Пожалуйста, введите текстовый ответ на обращение.")