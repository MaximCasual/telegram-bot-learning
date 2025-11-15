import os
from dotenv import load_dotenv

# Загружаем .env файл
load_dotenv()


class Config:
    # Получаем BOT_TOKEN
    BOT_TOKEN = os.getenv('BOT_TOKEN', "")

    # Redis configuration
    REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost')

    # Если BOT_TOKEN не указан, используем значение по умолчанию
    if not BOT_TOKEN:
        BOT_TOKEN = ""

    # Обрабатываем ADMIN_IDS
    try:
        admin_ids_str = os.getenv('ADMIN_IDS', '')
        ADMIN_IDS = [int(id_str.strip()) for id_str in admin_ids_str.split(',') if id_str.strip()]
    except ValueError as e:
        print(f"⚠️ Ошибка в формате ADMIN_IDS: {e}")
        ADMIN_IDS = [63594218]

    # Обрабатываем RECTOR_TELEGRAM_ID
    try:
        rector_id_str = os.getenv('RECTOR_TELEGRAM_ID', '')  # 63594218
        RECTOR_TELEGRAM_ID = int(rector_id_str.strip()) if rector_id_str.strip() else 63594218
    except ValueError:
        print("⚠️ Ошибка в формате RECTOR_TELEGRAM_ID")
        RECTOR_TELEGRAM_ID = 63594218

    DATABASE_URL = os.getenv('DATABASE_URL', '')

    # Настройки бота
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    SUPPORTED_FILE_TYPES = ['.jpg', '.jpeg', '.png', '.mp4', '.mov', '.avi', '.pdf', '.doc', '.docx']
    MAX_CAPS_RATIO = 0.4  # 40% заглавных букв
    MAX_REPEAT_CHARS = 5

print("✅ Конфигурация загружена успешно!")