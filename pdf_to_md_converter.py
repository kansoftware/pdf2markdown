#!/usr/bin/env python3
"""
PDF to Markdown Converter CLI Tool

Конвертирует PDF-файлы в Markdown формат с использованием extractous.
Автоматически определяет наличие текстового слоя и применяет OCR при необходимости.
Оптимизирован для технической документации, программирования и архитектуры ПО.
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import List, Tuple
import io

try:
    from extractous import Extractor, TesseractOcrConfig
    import PyPDF2
except ImportError as e:
    print(f"Ошибка импорта: {e}")
    print("\nУстановите необходимые зависимости:")
    print("pip install extractous PyPDF2")
    sys.exit(1)


# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


class PDFToMarkdownConverter:
    """
    Класс для конвертации PDF файлов в Markdown.
    
    Attributes:
        input_dir (Path): Путь к входной папке с PDF файлами
        output_dir (Path): Путь к выходной папке для Markdown файлов
    """
    
    def __init__(self, input_dir: str, output_dir: str):
        """
        Инициализация конвертера.
        
        Args:
            input_dir: Путь к входной папке
            output_dir: Путь к выходной папке
        """
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        
        # Валидация входной папки
        if not self.input_dir.exists():
            raise ValueError(f"Входная папка не существует: {self.input_dir}")
        
        if not self.input_dir.is_dir():
            raise ValueError(f"Путь не является папкой: {self.input_dir}")
        
        # Создание выходной папки, если её нет
        self.output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Выходная папка подготовлена: {self.output_dir}")
    
    def get_pdf_files(self) -> List[Path]:
        """
        Получить список всех PDF файлов из входной папки.
        
        Returns:
            List[Path]: Список путей к PDF файлам
        """
        pdf_files = list(self.input_dir.glob("*.pdf"))
        pdf_files.extend(self.input_dir.glob("*.PDF"))  # Учитываем разный регистр
        
        # Удаляем дубликаты (если файл существует в обоих регистрах)
        unique_files = list(set(pdf_files))
        
        logger.info(f"Найдено PDF файлов: {len(unique_files)}")
        return sorted(unique_files)
    
    def has_text_layer(self, pdf_path: Path) -> Tuple[bool, int]:
        """
        Проверить наличие текстового слоя в PDF файле.
        
        Метод пытается извлечь текст из первых нескольких страниц PDF.
        Если текст найден (и это не просто пробелы), считается, что слой есть.
        
        Args:
            pdf_path: Путь к PDF файлу
            
        Returns:
            Tuple[bool, int]: (True если текстовый слой найден, количество страниц)
        """
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                total_pages = len(pdf_reader.pages)
                
                # Проверяем первые 3 страницы (или меньше, если страниц меньше)
                pages_to_check = min(3, total_pages)
                
                total_text = ""
                for page_num in range(pages_to_check):
                    page = pdf_reader.pages[page_num]
                    text = page.extract_text()
                    
                    if text:
                        total_text += text
                
                # Удаляем пробельные символы и проверяем длину
                cleaned_text = total_text.strip()
                
                # Если найдено больше 50 символов текста - считаем что слой есть
                # Порог в 50 символов помогает избежать ложных срабатываний на метаданные
                has_text = len(cleaned_text) > 50
                
                if has_text:
                    logger.debug(f"Текстовый слой найден в {pdf_path.name} ({len(cleaned_text)} символов, всего страниц: {total_pages})")
                else:
                    logger.debug(f"Текстовый слой НЕ найден в {pdf_path.name} (нужен OCR, всего страниц: {total_pages})")
                
                return has_text, total_pages
                
        except Exception as e:
            logger.warning(f"Ошибка при проверке текстового слоя {pdf_path.name}: {e}")
            # В случае ошибки предполагаем, что нужен OCR
            return False, 0
    
    def create_extractor(self, use_ocr: bool) -> Extractor:
        """
        Создать экстрактор с нужными настройками.
        
        Args:
            use_ocr: Использовать ли OCR
            
        Returns:
            Extractor: Настроенный экстрактор
        """
        if use_ocr:
            logger.debug("Создание экстрактора с OCR (rus+eng)")
            # Настройка OCR для русского и английского языков
            # Оптимально для технической документации
            extractor = Extractor().set_ocr_config(
                TesseractOcrConfig().set_language("rus+eng")
            )
        else:
            logger.debug("Создание стандартного экстрактора")
            extractor = Extractor()
        
        return extractor
    
    def convert_pdf_to_markdown(self, pdf_path: Path) -> Tuple[bool, str]:
        """
        Конвертировать один PDF файл в Markdown.
        
        Args:
            pdf_path: Путь к PDF файлу
            
        Returns:
            Tuple[bool, str]: (Успех операции, Сообщение об ошибке или успехе)
        """
        try:
            logger.info(f"Обработка: {pdf_path.name}")
            
            # Определяем наличие текстового слоя и количество страниц
            has_text, total_pages = self.has_text_layer(pdf_path)
            
            # Создаём экстрактор с нужными настройками
            use_ocr = not has_text
            if use_ocr:
                logger.info(f"  → Используется OCR для {pdf_path.name} ({total_pages} страниц)")
            else:
                logger.info(f"  → Извлечение текста из слоя для {pdf_path.name} ({total_pages} страниц)")
            
            extractor = self.create_extractor(use_ocr)
            
            # Извлекаем содержимое
            logger.debug(f"Начало извлечения из {pdf_path.name}")
            extractor = extractor.set_extract_string_max_length(5000000)
            extraction_result = extractor.extract_file_to_string(str(pdf_path))
            
            
            # extract_file_to_string возвращает кортеж (content, metadata)
            if isinstance(extraction_result, tuple):
                result, metadata = extraction_result
                
                # Проверяем критическое ограничение Apache Tika
                write_limit_reached = False
                if metadata and 'X-TIKA:EXCEPTION:write_limit_reached' in metadata:
                    write_limit_value = metadata['X-TIKA:EXCEPTION:write_limit_reached']
                    if isinstance(write_limit_value, list):
                        write_limit_reached = write_limit_value[0].lower() == 'true'
                    else:
                        write_limit_reached = str(write_limit_value).lower() == 'true'
                
                # Проверяем метаданные на наличие информации о страницах
                if metadata and 'pdf:charsPerPage' in metadata:
                    chars_per_page = metadata['pdf:charsPerPage']
                    pages_extracted = len(chars_per_page) if isinstance(chars_per_page, list) else 1
                    logger.info(f"  → Извлечено страниц: {pages_extracted}/{total_pages}")
                    
                    if pages_extracted < total_pages or write_limit_reached:
                        logger.warning(f"  ⚠ ВНИМАНИЕ: Извлечено только {pages_extracted} из {total_pages} страниц!")
                        
                        if write_limit_reached:
                            logger.error(f"  ✗ КРИТИЧНО: Достигнут лимит записи Apache Tika!")
                            logger.error(f"  ✗ Extractous имеет встроенное ограничение ~100MB текста")
                            logger.error(f"  ✗ Рекомендуется использовать альтернативные инструменты:")
                            logger.error(f"      • marker-pdf (pip install marker-pdf)")
                            logger.error(f"      • pypdf (pip install pypdf)")
                            logger.error(f"      • pdfplumber (pip install pdfplumber)")
                            logger.error(f"      • или разбить PDF на части")
                        else:
                            logger.warning(f"  ⚠ Возможные причины: ограничения extractous, повреждённый PDF, защита документа")
                else:
                    logger.debug(f"Получены метаданные: {metadata if metadata else 'нет'}")
            else:
                result = extraction_result
                metadata = None
                logger.warning(f"  ⚠ Не удалось получить метаданные для проверки полноты извлечения")
            
            # Проверяем результат
            if not result or len(result.strip()) == 0:
                return False, f"Извлечён пустой результат из {pdf_path.name}"
            
            # Подсчёт статистики извлечённого текста
            result_lines = result.split('\n')
            result_words = len(result.split())
            result_chars = len(result)
            
            logger.debug(f"Статистика извлечения: {result_chars} символов, {result_words} слов, {len(result_lines)} строк")
            
            # Формируем путь к выходному файлу
            output_path = self.output_dir / f"{pdf_path.stem}.md"
            
            # Сохраняем результат в Markdown файл
            with open(output_path, 'w', encoding='utf-8') as f:
                # Добавляем заголовок с метаданными
                f.write(f"# {pdf_path.stem}\n\n")
                f.write(f"*Конвертировано из: {pdf_path.name}*\n")
                f.write(f"*Метод: {'OCR (rus+eng)' if use_ocr else 'Извлечение текстового слоя'}*\n")
                
                # Добавляем информацию о страницах если есть
                if total_pages > 0:
                    f.write(f"*Страниц в оригинале: {total_pages}*\n")
                
                if metadata and 'pdf:charsPerPage' in metadata:
                    chars_per_page = metadata['pdf:charsPerPage']
                    pages_extracted = len(chars_per_page) if isinstance(chars_per_page, list) else 1
                    f.write(f"*Страниц обработано: {pages_extracted}*\n")
                    
                    if pages_extracted < total_pages:
                        f.write(f"\n**⚠️ ВНИМАНИЕ:** Обработано только {pages_extracted} из {total_pages} страниц. ")
                        f.write("Некоторый контент может отсутствовать.\n")
                
                f.write(f"*Размер результата: {result_chars:,} символов, {result_words:,} слов*\n\n")
                f.write("---\n\n")
                
                # Записываем извлечённый контент
                f.write(result)
            
            logger.info(f"  ✓ Успешно сохранено: {output_path.name}")
            return True, f"Успешно конвертирован: {pdf_path.name} → {output_path.name}"
            
        except Exception as e:
            error_msg = f"Ошибка при конвертации {pdf_path.name}: {str(e)}"
            logger.error(f"  ✗ {error_msg}")
            return False, error_msg
    
    def convert_all(self) -> dict:
        """
        Конвертировать все PDF файлы из входной папки.
        
        Returns:
            dict: Статистика конвертации
        """
        pdf_files = self.get_pdf_files()
        
        if not pdf_files:
            logger.warning("PDF файлы не найдены во входной папке")
            return {
                'total': 0,
                'success': 0,
                'failed': 0,
                'errors': []
            }
        
        stats = {
            'total': len(pdf_files),
            'success': 0,
            'failed': 0,
            'errors': []
        }
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Начало конвертации {stats['total']} файлов")
        logger.info(f"{'='*60}\n")
        
        for idx, pdf_file in enumerate(pdf_files, 1):
            logger.info(f"[{idx}/{stats['total']}] Обработка {pdf_file.name}")
            
            success, message = self.convert_pdf_to_markdown(pdf_file)
            
            if success:
                stats['success'] += 1
            else:
                stats['failed'] += 1
                stats['errors'].append(message)
            
            logger.info("")  # Пустая строка для разделения
        
        return stats
    
    def print_summary(self, stats: dict):
        """
        Вывести итоговую статистику конвертации.
        
        Args:
            stats: Словарь со статистикой
        """
        logger.info(f"\n{'='*60}")
        logger.info("ИТОГИ КОНВЕРТАЦИИ")
        logger.info(f"{'='*60}")
        logger.info(f"Всего файлов:       {stats['total']}")
        logger.info(f"Успешно:            {stats['success']}")
        logger.info(f"Ошибок:             {stats['failed']}")
        
        if stats['errors']:
            logger.info(f"\n{'='*60}")
            logger.info("СПИСОК ОШИБОК:")
            logger.info(f"{'='*60}")
            for error in stats['errors']:
                logger.error(f"  • {error}")
        
        logger.info(f"{'='*60}\n")


def main():
    """
    Главная функция - точка входа в приложение.
    """
    parser = argparse.ArgumentParser(
        description='Конвертация PDF файлов в Markdown с использованием extractous',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  %(prog)s ./input_pdfs ./output_markdown
  %(prog)s /path/to/pdfs /path/to/output --verbose
  %(prog)s ~/Documents/PDFs ~/Documents/Markdown -v

Приложение автоматически:
  • Определяет наличие текстового слоя в PDF
  • Использует OCR (rus+eng) для отсканированных документов
  • Извлекает текст из PDF с текстовым слоем
  • Сохраняет результат в Markdown формате

Оптимизировано для технической документации и программирования.
        """
    )
    
    parser.add_argument(
        'input_dir',
        type=str,
        help='Путь к входной папке с PDF файлами'
    )
    
    parser.add_argument(
        'output_dir',
        type=str,
        help='Путь к выходной папке для Markdown файлов'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Подробный вывод (DEBUG уровень логирования)'
    )
    
    parser.add_argument(
        '--version',
        action='version',
        version='%(prog)s 1.0.0'
    )
    
    args = parser.parse_args()
    
    # Настройка уровня логирования
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Включён режим подробного логирования")
    
    try:
        # Создание конвертера
        converter = PDFToMarkdownConverter(args.input_dir, args.output_dir)
        
        # Запуск конвертации
        stats = converter.convert_all()
        
        # Вывод итоговой статистики
        converter.print_summary(stats)
        
        # Возврат кода выхода
        if stats['failed'] > 0:
            sys.exit(1)  # Есть ошибки
        elif stats['total'] == 0:
            sys.exit(2)  # Нет файлов для обработки
        else:
            sys.exit(0)  # Всё успешно
            
    except ValueError as e:
        logger.error(f"Ошибка валидации: {e}")
        sys.exit(3)
    except KeyboardInterrupt:
        logger.warning("\n\nОперация прервана пользователем")
        sys.exit(130)
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
