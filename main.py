import asyncio
import os
import sys

# Добавляем текущую директорию в путь для импортов
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

# Импорты из текущей директории
from config import Config
from database import Database
from utils.utils import AppealService
from cache import RedisCache
import services


# Проверяем существование папки handlers
handlers_path = os.path.join(current_dir, 'handlers')
if os.path.exists(handlers_path):
    from handlers.user_handlers import router as user_router
    from handlers.admin_handlers import router as admin_router
else:
    print("❌ Папка handlers не найдена!")
    sys.exit(1)

# Логирование
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main():
    try:
        logger.info("🤖 Запуск бота...")

        # Проверяем токен
        if not Config.BOT_TOKEN:
            logger.error("❌ BOT_TOKEN не найден!")
            return

        # Инициализация Redis кэша
        cache = None
        try:
            cache = RedisCache(Config.REDIS_URL)
            await cache.initialize()
            # Проверяем реальное подключение
            if cache.is_available:
                # Пробуем выполнить тестовую операцию
                test_key = "test:connection"
                await cache._redis.set(test_key, "1", ex=1)
                await cache._redis.delete(test_key)
                print("✅ Redis кэш успешно инициализирован и протестирован")
            else:
                print("⚠️ Redis кэш недоступен, бот будет работать без кэширования")
                cache = None
        except Exception as e:
            print(f"⚠️ Ошибка инициализации Redis: {e}")
            print("⚠️ Бот будет работать без кэширования")
            cache = None

        # Инициализация бота и диспетчера
        bot = Bot(token=Config.BOT_TOKEN)
        db = Database(Config.DATABASE_URL, cache=cache)
        appeal_service = AppealService(bot, db)
        # Сохраняем экземпляры в контейнере services для использования в хендлерах
        services.db = db
        services.appeal_service = appeal_service
        storage = MemoryStorage()
        dp = Dispatcher(storage=storage)

        # Пример: appeal_service можно передавать в роутеры/хендлеры через контекст или параметры
        # dp.include_router(user_router(appeal_service=appeal_service))
        # dp.include_router(admin_router(appeal_service=appeal_service))

        dp.include_router(user_router)
        dp.include_router(admin_router)

        # Создание таблиц в БД
        try:
            await db.create_tables()
            logger.info("✅ Таблицы базы данных созданы")
        except Exception as e:
            logger.error(f"❌ Ошибка создания таблиц БД: {e}")
            return

        # Запуск бота
        logger.info("✅ Бот успешно запущен!")
        bot_info = await bot.get_me()
        logger.info(f"🤖 Бот: @{bot_info.username}")
        logger.info(f"👨‍💼 Админы: {Config.ADMIN_IDS}")
        logger.info(f"🎯 Ректор: {Config.RECTOR_TELEGRAM_ID}")

        await dp.start_polling(bot)
        # Передайте db в роутеры или сервисы, если требуется

    except Exception as e:
        logger.error(f"❌ Ошибка запуска бота: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())