"""MCP tool implementations."""
import ast
import operator
import db

BINOP_MAP = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}


def _safe_eval_node(node):
    """Safely evaluate AST node (numbers and binary ops only)."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Num):  # Python 3.7 and earlier
        return node.n
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_safe_eval_node(node.operand)
    if isinstance(node, ast.BinOp):
        left = _safe_eval_node(node.left)
        right = _safe_eval_node(node.right)
        op = BINOP_MAP.get(type(node.op))
        if op is None:
            raise ValueError("Недопустимая операция")
        return op(left, right)
    raise ValueError("Разрешены только числа и арифметические операции (+, -, *, /, //, %, **)")


def safe_calculate(expression: str):
    """Evaluate arithmetic expression without eval. Only numbers and + - * / // % **."""
    expr = expression.strip()
    if not expr:
        raise ValueError("Пустое выражение")
    tree = ast.parse(expr, mode="eval")
    if not isinstance(tree.body, (ast.BinOp, ast.UnaryOp, ast.Constant, ast.Num)):
        raise ValueError("Разрешены только арифметические выражения")
    result = _safe_eval_node(tree.body)
    if isinstance(result, (int, float)):
        return result
    raise ValueError("Результат должен быть числом")


def list_products():
    """Return list of all products."""
    return db.get_all_products()


def find_product(name: str):
    """Return products matching name (partial or full)."""
    return db.find_by_name(name)


def find_category(category: str):
    """Return products matching category (partial or full)."""
    return db.find_by_category(category)


def find_by_id(id: int):
    """Return product by id."""
    return db.find_by_id(id)


def add_product(name: str, category: str, price: float):
    """Add product and return created product."""
    return db.add_product(name, category, price)


def calculate(expression: str):
    """Safe calculator. Returns result of arithmetic expression."""
    return safe_calculate(expression)
