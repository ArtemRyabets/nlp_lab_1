import json
import re
import requests
from bs4 import BeautifulSoup


class WikiContentLoader:
    """Клас для завантаження сирого HTML-контенту з Вікіпедії."""

    def __init__(self, url: str):
        self.url = url
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

    def get_html(self) -> str:
        """Виконує HTTP-запит та повертає текст сторінки."""
        try:
            response = requests.get(self.url, headers=self.headers, timeout=12)
            response.raise_for_status()
            return response.text
        except requests.RequestException as error:
            print(f"Помилка при отриманні даних з мережі: {error}")
            return ""


class TextExtractor:
    """Клас для парсингу HTML-структури та виділення текстових абзаців."""

    @staticmethod
    def extract_paragraphs(html_text: str) -> dict:
        """Парсить HTML, витягує заголовок статті та всі інформаційні абзаци."""
        if not html_text:
            return {}

        soup = BeautifulSoup(html_text, "html.parser")

        # Отримання головного заголовка сторінки
        title_node = soup.find("h1", id="firstHeading")
        page_title = title_node.text.strip() if title_node else "Невідома стаття"

        # Пошук основного контенту статті
        main_content = soup.find("div", id="mw-content-text")
        raw_paragraphs = []

        if main_content:
            # Збираємо текст тільки з тегів <p> всередині основного контенту
            raw_paragraphs = [
                p.get_text() for p in main_content.find_all("p") if p.get_text().strip()
            ]

        return {"title": page_title, "paragraphs": raw_paragraphs}


class TextCleanerNLP:
    """Клас для фільтрації тексту від специфічного веб-шуму та розмітки."""

    @staticmethod
    def filter_noise(raw_text: str) -> str:
        """Проводить глибоке очищення тексту за допомогою регулярних виразів."""
        # 1. Видалення квадратних дужок зі згадками першоджерел (наприклад: [1], [12, 13], [2–5])
        clean_step = re.sub(r"\[\d+(?:\s*[-–,]\s*\d+)*\]", "", raw_text)

        # 2. Видалення сервісних позначок Вікіпедії типу [джерело?]
        clean_step = re.sub(r"\[\s*джерело\s*\?\s*\]", "", clean_step)

        # 3. Видалення нетипових технічних спецсимволів, зберігаючи пунктуацію, українські та англійські букви
        clean_step = re.sub(r"[^\w\s\d.,!?;:«»\"'()\-–—’]", "", clean_step)

        # 4. Нормалізація пробілів (схлопування багатьох послідовних пробілів в один)
        clean_step = re.sub(r" +", " ", clean_step)

        # 5. Очищення від надлишкових порожніх рядків та переносів
        final_text = re.sub(r"\n+", "\n", clean_step).strip()

        return final_text


class JSONResultSaver:
    """Клас для структурування та збереження результатів обробки."""

    @staticmethod
    def save(data: dict, output_path: str) -> None:
        """Записує словник у файл формату JSON із кодуванням UTF-8."""
        try:
            with open(output_path, "w", encoding="utf-8") as json_file:
                json.dump(data, json_file, ensure_ascii=False, indent=4)
            print(f"[Успішно] Результати збережено у: {output_path}")
        except IOError as err:
            print(f"Помилка запису файлу: {err}")


def main():
    # Цільовий URL: стаття Вікіпедії про Обробку природної мови
    target_url = "https://uk.wikipedia.org/wiki/%D0%9E%D0%B1%D1%80%D0%BE%D0%B1%D0%BA%D0%B0_%D0%BF%D1%80%D0%B8%D1%80%D0%BE%D0%B4%D0%BD%D0%BE%D1%97_%D0%BC%D0%BE%D0%B2%D0%B8"

    print("--- Етап 1. Отримання та парсинг даних з веб-ресурсу ---")
    loader = WikiContentLoader(target_url)
    html_data = loader.get_html()

    if not html_data:
        print("[Помилка] Скрапінг не вдався. Завершення роботи.")
        return

    extracted_data = TextExtractor.extract_paragraphs(html_data)
    full_raw_text = "\n".join(extracted_data["paragraphs"])

    print("--- Етап 2. Попередня NLP-фільтрація інформаційного контенту ---")
    processed_text = TextCleanerNLP.filter_noise(full_raw_text)

    # Розрахунок кількісних характеристик для звіту
    initial_length = len(full_raw_text)
    final_length = len(processed_text)
    removed_chars_count = initial_length - final_length

    # Формування підсумкової структури даних
    final_payload = {
        "metadata": {
            "title": extracted_data["title"],
            "url": target_url,
            "language": "uk",
            "extracted_paragraphs_count": len(extracted_data["paragraphs"]),
        },
        "metrics": {
            "raw_characters_size": initial_length,
            "cleaned_characters_size": final_length,
            "removed_noise_characters": removed_chars_count,
            "purity_ratio": round((final_length / initial_length) * 100, 2),
        },
        "content": {"cleaned_text": processed_text},
    }

    print("--- Етап 3. Систематизація даних та збереження у файл ---")
    output_filename = "cleaned_nlp_data.json"
    JSONResultSaver.save(final_payload, output_filename)

    # Виведення підсумків у консоль
    print("\n========= МЕТРИКИ ВИКОНАННЯ =========")
    print(f"Успішно оброблено абзаців: {final_payload['metadata']['extracted_paragraphs_count']}")
    print(f"Кількість символів до очищення: {initial_length}")
    print(f"Кількість символів після фільтрації: {final_length}")
    print(f"Видалено інформаційного сміття (сноски, спецсимволи): {removed_chars_count}")
    print(f"Відсоток корисного тексту (Purity Ratio): {final_payload['metrics']['purity_ratio']}%")
    print("=====================================")


if __name__ == "__main__":
    main()