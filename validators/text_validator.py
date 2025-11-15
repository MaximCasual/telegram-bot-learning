import re
import os
from typing import Tuple, List
from config import Config


class InputValidator:
    """Валидация пользовательского ввода: ссылки, капслок, спам, запрещенные слова"""

    def __init__(self):
        self.compiled_url_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.URL_PATTERNS]
        self.forbidden_words = self._load_forbidden_words()
        self.compiled_forbidden_patterns = self._compile_forbidden_patterns()

    # Регулярки для ссылок
    URL_PATTERNS = [
        r'https?://[^\s]+',
        r'www\.[^\s]+',
        r'[a-zA-Z0-9-]+\.[a-zA-Z]{2,}(?:\/[^\s]*)?',
        r't\.me/[^\s]+',
        r'@[a-zA-Z0-9_]{5,}'
    ]

    def _load_forbidden_words(self) -> List[str]:
        """Загружает запрещенные слова из файлов"""
        words = []
        filter_words_dir = os.path.join(os.path.dirname(__file__), 'filter_words')

        if not os.path.exists(filter_words_dir):
            return []

        for filename in os.listdir(filter_words_dir):
            if filename.endswith('.txt'):
                filepath = os.path.join(filter_words_dir, filename)
                words.extend(self._load_words_from_file(filepath))

        return list(set(words))  # Убираем дубликаты

    def _load_words_from_file(self, filepath: str) -> List[str]:
        """Загружает слова из файла"""
        words = []
        if not os.path.exists(filepath):
            return words

        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and not line.startswith('//'):
                    words.append(line.lower())
        return words

    def _compile_forbidden_patterns(self) -> List[re.Pattern]:
        """Компилирует паттерны для запрещенных слов"""
        patterns = []
        for word in self.forbidden_words:
            try:
                pattern = re.compile(rf'\b{re.escape(word)}\b', re.IGNORECASE)
                patterns.append(pattern)
            except re.error:
                continue
        return patterns

    def validate_text(self, text: str) -> Tuple[bool, str]:
        """Валидация текста"""
        if not text or not text.strip():
            return False, "❌ Текст не может быть пустым."

        text = text.strip()

        if self._has_links(text):
            return False, "❌ В тексте обнаружены ссылки."

        caps_result = self._check_caps_lock(text)
        if not caps_result[0]:
            return caps_result

        spam_result = self._check_spam(text)
        if not spam_result[0]:
            return spam_result

        # Проверяем запрещенные слова только если они есть в списке
        if self.forbidden_words:
            forbidden_result = self._check_forbidden_words(text)
            if not forbidden_result[0]:
                return forbidden_result

        return True, "✅ Текст прошел проверку."

    def _has_links(self, text: str) -> bool:
        """Проверка на наличие ссылок"""
        return any(pattern.search(text) for pattern in self.compiled_url_patterns)

    def _check_caps_lock(self, text: str) -> Tuple[bool, str]:
        """Проверка на капслок"""
        letters = [c for c in text if c.isalpha()]
        if not letters:
            return True, ""

        capital_count = sum(1 for c in letters if c.isupper() or c in 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ')
        ratio = capital_count / len(letters)

        if ratio > Config.MAX_CAPS_RATIO:
            return False, "❌ Слишком много заглавных букв. Пожалуйста, не используйте КАПСЛОК."

        return True, ""

    def _check_spam(self, text: str) -> Tuple[bool, str]:
        """Проверка на спам"""
        if re.search(r'(.)\1{' + str(Config.MAX_REPEAT_CHARS) + ',}', text):
            return False, "❌ Текст содержит подозрительные повторения символов."

        words = text.lower().split()
        word_count = {}
        for word in words:
            if len(word) > 3:
                word_count[word] = word_count.get(word, 0) + 1
                if word_count[word] > 5:
                    return False, "❌ Текст содержит многократные повторения."

        return True, ""

    def _check_forbidden_words(self, text: str) -> Tuple[bool, str]:
        """Проверка на запрещенные слова"""
        for pattern in self.compiled_forbidden_patterns:
            if pattern.search(text):
                return False, "❌ Текст содержит запрещенные слова."
        return True, ""


input_validator = InputValidator()