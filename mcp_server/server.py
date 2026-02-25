"""MCP-compatible HTTP server for product tools."""
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Any, Optional

import db
import tools
import open_apis

# MCP JSON Schema for tools (MCP-compatible tool definitions)
MCP_TOOLS = [
    {
        "name": "list_products",
        "description": "Возвращает список всех товаров",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "find_product",
        "description": "Поиск товаров по частичному или полному совпадению имени",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Имя или часть имени товара"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "find_category",
        "description": "Поиск товаров по частичному или полному совпадению категории",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "description": "Название категории"},
            },
            "required": ["category"],
        },
    },
    {
        "name": "find_by_id",
        "description": "Возвращает товар по указанному id",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "integer", "description": "Идентификатор товара"},
            },
            "required": ["id"],
        },
    },
    {
        "name": "add_product",
        "description": "Добавляет новый товар",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "category": {"type": "string"},
                "price": {"type": "number"},
            },
            "required": ["name", "category", "price"],
        },
    },
    {
        "name": "calculate",
        "description": "Безопасный калькулятор: вычисляет математическое выражение (+, -, *, /, //, %, **)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Математическое выражение"},
            },
            "required": ["expression"],
        },
    },
    {
        "name": "get_crypto_price",
        "description": "Текущая цена криптовалюты в USD (CoinGecko, без ключа). Примеры: bitcoin, btc, ethereum, eth, solana.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "coin": {"type": "string", "description": "Символ или id монеты: bitcoin, btc, ethereum, eth, solana и т.д."},
            },
            "required": ["coin"],
        },
    },
    {
        "name": "get_weather",
        "description": "Текущая погода в городе (Open-Meteo, без ключа). Параметр city — название города.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "Название города (например: Москва, Berlin, London)"},
            },
            "required": ["city"],
        },
    },
    {
        "name": "translate_text",
        "description": "Перевод текста через OpenAI. Параметры: text, target_lang (ru, en, английский и т.д.), source_lang (или auto). Использует OPENAI_API_KEY из .env.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Текст для перевода"},
                "source_lang": {"type": "string", "description": "Код языка исходного текста или auto", "default": "auto"},
                "target_lang": {"type": "string", "description": "Код языка перевода (ru, en и т.д.)", "default": "ru"},
            },
            "required": ["text"],
        },
    },
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    db.seed_if_empty()
    yield


app = FastAPI(title="product-mcp", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class ToolCallRequest(BaseModel):
    tool: str
    arguments: dict[str, Any] = {}


@app.get("/mcp/tools")
def list_tools():
    """Return MCP tool definitions (JSON schema)."""
    return {"tools": MCP_TOOLS}


@app.post("/mcp/call")
def call_tool(req: ToolCallRequest):
    """Execute MCP tool by name with given arguments."""
    name = req.tool
    args = req.arguments or {}

    try:
        if name == "list_products":
            result = tools.list_products()
        elif name == "find_product":
            result = tools.find_product(args.get("name", ""))
        elif name == "find_category":
            result = tools.find_category(args.get("category", ""))
        elif name == "find_by_id":
            id_val = args.get("id")
            if id_val is None:
                raise ValueError("Требуется параметр id")
            result = tools.find_by_id(int(id_val))
        elif name == "add_product":
            result = tools.add_product(
                args.get("name", ""),
                args.get("category", ""),
                float(args.get("price", 0)),
            )
        elif name == "calculate":
            result = tools.calculate(args.get("expression", ""))
        elif name == "get_crypto_price":
            result = open_apis.get_crypto_price(args.get("coin", ""))
        elif name == "get_weather":
            result = open_apis.get_weather(args.get("city", ""))
        elif name == "translate_text":
            result = open_apis.translate_text(
                args.get("text", ""),
                args.get("source_lang", "auto"),
                args.get("target_lang", "ru"),
            )
        else:
            raise HTTPException(status_code=400, detail=f"Неизвестный инструмент: {name}")

        return {"result": result, "error": None}
    except ValueError as e:
        return {"result": None, "error": str(e)}
    except Exception as e:
        return {"result": None, "error": str(e)}


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import asyncio
    import signal
    import sys
    import uvicorn

    host = "0.0.0.0"
    port = 8001

    config = uvicorn.Config(app, host=host, port=port, timeout_keep_alive=5)
    server = uvicorn.Server(config)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    def set_should_exit():
        server.should_exit = True

    # Обработка сигналов через event loop — тогда serve() гарантированно увидит should_exit
    try:
        loop.add_signal_handler(signal.SIGTERM, set_should_exit)
        loop.add_signal_handler(signal.SIGINT, set_should_exit)
    except NotImplementedError:
        # add_signal_handler не поддерживается (например Windows) — fallback на signal.signal
        signal.signal(signal.SIGTERM, lambda s, f: loop.call_soon_threadsafe(set_should_exit))
        signal.signal(signal.SIGINT, lambda s, f: loop.call_soon_threadsafe(set_should_exit))

    # Патч create_server: reuse_address=True — порт освобождается и доступен при перезапуске
    _orig_create_server = loop.create_server
    def _create_server_with_reuse(*args, **kwargs):
        kwargs.setdefault("reuse_address", True)
        return _orig_create_server(*args, **kwargs)
    loop.create_server = _create_server_with_reuse

    try:
        loop.run_until_complete(server.serve())
    except KeyboardInterrupt:
        pass
    finally:
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.close()
