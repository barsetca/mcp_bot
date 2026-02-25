"""Telegram bot: connects to MCP server and uses OpenAI for tool selection."""
import json
import re
import logging
from pathlib import Path

from openai import OpenAI
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

from .config import TELEGRAM_API_TOKEN, OPENAI_API_KEY, OPENAI_MODEL, validate
from . import mcp_client

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Лимит длины сообщения в Telegram
TELEGRAM_MAX_MESSAGE_LENGTH = 4096

# Системный промпт — рядом с модулем бота
PROMPT_PATH = Path(__file__).resolve().parent / "bot_prompt.txt"

# Контекст диалога: user_id -> список последних сообщений [{"role": "user"|"assistant", "content": "..."}]
# Храним до 10 пар (10 запросов + 10 ответов) = 20 сообщений. При перезапуске бота сбрасывается.
CONTEXT_MAX_MESSAGES = 20
_user_context: dict[int, list[dict]] = {}


def load_system_prompt() -> str:
    with open(PROMPT_PATH, "r", encoding="utf-8") as f:
        return f.read().strip()


def get_context(user_id: int) -> list[dict]:
    """Последние сообщения диалога (до CONTEXT_MAX_MESSAGES)."""
    return _user_context.get(user_id, [])


def append_to_context(user_id: int, role: str, content: str) -> None:
    """Добавить сообщение в контекст и обрезать до лимита."""
    if user_id not in _user_context:
        _user_context[user_id] = []
    _user_context[user_id].append({"role": role, "content": content})
    _user_context[user_id] = _user_context[user_id][-CONTEXT_MAX_MESSAGES:]


def parse_llm_response(text: str) -> tuple[str | None, dict | None]:
    """
    Parse LLM response: return (plain_text, None) or (None, {"tool": ..., "arguments": ...}).
    Handles JSON in code blocks or raw JSON.
    """
    text = text.strip()
    # Try to extract JSON from markdown code block
    code_match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
    if code_match:
        raw = code_match.group(1).strip()
    else:
        raw = text
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and "tool" in data:
            tool = data.get("tool", "").strip()
            if tool:
                args = data.get("arguments")
                if not isinstance(args, dict):
                    args = {}
                return None, {"tool": tool, "arguments": args}
    except json.JSONDecodeError:
        pass
    return text, None


def format_products(products: list) -> str:
    """Format product list for Telegram message."""
    if not products:
        return "Товары не найдены."
    lines = []
    for p in products:
        pid = p.get("id", "")
        name = p.get("name", "")
        cat = p.get("category", "")
        price = p.get("price", 0)
        if isinstance(price, float):
            price = f"{price:.2f}"
        lines.append(f"• id={pid} | {name} | {cat} | {price} ₽")
    return "\n".join(lines)


def format_tool_result(tool_name: str, result: any) -> str:
    """Format MCP tool result for user."""
    if result is None:
        return "Нет данных."
    if tool_name == "list_products":
        return format_products(result if isinstance(result, list) else [result])
    if tool_name == "find_product" or tool_name == "find_category":
        return format_products(result if isinstance(result, list) else [result])
    if tool_name == "find_by_id":
        if isinstance(result, dict):
            return format_products([result])
        return str(result)
    if tool_name == "add_product":
        if isinstance(result, dict):
            return f"✅ Товар добавлен:\n{format_products([result])}"
        return str(result)
    if tool_name == "calculate":
        return f"Результат: {result}"
    if tool_name == "get_crypto_price":
        if isinstance(result, dict) and result.get("error"):
            return f"❌ {result['error']}"
        if isinstance(result, dict):
            parts = [f"💰 {result.get('coin', '?')}: ${result.get('price_usd', 0):,.2f}"]
            if "change_24h_percent" in result:
                parts.append(f" (24ч: {result['change_24h_percent']:+.2f}%)")
            return "".join(parts)
        return str(result)
    if tool_name == "get_weather":
        if isinstance(result, dict) and result.get("error"):
            return f"❌ {result['error']}"
        if isinstance(result, dict) and "temperature" in result:
            city = result.get("city_display") or result.get("city", "?")
            temp = result.get("temperature")
            cond = result.get("conditions", "—")
            wind = result.get("wind_speed_kmh")
            wdir = result.get("wind_direction")
            line = f"🌤 Погода в {city}: {temp}°C, {cond}"
            if wind is not None:
                line += f", ветер {wind} км/ч"
            if wdir is not None:
                line += f" (направление {wdir}°)"
            return line + "."
        return str(result)
    if tool_name == "translate_text":
        if isinstance(result, dict) and result.get("error"):
            return f"❌ {result['error']}"
        if isinstance(result, dict) and "translated" in result:
            return f"🌐 Перевод ({result.get('source', '?')} → {result.get('target', '?')}):\n{result['translated']}"
        return str(result)
    if isinstance(result, list):
        return format_products(result)
    return str(result)


async def reply_text_safe(update: Update, text: str) -> None:
    """Отправить ответ, разбивая на части при превышении лимита Telegram."""
    if not update.message or not text:
        return
    while text:
        if len(text) <= TELEGRAM_MAX_MESSAGE_LENGTH:
            await update.message.reply_text(text)
            break
        chunk = text[:TELEGRAM_MAX_MESSAGE_LENGTH]
        last_newline = chunk.rfind("\n")
        if last_newline > TELEGRAM_MAX_MESSAGE_LENGTH // 2:
            chunk = chunk[: last_newline + 1]
            text = text[last_newline + 1 :]
        else:
            text = text[TELEGRAM_MAX_MESSAGE_LENGTH:]
        await update.message.reply_text(chunk)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return
    user_text = update.message.text.strip()
    if not user_text:
        return

    user_id = update.effective_user.id if update.effective_user else 0

    try:
        client = OpenAI(api_key=OPENAI_API_KEY)
        system_prompt = load_system_prompt()
        history = get_context(user_id)
        messages = [
            {"role": "system", "content": system_prompt},
            *[{"role": m["role"], "content": m["content"]} for m in history],
            {"role": "user", "content": user_text},
        ]
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            temperature=0.3,
        )
        content = (response.choices[0].message.content or "").strip()
        plain_text, tool_call = parse_llm_response(content)

        reply_to_user: str
        if tool_call:
            tool_name = tool_call["tool"]
            args = tool_call["arguments"]
            out = mcp_client.call_tool(tool_name, args)
            if "error" in out and out["error"]:
                reply_to_user = f"❌ Ошибка: {out['error']}"
                await update.message.reply_text(reply_to_user)
            else:
                reply_to_user = format_tool_result(tool_name, out.get("result"))
                await reply_text_safe(update, reply_to_user)
        else:
            if plain_text:
                reply_to_user = plain_text
                await reply_text_safe(update, plain_text)
            else:
                reply_to_user = (
                    "Не удалось понять запрос. Напишите, например: «покажи все товары», «найди чай» или «добавь товар яблоки 120 фрукты»."
                )
                await update.message.reply_text(reply_to_user)

        append_to_context(user_id, "user", user_text)
        append_to_context(user_id, "assistant", reply_to_user)
    except FileNotFoundError:
        await update.message.reply_text("Ошибка конфигурации: не найден файл промпта.")
    except Exception as e:
        logger.exception("handle_message")
        await update.message.reply_text(f"Произошла ошибка: {e}")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(
            "Привет! Я помощник по базе товаров. Можете написать:\n"
            "• «покажи все товары»\n"
            "• «найди чай» / «найди товары в категории электроника»\n"
            "• «найди товар 5»\n"
            "• «добавь товар яблоки 120 фрукты»\n"
            "• «сколько будет 2+2»\n"
            "• «какая погода в Москве»\n"
            "• «курс биткоина» / «переведи на английский привет»"
        )


def main() -> None:
    validate()
    app = Application.builder().token(TELEGRAM_API_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("Bot starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
