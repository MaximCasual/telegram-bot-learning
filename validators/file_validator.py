from aiogram.types import Message
from typing import Tuple
from config import Config

class FileValidator:
    """Валидация файлов: размер и форматы"""

    def validate_file(self, message: Message) -> Tuple[bool, str]:
        """Проверяет файл на размер и формат"""
        size_valid, size_msg = self._validate_size(message)
        if not size_valid:
            return False, size_msg

        # Проверка формата
        format_valid, format_msg = self._validate_format(message)
        if not format_valid:
            return False, format_msg

        return True, "✅ Файл принят"

    def _validate_size(self, message: Message) -> Tuple[bool, str]:
        """Проверяет размер файла"""
        file_size = self._get_file_size(message)

        if file_size and file_size > Config.MAX_FILE_SIZE:
            size_mb = Config.MAX_FILE_SIZE // 1024 // 1024
            return False, f"❌ Файл слишком большой. Максимум {size_mb}MB"

        return True, ""

    def _validate_format(self, message: Message) -> Tuple[bool, str]:
        """Проверяет формат файла"""
        if message.photo:
            return True, ""  # Фото всегда допустимы (JPG/PNG)

        elif message.video:
            file_name = getattr(message.video, 'file_name', 'video.mp4').lower()
            if not any(file_name.endswith(ext) for ext in Config.SUPPORTED_FILE_TYPES):
                supported_formats = ', '.join(set(ext for ext in Config.SUPPORTED_FILE_TYPES if ext in ['.mp4', '.mov', '.avi']))
                return False, f"❌ Формат видео не поддерживается. Доступные форматы: {supported_formats}"

        elif message.document:
            file_name = getattr(message.document, 'file_name', 'document').lower()
            if not any(file_name.endswith(ext) for ext in Config.SUPPORTED_FILE_TYPES):
                supported_formats = ', '.join(set(ext for ext in Config.SUPPORTED_FILE_TYPES if ext in ['.pdf', '.doc', '.docx']))
                return False, f"❌ Формат документа не поддерживается. Доступные форматы: {supported_formats}"

        return True, ""

    def _get_file_size(self, message: Message) -> int:
        """Получает размер файла"""
        if message.photo:
            return message.photo[-1].file_size
        elif message.video:
            return message.video.file_size
        elif message.document:
            return message.document.file_size
        return 0

file_validator = FileValidator()