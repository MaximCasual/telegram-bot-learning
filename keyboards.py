from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder


def get_main_menu():
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="📝 Оставить обращение"))
    builder.add(KeyboardButton(text="ℹ️ Помощь"))
    builder.add(KeyboardButton(text="📞 Контакты"))
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)


def get_anonymous_choice():
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="👤 От своего имени", callback_data="anonymous_no"))
    builder.add(InlineKeyboardButton(text="🎭 Анонимно", callback_data="anonymous_yes"))
    builder.adjust(1)
    return builder.as_markup()


def get_cancel_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="❌ Отмена"))
    return builder.as_markup(resize_keyboard=True)


def get_media_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="✅ Завершить обращение"))
    builder.add(KeyboardButton(text="❌ Отменить прикрепление файлов"))
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)


def get_admin_menu():
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="📊 Статистика"))
    builder.add(KeyboardButton(text="📨 Новые обращения"))
    builder.add(KeyboardButton(text="📝 В работе"))
    builder.add(KeyboardButton(text="📋 Все обращения"))
    builder.add(KeyboardButton(text="🔙 В главное меню"))
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)


def get_appeals_list_keyboard(appeals, current_page=0, appeals_per_page=5):
    builder = InlineKeyboardBuilder()

    start_idx = current_page * appeals_per_page
    end_idx = start_idx + appeals_per_page
    current_appeals = appeals[start_idx:end_idx]

    for appeal in current_appeals:
        status_icon = "🆕" if appeal.status == 'new' else "✅" if appeal.status == 'answered' else "🔒" if appeal.status == 'closed' else "📝"
        builder.add(InlineKeyboardButton(
            text=f"{status_icon} #{appeal.id} {appeal.created_at.strftime('%d.%m %H:%M')}",
            callback_data=f"view_appeal_{appeal.id}"
        ))

    # Навигация
    nav_buttons = []
    if current_page > 0:
        nav_buttons.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"page_{current_page - 1}"))
    if end_idx < len(appeals):
        nav_buttons.append(InlineKeyboardButton(text="Вперед ➡️", callback_data=f"page_{current_page + 1}"))

    if nav_buttons:
        builder.row(*nav_buttons)

    builder.row(InlineKeyboardButton(text="🔙 В меню", callback_data="admin_menu"))

    return builder.as_markup()


def get_appeal_actions_keyboard(appeal_id):
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="✍️ Ответить", callback_data=f"answer_{appeal_id}"))
    builder.add(InlineKeyboardButton(text="📝 В работе", callback_data=f"inprogress_{appeal_id}"))
    builder.add(InlineKeyboardButton(text="🔒 Закрыть", callback_data=f"close_{appeal_id}"))
    builder.add(InlineKeyboardButton(text="📋 К списку", callback_data="back_to_list"))
    builder.adjust(2)
    return builder.as_markup()


def get_back_to_admin_menu():
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="🔙 В меню админа", callback_data="admin_menu"))
    return builder.as_markup()


def get_cancel_admin_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="❌ Отмена ответа"))
    return builder.as_markup(resize_keyboard=True)