#!/usr/bin/env python3
"""
Large PDF to Markdown Converter - альтернативный метод для больших документов

Использует pypdf для постраничной обработки, обходя лимиты Apache Tika.
Для документов, которые не удаётся обработать через extractous.
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import List

try:
    from pypdf import PdfReader
except ImportError:
    print("Ошибка: Не найдена библиотека pypdf")
    print("Установите: pip install pypdf")
    sys.exit(1)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


class LargePDFConverter:
    """
    Конвертер больших PDF файлов в Markdown.
    Обрабатывает документы постранично, избегая лимитов памяти.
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
        
        if not self.input_dir.exists():
            raise ValueError(f"Входная папка не существует: {self.input_dir}")
        
        if not self.input_dir.is_dir():
            raise ValueError(f"Путь не является папкой: {self.input_dir}")
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Выходная папка подготовлена: {self.output_dir}")
    
    def get_pdf_files(self) -> List[Path]:
        """Получить список всех PDF файлов."""
        pdf_files = list(self.input_dir.glob("*.pdf"))
        pdf_files.extend(self.input_dir.glob("*.PDF"))
        unique_files = list(set(pdf_files))
        logger.info(f"Найдено PDF файлов: {len(unique_files)}")
        return sorted(unique_files)
    
    def convert_pdf(self, pdf_path: Path) -> tuple[bool, str]:
        """
        Конвертировать PDF в Markdown постранично.
        
        Args:
            pdf_path: Путь к PDF файлу
            
        Returns:
            Tuple[bool, str]: (Успех, Сообщение)
        """
        try:
            logger.info(f"Обработка: {pdf_path.name}")
            
            # Открываем PDF
            reader = PdfReader(str(pdf_path))
            total_pages = len(reader.pages)
            logger.info(f"  → Страниц в документе: {total_pages}")
            
            # Получаем метаданные
            metadata = reader.metadata
            title = metadata.title if metadata and metadata.title else pdf_path.stem
            
            output_path = self.output_dir / f"{pdf_path.stem}.md"
            
            # Статистика
            total_chars = 0
            total_words = 0
            pages_with_text = 0
            pages_processed = 0
            
            with open(output_path, 'w', encoding='utf-8') as f:
                # Заголовок
                f.write(f"# {title}\n\n")
                f.write(f"*Конвертировано из: {pdf_path.name}*\n")
                f.write(f"*Метод: Постраничная обработка (pypdf)*\n")
                f.write(f"*Всего страниц: {total_pages}*\n\n")
                f.write("---\n\n")
                
                # Обрабатываем каждую страницу
                for page_num in range(total_pages):
                    try:
                        page = reader.pages[page_num]
                        text = page.extract_text()
                        
                        pages_processed += 1
                        
                        if text and text.strip():
                            pages_with_text += 1
                            
                            # Очистка текста
                            text = text.strip()
                            
                            # Статистика
                            total_chars += len(text)
                            total_words += len(text.split())
                            
                            # Добавляем маркер страницы (опционально)
                            f.write(f"\n<!-- Страница {page_num + 1} -->\n\n")
                            f.write(text)
                            f.write("\n\n")
                        
                        # Прогресс каждые 10 страниц
                        if (page_num + 1) % 10 == 0:
                            logger.info(f"  → Обработано {page_num + 1}/{total_pages} страниц...")
                        
                    except Exception as e:
                        logger.warning(f"  ⚠ Ошибка на странице {page_num + 1}: {e}")
                        continue
                
                # Итоговая статистика в конце файла
                f.write("\n\n---\n\n")
                f.write("## Статистика конвертации\n\n")
                f.write(f"- Всего страниц: {total_pages}\n")
                f.write(f"- Обработано: {pages_processed}\n")
                f.write(f"- Страниц с текстом: {pages_with_text}\n")
                f.write(f"- Извлечено символов: {total_chars:,}\n")
                f.write(f"- Извлечено слов: {total_words:,}\n")
            
            logger.info(f"  ✓ Успешно: {pages_with_text}/{total_pages} страниц с текстом")
            logger.info(f"  ✓ Сохранено: {output_path.name}")
            logger.info(f"  ✓ Размер: {total_chars:,} символов, {total_words:,} слов")
            
            return True, f"Успешно: {pdf_path.name}"
            
        except Exception as e:
            error_msg = f"Ошибка при обработке {pdf_path.name}: {str(e)}"
            logger.error(f"  ✗ {error_msg}")
            return False, error_msg
    
    def convert_all(self) -> dict:
        """Конвертировать все PDF файлы."""
        pdf_files = self.get_pdf_files()
        
        if not pdf_files:
            logger.warning("PDF файлы не найдены")
            return {'total': 0, 'success': 0, 'failed': 0, 'errors': []}
        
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
            
            success, message = self.convert_pdf(pdf_file)
            
            if success:
                stats['success'] += 1
            else:
                stats['failed'] += 1
                stats['errors'].append(message)
            
            logger.info("")
        
        return stats
    
    def print_summary(self, stats: dict):
        """Вывести итоговую статистику."""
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
    """Главная функция."""
    parser = argparse.ArgumentParser(
        description='Конвертация больших PDF в Markdown (постраничная обработка)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Этот инструмент предназначен для обработки больших PDF документов,
которые не удаётся конвертировать через extractous из-за лимитов Apache Tika.

Использует постраничную обработку через pypdf, что позволяет:
  • Обрабатывать документы любого размера
  • Избегать лимитов памяти (~100MB текста)
  • Получать полный контент из всех страниц

Примеры:
  %(prog)s ./input ./output
  %(prog)s ~/Documents/PDFs ~/Documents/Markdown -v

Для документов с OCR (отсканированные) используйте основной скрипт
с библиотекой extractous.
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
        help='Подробный вывод'
    )
    
    parser.add_argument(
        '--version',
        action='version',
        version='%(prog)s 1.0.0'
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    try:
        converter = LargePDFConverter(args.input_dir, args.output_dir)
        stats = converter.convert_all()
        converter.print_summary(stats)
        
        if stats['failed'] > 0:
            sys.exit(1)
        elif stats['total'] == 0:
            sys.exit(2)
        else:
            sys.exit(0)
            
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
