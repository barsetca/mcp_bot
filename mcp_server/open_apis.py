"""Инструменты для открытых API: CoinGecko, Open-Meteo (погода), перевод через OpenAI."""
import json
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path

# Загрузка .env из корня проекта
try:
    from dotenv import load_dotenv
    _root = Path(__file__).resolve().parent.parent
    load_dotenv(_root / ".env")
except ImportError:
    pass

import os

COINGECKO_BASE = "https://api.coingecko.com/api/v3"
GEOCODING_BASE = "https://geocoding-api.open-meteo.com/v1"
FORECAST_BASE = "https://api.open-meteo.com/v1"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

# WMO коды погоды (Open-Meteo) -> краткое описание
WEATHER_CODES = {
    0: "ясно",
    1: "преимущественно ясно",
    2: "переменная облачность",
    3: "пасмурно",
    45: "туман",
    48: "изморозь",
    51: "морось",
    53: "морось",
    55: "морось",
    61: "дождь",
    63: "дождь",
    65: "ливень",
    71: "снег",
    73: "снег",
    75: "снег",
    77: "снег",
    80: "ливень",
    81: "ливень",
    82: "ливень",
    85: "снег",
    86: "снег",
    95: "гроза",
    96: "гроза с градом",
    99: "гроза с градом",
}

# Транслитерация кириллицы в латиницу для геокодинга (поиск по латинскому названию)
_CYRILLIC_TO_LATIN = str.maketrans(
    "абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ",
    "abvgdeejzijklmnoprstufhzcss_y_euaABVGDEEJZIJKLMNOPRSTUFHZCSS_Y_EUA",
)

def _transliterate_cyrillic(text: str) -> str:
    """Преобразует кириллицу в латиницу для запроса к геокодингу."""
    return text.translate(_CYRILLIC_TO_LATIN)


# Популярные монеты: символ -> id CoinGecko
COIN_IDS = {
    "btc": "bitcoin", "bitcoin": "bitcoin",
    "eth": "ethereum", "ethereum": "ethereum",
    "usdt": "tether", "tether": "tether",
    "bnb": "binancecoin", "binancecoin": "binancecoin",
    "sol": "solana", "solana": "solana",
    "xrp": "ripple", "ripple": "ripple",
    "usdc": "usd-coin", "doge": "dogecoin", "dogecoin": "dogecoin",
    "ton": "the-open-network", "ada": "cardano", "cardano": "cardano",
    "trx": "tron", "tron": "tron", "avax": "avalanche-2",
    "dot": "polkadot", "polkadot": "polkadot", "matic": "matic-network",
    "ltc": "litecoin", "litecoin": "litecoin",
    "shib": "shiba-inu", "shiba": "shiba-inu",
}


def _get(url: str, timeout: int = 15) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def _post(url: str, data: dict, timeout: int = 15) -> dict:
    body = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def get_crypto_price(coin: str) -> dict:
    """
    Текущая цена криптовалюты в USD (CoinGecko, без ключа).
    coin: id или символ, например bitcoin, btc, ethereum, eth.
    """
    coin = (coin or "").strip().lower()
    if not coin:
        return {"error": "Укажите монету (например: bitcoin, btc, ethereum)."}
    coin_id = COIN_IDS.get(coin) or coin.replace(" ", "-")
    try:
        url = f"{COINGECKO_BASE}/simple/price?ids={urllib.parse.quote(coin_id)}&vs_currencies=usd&include_24hr_change=true"
        data = _get(url)
        if coin_id not in data:
            return {"error": f"Монета «{coin}» не найдена. Попробуйте: bitcoin, ethereum, solana."}
        info = data[coin_id]
        price = info.get("usd")
        change = info.get("usd_24h_change")
        result = {"coin": coin_id, "price_usd": price}
        if change is not None:
            result["change_24h_percent"] = round(change, 2)
        return result
    except urllib.error.HTTPError as e:
        return {"error": f"Ошибка API: {e.code}"}
    except Exception as e:
        return {"error": str(e)}


def _geocode_city(name: str) -> list:
    """Запрос к Open-Meteo Geocoding API, возвращает список результатов."""
    params = urllib.parse.urlencode({"name": name, "count": 10})
    url = f"{GEOCODING_BASE}/search?{params}"
    geo = _get(url)
    return geo.get("results", [])


def get_weather(city: str) -> dict:
    """
    Погода в городе (Open-Meteo, без ключа).
    city: название города → geocoding → координаты → текущая погода.
    Возвращает: температура °C, ветер (скорость и направление), условия.
    Для отображения используется имя, которое ввёл пользователь (city_display).
    """
    city = (city or "").strip()
    if not city:
        return {"error": "Укажите название города."}
    try:
        queries = [city]
        if "_" in city:
            queries.append(city.replace("_", "-"))
        latin = _transliterate_cyrillic(city)
        if latin != city:
            queries.append(latin)
        results = []
        for q in queries:
            results = _geocode_city(q)
            if results:
                break
        if not results:
            return {"error": f"Город «{city}» не найден."}
        loc = results[0]
        lat = loc.get("latitude")
        lon = loc.get("longitude")
        if lat is None or lon is None:
            return {"error": "Не удалось получить координаты города."}
        params = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "current_weather": "true"})
        url = f"{FORECAST_BASE}/forecast?{params}"
        data = _get(url)
        cw = data.get("current_weather", {})
        if not cw:
            return {"error": "Нет данных о погоде."}
        temp = cw.get("temperature")
        wind_speed = cw.get("windspeed")
        wind_dir = cw.get("winddirection")
        code = cw.get("weathercode", 0)
        conditions = WEATHER_CODES.get(code, f"код {code}")
        return {
            "city": loc.get("name", city),
            "city_display": city,
            "temperature": temp,
            "wind_speed_kmh": wind_speed,
            "wind_direction": wind_dir,
            "conditions": conditions,
        }
    except urllib.error.HTTPError as e:
        return {"error": f"Ошибка API: {e.code}"}
    except Exception as e:
        return {"error": str(e)}


def translate_text(text: str, source_lang: str = "auto", target_lang: str = "ru") -> dict:
    """
    Перевод текста через OpenAI (Chat Completions).
    Использует OPENAI_API_KEY и OPENAI_MODEL из .env (те же, что и у бота).
    source_lang: код языка или "auto" для автоопределения (подсказка для модели).
    target_lang: код или название языка перевода (ru, en, английский и т.д.).
    """
    text = (text or "").strip()
    if not text:
        return {"error": "Укажите текст для перевода."}
    if not OPENAI_API_KEY:
        return {"error": "Не задан OPENAI_API_KEY в .env. Перевод выполняется через OpenAI."}
    target = (target_lang or "ru").strip()
    if not target:
        target = "ru"
    try:
        from openai import OpenAI
        client = OpenAI(api_key=OPENAI_API_KEY)
        system = (
            "You are a translator. Translate the user's message into the requested language. "
            "Reply only with the translation, no explanations, no quotes around the result."
        )
        user_msg = f"Translate to {target}:\n\n{text}"
        resp = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.2,
        )
        translated = (resp.choices[0].message.content or "").strip()
        if not translated:
            return {"error": "Пустой ответ от сервиса перевода."}
        return {"translated": translated, "source": "auto", "target": target}
    except Exception as e:
        err = str(e).strip()
        if "401" in err or "Incorrect API key" in err:
            return {"error": "Неверный OPENAI_API_KEY. Проверьте ключ в .env."}
        if "429" in err or "rate limit" in err.lower():
            return {"error": "Превышен лимит запросов OpenAI. Попробуйте позже."}
        if "500" in err or "503" in err:
            return {"error": "Сервис перевода временно недоступен. Попробуйте позже."}
        return {"error": "Сервис перевода временно недоступен. Попробуйте позже."}
