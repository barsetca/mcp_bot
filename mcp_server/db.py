"""SQLite database layer for products."""
import sqlite3
import os
import random

DB_PATH = os.path.join(os.path.dirname(__file__), "products.db")

# Тестовые данные для заполнения
CATEGORIES = [
    "Электроника", "Одежда", "Продукты", "Напитки", "Книги",
    "Спорт", "Дом", "Красота", "Игрушки", "Авто"
]
PRODUCT_NAMES = [
    "Телефон", "Ноутбук", "Наушники", "Часы", "Планшет",
    "Футболка", "Джинсы", "Куртка", "Обувь", "Сумка",
    "Хлеб", "Молоко", "Сыр", "Яблоки", "Овощи",
    "Чай", "Кофе", "Сок", "Вода", "Йогурт",
    "Роман", "Учебник", "Детектив", "Фантастика", "Словарь",
    "Мяч", "Велосипед", "Гантели", "Коврик", "Скакалка",
    "Лампа", "Стул", "Стол", "Полка", "Ваза",
    "Крем", "Шампунь", "Мыло", "Зубная паста", "Дезодорант",
    "Кукла", "Машинка", "Конструктор", "Пазл", "Краски",
    "Масло", "Фильтр", "Щетки", "Фонарик", "Компрессор",
]


def get_connection():
    """Return database connection."""
    return sqlite3.connect(DB_PATH)


def init_db():
    """Create products table if not exists."""
    conn = get_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL
            )
        """)
        conn.commit()
    finally:
        conn.close()


def seed_if_empty():
    """Fill table with 100 test products if table is empty."""
    conn = get_connection()
    try:
        cur = conn.execute("SELECT COUNT(*) FROM products")
        if cur.fetchone()[0] > 0:
            return
        for _ in range(100):
            name = random.choice(PRODUCT_NAMES) + " " + str(random.randint(1, 999))
            category = random.choice(CATEGORIES)
            price = round(random.uniform(10, 50000), 2)
            conn.execute(
                "INSERT INTO products (name, category, price) VALUES (?, ?, ?)",
                (name, category, price)
            )
        conn.commit()
    finally:
        conn.close()


def get_all_products():
    """Return list of all products as dicts."""
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            "SELECT id, name, category, price FROM products ORDER BY id"
        )
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def find_by_name(pattern: str):
    """Return products where name contains pattern (case-insensitive, Unicode-aware)."""
    if not pattern.strip():
        return []
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            "SELECT id, name, category, price FROM products ORDER BY id"
        )
        rows = [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()
    pattern_lower = pattern.strip().lower()
    return [p for p in rows if pattern_lower in p["name"].lower()]


def find_by_category(pattern: str):
    """Return products where category contains pattern (case-insensitive, Unicode-aware)."""
    if not pattern.strip():
        return []
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            "SELECT id, name, category, price FROM products ORDER BY id"
        )
        rows = [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()
    pattern_lower = pattern.strip().lower()
    return [p for p in rows if pattern_lower in p["category"].lower()]


def find_by_id(product_id: int):
    """Return single product by id or None."""
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            "SELECT id, name, category, price FROM products WHERE id = ?",
            (product_id,)
        )
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def add_product(name: str, category: str, price: float) -> dict:
    """Insert product and return created row."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO products (name, category, price) VALUES (?, ?, ?)",
            (name, category, float(price))
        )
        conn.commit()
        return find_by_id(cur.lastrowid)
    finally:
        conn.close()
