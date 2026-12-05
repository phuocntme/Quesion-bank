"""Safe recursive-descent math expression parser (no eval/exec) for 2D plots."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

_CONSTANTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
}

_FUNCTIONS: dict[str, Callable[[float], float]] = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "cot": lambda v: 1.0 / math.tan(v),
    "sqrt": math.sqrt,
    "abs": abs,
    "ln": math.log,
    "log": math.log10,
    "exp": math.exp,
}


@dataclass(slots=True, frozen=True)
class _Token:
    kind: str  # NUMBER | IDENT | OP | LPAREN | RPAREN | EOF
    value: str


def _tokenize(expr: str) -> list[_Token]:
    tokens: list[_Token] = []
    i = 0
    n = len(expr)
    while i < n:
        ch = expr[i]
        if ch.isspace():
            i += 1
            continue
        if ch.isdigit() or ch == ".":
            start = i
            dot_count = 0
            while i < n and (expr[i].isdigit() or expr[i] == "."):
                if expr[i] == ".":
                    dot_count += 1
                    if dot_count > 1:
                        raise ValueError("Số thực không hợp lệ (dư dấu chấm).")
                i += 1
            num_str = expr[start:i]
            if num_str == ".":
                raise ValueError("Dấu chấm thập phân không hợp lệ.")
            tokens.append(_Token("NUMBER", num_str))
            continue
        if ch.isalpha() or ch == "_":
            start = i
            while i < n and (expr[i].isalnum() or expr[i] == "_"):
                i += 1
            tokens.append(_Token("IDENT", expr[start:i]))
            continue
        if ch in "+-*/^":
            tokens.append(_Token("OP", ch))
            i += 1
            continue
        if ch == "(":
            tokens.append(_Token("LPAREN", ch))
            i += 1
            continue
        if ch == ")":
            tokens.append(_Token("RPAREN", ch))
            i += 1
            continue
        raise ValueError(f"Ký tự không được phép trong biểu thức: '{ch}'.")
    tokens.append(_Token("EOF", ""))
    return tokens


@dataclass(slots=True, frozen=True)
class _NumberNode:
    value: float
    raw: str


@dataclass(slots=True, frozen=True)
class _VarNode:
    name: str


@dataclass(slots=True, frozen=True)
class _ConstNode:
    name: str
    value: float


@dataclass(slots=True, frozen=True)
class _UnaryNode:
    op: str
    operand: _Node


@dataclass(slots=True, frozen=True)
class _BinaryNode:
    op: str
    left: _Node
    right: _Node


@dataclass(slots=True, frozen=True)
class _CallNode:
    func: str
    arg: _Node


_Node = _NumberNode | _VarNode | _ConstNode | _UnaryNode | _BinaryNode | _CallNode


class _Parser:
    def __init__(self, tokens: list[_Token]) -> None:
        self.tokens = tokens
        self.pos = 0

    @property
    def cur(self) -> _Token:
        return self.tokens[self.pos]

    def consume(self) -> _Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse(self) -> _Node:
        if self.cur.kind == "EOF":
            raise ValueError("Biểu thức toán học không được rỗng.")
        node = self._parse_expr()
        if self.cur.kind != "EOF":
            raise ValueError(f"Cú pháp dư hoặc không hợp lệ tại '{self.cur.value}'.")
        return node

    def _parse_expr(self) -> _Node:
        left = self._parse_term()
        while self.cur.kind == "OP" and self.cur.value in ("+", "-"):
            op = self.consume().value
            right = self._parse_term()
            left = _BinaryNode(op, left, right)
        return left

    def _can_start_implicit_mul(self) -> bool:
        return self.cur.kind in ("NUMBER", "IDENT", "LPAREN")

    def _parse_term(self) -> _Node:
        left = self._parse_unary()
        while True:
            if self.cur.kind == "OP" and self.cur.value in ("*", "/"):
                op = self.consume().value
                right = self._parse_unary()
                left = _BinaryNode(op, left, right)
            elif self._can_start_implicit_mul():
                right = self._parse_unary()
                left = _BinaryNode("*", left, right)
            else:
                break
        return left

    def _parse_unary(self) -> _Node:
        if self.cur.kind == "OP" and self.cur.value in ("+", "-"):
            op = self.consume().value
            return _UnaryNode(op, self._parse_unary())
        return self._parse_power()

    def _parse_power(self) -> _Node:
        base = self._parse_primary()
        if self.cur.kind == "OP" and self.cur.value == "^":
            self.consume()
            exp = self._parse_unary()
            return _BinaryNode("^", base, exp)
        return base

    def _parse_primary(self) -> _Node:
        tok = self.cur
        if tok.kind == "NUMBER":
            self.consume()
            return _NumberNode(float(tok.value), tok.value)
        if tok.kind == "LPAREN":
            self.consume()
            inner = self._parse_expr()
            if self.cur.kind != "RPAREN":
                raise ValueError("Thiếu dấu ngoặc đóng ')'.")
            self.consume()
            return inner
        if tok.kind == "IDENT":
            ident = self.consume().value
            if ident == "x":
                return _VarNode("x")
            if ident in _CONSTANTS:
                return _ConstNode(ident, _CONSTANTS[ident])
            if ident in _FUNCTIONS:
                if self.cur.kind != "LPAREN":
                    raise ValueError(f"Hàm '{ident}' phải đi kèm dấu ngoặc tròn '()'.")
                self.consume()
                arg = self._parse_expr()
                if self.cur.kind != "RPAREN":
                    raise ValueError(f"Thiếu dấu ngoặc đóng ')' cho hàm '{ident}'.")
                self.consume()
                return _CallNode(ident, arg)
            raise ValueError(f"Định danh không được phép: '{ident}'.")
        raise ValueError(f"Token không mong đợi trong biểu thức: '{tok.value or tok.kind}'.")


def _eval_node(node: _Node, x_val: float) -> float:
    if isinstance(node, _NumberNode):
        return node.value
    if isinstance(node, _VarNode):
        return x_val
    if isinstance(node, _ConstNode):
        return node.value
    if isinstance(node, _UnaryNode):
        val = _eval_node(node.operand, x_val)
        return -val if node.op == "-" else val
    if isinstance(node, _CallNode):
        arg_val = _eval_node(node.arg, x_val)
        return _FUNCTIONS[node.func](arg_val)

    left = _eval_node(node.left, x_val)
    right = _eval_node(node.right, x_val)
    if node.op == "+":
        return left + right
    if node.op == "-":
        return left - right
    if node.op == "*":
        return left * right
    if node.op == "/":
        return left / right
    if node.op == "^":
        if left < 0 and not right.is_integer():
            return math.nan
        return left**right
    raise ValueError(f"Toán tử không hỗ trợ: {node.op}")


def _node_to_pgfplots(node: _Node) -> str:
    if isinstance(node, _NumberNode):
        return node.raw
    if isinstance(node, _VarNode):
        return "x"
    if isinstance(node, _ConstNode):
        return "pi" if node.name == "pi" else "exp(1)"
    if isinstance(node, _UnaryNode):
        inner = _node_to_pgfplots(node.operand)
        return f"({node.op}{inner})"
    if isinstance(node, _CallNode):
        arg = _node_to_pgfplots(node.arg)
        if node.func == "cot":
            return f"(1/tan({arg}))"
        if node.func == "log":
            return f"log10({arg})"
        return f"{node.func}({arg})"

    left = _node_to_pgfplots(node.left)
    right = _node_to_pgfplots(node.right)
    return f"({left}{node.op}{right})"


def validate_math_expr(expr: str) -> None:
    """Validate expression against safe math whitelist, raising ValueError on error."""
    tokens = _tokenize(expr)
    _Parser(tokens).parse()


def compile_math_expr(expr: str) -> Callable[[float], float]:
    """Compile expression into a safe numeric evaluator returning NaN on math domain errors."""
    ast = _Parser(_tokenize(expr)).parse()

    def _fn(x: float) -> float:
        try:
            val = float(_eval_node(ast, x))
        except (ZeroDivisionError, ValueError, OverflowError, ArithmeticError):
            return math.nan
        return val if math.isfinite(val) else math.nan

    return _fn


def to_pgfplots_expr(expr: str) -> str:
    """Convert validated math expression to explicit pgfplots expression syntax."""
    ast = _Parser(_tokenize(expr)).parse()
    return _node_to_pgfplots(ast)
