"""AST-whitelisted SymPy template sandbox executed in an isolated subprocess with timeout."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import textwrap
from typing import Any

from app.core.exceptions import BadRequestError, UnprocessableError

ALLOWED_FUNC_NAMES: frozenset[str] = frozenset(
    {
        "abs",
        "ceil",
        "cos",
        "diff",
        "expand",
        "exp",
        "factor",
        "float",
        "floor",
        "fmt_vn",
        "gcd",
        "grouped_iqr",
        "grouped_mean",
        "grouped_quartile",
        "grouped_std",
        "grouped_variance",
        "int",
        "integrate",
        "lcm",
        "len",
        "limit",
        "ln",
        "log",
        "Matrix",
        "max",
        "min",
        "pi",
        "pow",
        "Rational",
        "round",
        "round_vn",
        "simplify",
        "sin",
        "solve",
        "sqrt",
        "str",
        "sum",
        "Symbol",
        "tan",
        "to_latex",
        "vec_add",
        "vec_cross",
        "vec_dot",
        "vec_norm_sq",
        "vec_sub",
    }
)

_ALLOWED_AST_NODES: tuple[type[ast.AST], ...] = (
    ast.Expression,
    ast.Constant,
    ast.Name,
    ast.Load,
    ast.BinOp,
    ast.UnaryOp,
    ast.BoolOp,
    ast.Compare,
    ast.IfExp,
    ast.List,
    ast.Tuple,
    ast.Dict,
    ast.Subscript,
    ast.Slice,
    ast.Call,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.UAdd,
    ast.USub,
    ast.Not,
    ast.And,
    ast.Or,
    ast.Eq,
    ast.NotEq,
    ast.Lt,
    ast.LtE,
    ast.Gt,
    ast.GtE,
    ast.In,
    ast.NotIn,
    ast.Is,
    ast.IsNot,
)


def validate_safe_expr(expr_str: str) -> None:
    """Validate expression AST strictly against whitelist (no imports, attributes, or dunders)."""
    raw = (expr_str or "").strip()
    if not raw:
        raise BadRequestError("Biểu thức template không được trống.")
    if len(raw) > 500:
        raise BadRequestError("Biểu thức template vượt quá 500 ký tự.")
    try:
        tree = ast.parse(raw, mode="eval")
    except SyntaxError as exc:
        raise BadRequestError(f"Cú pháp biểu thức không hợp lệ '{raw}': {exc.msg}") from exc

    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_AST_NODES):
            raise BadRequestError(
                f"Biểu thức '{raw}' chứa cú pháp bị cấm trong sandbox ({type(node).__name__})."
            )
        if isinstance(node, ast.Name):
            if node.id.startswith("_"):
                raise BadRequestError(f"Tên định danh '{node.id}' bị cấm trong sandbox.")
        elif isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in ALLOWED_FUNC_NAMES:
                fn_name = getattr(node.func, "id", type(node.func).__name__)
                raise BadRequestError(f"Hàm '{fn_name}' không nằm trong whitelist sandbox.")
            if any(kw.arg is None for kw in node.keywords):
                raise BadRequestError("Cấm dùng **kwargs unpacking trong sandbox.")
            if any(isinstance(arg, ast.Starred) for arg in node.args):
                raise BadRequestError("Cấm dùng *args unpacking trong sandbox.")


_SANDBOX_WORKER_CODE = textwrap.dedent(
    """
    import json
    import math
    import random
    import re
    import sys
    import sympy as sp

    def fmt_vn(val, decimals=2):
        if isinstance(val, (sp.Basic,)):
            val = sp.N(val) if not val.is_Integer else int(val)
        if isinstance(val, float):
            if abs(val - round(val)) < 1e-9:
                return str(int(round(val)))
            s = f"{round(val, int(decimals)):.{int(decimals)}f}".rstrip("0").rstrip(".")
            return s.replace(".", ",")
        return str(val).replace(".", ",")

    def round_vn(val, decimals=2):
        f = float(val)
        return fmt_vn(round(f, int(decimals)), decimals=decimals)

    def to_latex(val):
        if isinstance(val, (sp.Basic, sp.MatrixBase)):
            return sp.latex(val)
        return str(val)

    def _grouped_midpoints(bounds):
        return [(float(bounds[i]) + float(bounds[i + 1])) / 2.0 for i in range(len(bounds) - 1)]

    def grouped_mean(bounds, freqs):
        mids = _grouped_midpoints(bounds)
        n = float(sum(freqs))
        return sum(m * float(f) for m, f in zip(mids, freqs)) / n

    def grouped_variance(bounds, freqs):
        mids = _grouped_midpoints(bounds)
        mean = grouped_mean(bounds, freqs)
        n = float(sum(freqs))
        return sum(float(f) * (m - mean) ** 2 for m, f in zip(mids, freqs)) / n

    def grouped_std(bounds, freqs):
        return math.sqrt(grouped_variance(bounds, freqs))

    def grouped_quartile(bounds, freqs, k=1):
        n = float(sum(freqs))
        target = float(k) * n / 4.0
        cum = 0.0
        for i, f in enumerate(freqs):
            f_val = float(f)
            if cum + f_val >= target and f_val > 0:
                a_p = float(bounds[i])
                h = float(bounds[i + 1]) - a_p
                return a_p + ((target - cum) / f_val) * h
            cum += f_val
        return float(bounds[-1])

    def grouped_iqr(bounds, freqs):
        return grouped_quartile(bounds, freqs, 3) - grouped_quartile(bounds, freqs, 1)

    def vec_add(u, v):
        return [u[0] + v[0], u[1] + v[1], u[2] + v[2]]

    def vec_sub(u, v):
        return [u[0] - v[0], u[1] - v[1], u[2] - v[2]]

    def vec_dot(u, v):
        return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]

    def vec_cross(u, v):
        return [
            u[1] * v[2] - u[2] * v[1],
            u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0],
        ]

    def vec_norm_sq(u):
        return u[0] * u[0] + u[1] * u[1] + u[2] * u[2]

    BASE_ENV = {
        "__builtins__": {},
        "abs": abs,
        "ceil": math.ceil,
        "cos": sp.cos,
        "diff": sp.diff,
        "expand": sp.expand,
        "exp": sp.exp,
        "factor": sp.factor,
        "float": float,
        "floor": math.floor,
        "fmt_vn": fmt_vn,
        "gcd": math.gcd,
        "grouped_iqr": grouped_iqr,
        "grouped_mean": grouped_mean,
        "grouped_quartile": grouped_quartile,
        "grouped_std": grouped_std,
        "grouped_variance": grouped_variance,
        "int": int,
        "integrate": sp.integrate,
        "lcm": math.lcm,
        "len": len,
        "limit": sp.limit,
        "ln": sp.ln,
        "log": sp.log,
        "Matrix": sp.Matrix,
        "max": max,
        "min": min,
        "pi": sp.pi,
        "pow": pow,
        "Rational": sp.Rational,
        "round": round,
        "round_vn": round_vn,
        "simplify": sp.simplify,
        "sin": sp.sin,
        "solve": sp.solve,
        "sqrt": sp.sqrt,
        "str": str,
        "sum": sum,
        "Symbol": sp.Symbol,
        "tan": sp.tan,
        "to_latex": to_latex,
        "vec_add": vec_add,
        "vec_cross": vec_cross,
        "vec_dot": vec_dot,
        "vec_norm_sq": vec_norm_sq,
        "vec_sub": vec_sub,
    }

    PLACEHOLDER_RE = re.compile(r"\\{\\{\\s*([a-zA-Z][a-zA-Z0-9_]*)\\s*\\}\\}")

    def serialize_val(v):
        if isinstance(v, (bool, int, str, float)):
            return v
        if isinstance(v, (sp.Basic, sp.MatrixBase)):
            if getattr(v, "is_Integer", False):
                return int(v)
            if getattr(v, "is_Float", False):
                return float(v)
            return sp.latex(v)
        if isinstance(v, list):
            return [serialize_val(x) for x in v]
        if isinstance(v, dict):
            return {str(k): serialize_val(val) for k, val in v.items()}
        return str(v)

    def interpolate(node, env):
        if isinstance(node, str):
            exact = PLACEHOLDER_RE.fullmatch(node.strip())
            if exact and exact.group(1) in env:
                raw_v = env[exact.group(1)]
                if isinstance(raw_v, (list, dict, bool)):
                    return serialize_val(raw_v)
            def _sub(m):
                key = m.group(1)
                val = env.get(key, m.group(0))
                if isinstance(val, (sp.Basic, sp.MatrixBase)):
                    return sp.latex(val) if not getattr(val, "is_Integer", False) else str(int(val))
                return str(val)
            return PLACEHOLDER_RE.sub(_sub, node)
        if isinstance(node, list):
            return [interpolate(x, env) for x in node]
        if isinstance(node, dict):
            return {k: interpolate(v, env) for k, v in node.items()}
        return node

    def sample_param(spec, rng):
        kind = spec.get("kind", "randint")
        low = spec.get("low", 1)
        high = spec.get("high", 10)
        step = int(spec.get("step", 1) or 1)
        if kind == "randint":
            return rng.randrange(int(low), int(high) + 1, step)
        if kind == "nonzero_int":
            choices = [x for x in range(int(low), int(high) + 1, step) if x != 0]
            if not choices:
                raise ValueError(f"Empty nonzero_int range for {spec.get('name')}")
            return rng.choice(choices)
        if kind == "choice":
            pool = list(spec.get("choices") or [])
            if not pool:
                raise ValueError(f"Empty choices for {spec.get('name')}")
            return rng.choice(pool)
        if kind == "rational":
            p = rng.randrange(int(low), int(high) + 1, step)
            q_pool = [q for q in range(1, max(2, int(high)) + 1) if q != 0]
            return sp.Rational(p, rng.choice(q_pool))
        if kind == "grouped_freq_list":
            length = int(spec.get("length", 5) or 5)
            hi = max(2, int(high)) + 1
            return [rng.randrange(max(1, int(low)), hi, step) for _ in range(length)]
        if kind == "uniform_round":
            dec = int(spec.get("decimals", 1) or 1)
            return round(rng.uniform(float(low), float(high)), dec)
        raise ValueError(f"Unknown param kind: {kind}")

    def main():
        req = json.loads(sys.stdin.read())
        rng = random.Random(int(req["seed"]))
        target_count = int(req["count"])
        max_attempts = max(target_count * 200, 200)
        params_schema = req["params_schema_json"]
        expressions = req["expressions_json"]
        constraints = req["constraints_json"]

        samples = []
        seen_signatures = set()
        attempts = 0
        last_err = None

        while len(samples) < target_count and attempts < max_attempts:
            attempts += 1
            local_env = {}
            try:
                for ps in params_schema:
                    local_env[ps["name"]] = sample_param(ps, rng)
                for ex in expressions:
                    local_env[ex["name"]] = eval(ex["expr"], BASE_ENV, local_env)
                ok = True
                for c_expr in constraints:
                    if not bool(eval(c_expr, BASE_ENV, local_env)):
                        ok = False
                        break
                if not ok:
                    continue
                stem = interpolate(req["stem_template"], local_env)
                payload = interpolate(req["payload_template"], local_env)
                sol = interpolate(req["solution_template"], local_env)
                sig_obj = {"stem": stem, "payload": payload}
                sig = json.dumps(sig_obj, ensure_ascii=False, sort_keys=True)
                if sig in seen_signatures:
                    continue
                seen_signatures.add(sig)
                samples.append({
                    "sample_index": len(samples) + 1,
                    "variables": {k: serialize_val(v) for k, v in local_env.items()},
                    "stem_blocks": stem,
                    "payload_json": payload,
                    "solution_blocks": sol,
                })
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                continue

        if len(samples) < target_count:
            err_msg = (
                f"Chỉ sinh được {len(samples)}/{target_count} biến thể hợp lệ "
                f"sau {attempts} lần thử"
            )
            if last_err:
                err_msg += f" ({last_err})"
            sys.stderr.write(err_msg)
            sys.exit(2)

        out_obj = {"samples": samples, "attempts_used": attempts}
        sys.stdout.write(json.dumps(out_obj, ensure_ascii=False))

    main()
    """
).strip()


def run_template_sandbox(
    template_spec: dict[str, Any],
    *,
    count: int = 5,
    seed: int = 42,
    timeout_sec: int = 3,
) -> tuple[list[dict[str, Any]], int]:
    """Validate template AST and execute isolated SymPy sandbox subprocess with hard timeout."""
    for expr_obj in template_spec.get("expressions_json") or []:
        validate_safe_expr(str(expr_obj.get("expr") or ""))
    for c_expr in template_spec.get("constraints_json") or []:
        validate_safe_expr(str(c_expr))

    payload = {
        "seed": seed,
        "count": count,
        "params_schema_json": list(template_spec.get("params_schema_json") or []),
        "expressions_json": list(template_spec.get("expressions_json") or []),
        "constraints_json": list(template_spec.get("constraints_json") or []),
        "stem_template": list(template_spec.get("stem_template") or []),
        "payload_template": dict(template_spec.get("payload_template") or {}),
        "solution_template": list(template_spec.get("solution_template") or []),
    }

    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", _SANDBOX_WORKER_CODE],
            input=json.dumps(payload, ensure_ascii=False),
            capture_output=True,
            text=True,
            timeout=max(1, int(timeout_sec)),
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise UnprocessableError(
            f"Sandbox SymPy vượt quá thời gian giới hạn {timeout_sec}s."
        ) from exc

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "Lỗi thực thi sandbox SymPy.").strip()
        raise UnprocessableError(err[:500])

    data = json.loads(proc.stdout)
    return list(data.get("samples") or []), int(data.get("attempts_used", 0))
