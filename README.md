# MCP Bot — бот для работы с базой товаров

Проект состоит из двух частей: **MCP-сервер** (product-mcp) с базой товаров и **Telegram-бот**, который подключается к серверу по HTTP и использует OpenAI для выбора инструментов.

## Структура проекта

```
mcp_bot/
├── mcp_server/          # MCP-сервер (product-mcp)
│   ├── server.py        # FastAPI, HTTP API инструментов
│   ├── db.py            # SQLite, таблица products
│   ├── tools.py         # Товары + безопасный калькулятор
│   ├── open_apis.py     # Открытые API: CoinGecko, Open-Meteo (погода), перевод через OpenAI
│   ├── products.db      # Создаётся при первом запуске
│   └── requirements.txt
├── telegram_bot/        # Telegram-бот
│   ├── bot.py           # Логика бота, вызов OpenAI и MCP
│   ├── bot_prompt.txt   # Системный промпт для LLM
│   ├── config.py        # Загрузка TELEGRAM_API_TOKEN, OPENAI_API_KEY из .env
│   ├── mcp_client.py    # Вызов MCP по HTTP
│   └── requirements.txt
├── docs/                # Описание проекта (не используется при работе бота)
│   └── common_prompt.txt
├── .env.example
└── README.md
```

## Запуск

### 1. Установка зависимостей

```bash
# MCP-сервер
cd mcp_server
pip install -r requirements.txt

# Бот (в корне проекта или из telegram_bot)
cd telegram_bot
pip install -r requirements.txt
```

Или из корня:

```bash
pip install -r mcp_server/requirements.txt
pip install -r telegram_bot/requirements.txt
```

### 2. Настройка .env

Скопируйте пример и заполните ключи:

```bash
cp .env.example .env
# Отредактируйте .env: TELEGRAM_API_TOKEN, OPENAI_API_KEY
```

Перевод («переведи на английский …») выполняется через **OpenAI** (те же `OPENAI_API_KEY` и `OPENAI_MODEL`, что и для бота). Дополнительные ключи не нужны.

### 3. Запуск MCP-сервера

Из каталога `mcp_server`:

```bash
python3 server.py
```

(или `python server.py`, если в системе задана команда `python`)

Сервер будет доступен по адресу `http://localhost:8001`. При первом запуске создаётся БД и заполняется 100 тестовыми товарами.

### 4. Запуск бота

В отдельном терминале, **из корня проекта** `mcp_bot`:

```bash
python -m telegram_bot.bot
```

Убедитесь, что перед запуском бота MCP-сервер уже запущен.

## Использование бота

Пользователь может писать обычным языком, например:

- «покажи все товары»
- «найди чай»
- «покажи товары в категории электроника»
- «найди товар 20»
- «добавь товар яблоки 120 фрукты»
- «сколько будет 2+2»
- «какой курс биткоина» / «цена эфира»
- «какая погода в Москве» / «погода в Берлине»
- «переведи на английский привет»

Бот отправляет запрос в OpenAI, при необходимости вызывает нужный MCP-инструмент и отвечает структурированно. Если запрос непонятен — задаёт уточняющий вопрос.

## MCP-инструменты (API сервера)

| Инструмент       | Описание |
|------------------|----------|
| `list_products`  | Список всех товаров |
| `find_product`   | Поиск по имени (параметр `name`) |
| `find_category`  | Поиск по категории (параметр `category`) |
| `find_by_id`     | Товар по id (параметр `id`) |
| `add_product`    | Добавить товар (`name`, `category`, `price`) |
| `calculate`      | Безопасный калькулятор (параметр `expression`) |
| `get_crypto_price` | Цена криптовалюты в USD — CoinGecko, без ключа (`coin`: bitcoin, eth и т.д.) |
| `get_weather` | Погода в городе — Open-Meteo, без ключа (`city`: название города, geocoding → координаты → погода) |
| `translate_text` | Перевод текста через OpenAI (`text`, `target_lang`, опционально `source_lang`). Использует OPENAI_API_KEY из .env |

- Схема инструментов: `GET http://localhost:8001/mcp/tools`
- Вызов: `POST http://localhost:8001/mcp/call` с телом `{"tool": "имя", "arguments": {...}}`

## Требования

- Python 3.10+
- Токен Telegram-бота (BotFather)
- API-ключ OpenAI
