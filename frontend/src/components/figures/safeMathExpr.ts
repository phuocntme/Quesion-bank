type Token =
  | { kind: "number"; value: number }
  | { kind: "ident"; value: string }
  | { kind: "op"; value: "+" | "-" | "*" | "/" | "^" }
  | { kind: "lparen" }
  | { kind: "rparen" };

type ExprNode =
  | { kind: "literal"; value: number }
  | { kind: "var_x" }
  | { kind: "unary"; op: "+" | "-"; arg: ExprNode }
  | { kind: "binary"; op: "+" | "-" | "*" | "/" | "^"; left: ExprNode; right: ExprNode }
  | { kind: "call"; fn: MathFuncName; arg: ExprNode };

type MathFuncName = "sin" | "cos" | "tan" | "cot" | "sqrt" | "abs" | "ln" | "log" | "exp";

const ALLOWED_CONSTANTS = new Map<string, number>([
  ["pi", Math.PI],
  ["e", Math.E],
]);

const ALLOWED_FUNCTIONS = new Set<MathFuncName>([
  "sin",
  "cos",
  "tan",
  "cot",
  "sqrt",
  "abs",
  "ln",
  "log",
  "exp",
]);

function isDigit(ch: string): boolean {
  return ch >= "0" && ch <= "9";
}

function isIdentStart(ch: string): boolean {
  return (ch >= "a" && ch <= "z") || (ch >= "A" && ch <= "Z") || ch === "_";
}

function isIdentPart(ch: string): boolean {
  return isIdentStart(ch) || isDigit(ch);
}

function canEndImplicitFactor(tok: Token): boolean {
  if (tok.kind === "number" || tok.kind === "rparen") return true;
  if (tok.kind === "ident") {
    return tok.value === "x" || ALLOWED_CONSTANTS.has(tok.value);
  }
  return false;
}

function canStartImplicitFactor(tok: Token): boolean {
  return tok.kind === "ident" || tok.kind === "lparen";
}

function tokenize(raw: string): Token[] {
  const input = raw.trim();
  if (!input) {
    throw new Error("Biểu thức toán học không được để trống.");
  }

  const tokens: Token[] = [];
  let i = 0;

  while (i < input.length) {
    const ch = input[i];
    if (ch === " " || ch === "\t" || ch === "\n" || ch === "\r") {
      i += 1;
      continue;
    }

    if (isDigit(ch) || ch === ".") {
      const start = i;
      let dotCount = 0;
      while (i < input.length && (isDigit(input[i]) || input[i] === ".")) {
        if (input[i] === ".") dotCount += 1;
        i += 1;
      }
      const numStr = input.slice(start, i);
      if (dotCount > 1 || numStr === ".") {
        throw new Error(`Số không hợp lệ: "${numStr}".`);
      }
      const val = Number(numStr);
      if (!Number.isFinite(val)) {
        throw new Error(`Số vượt quá giới hạn: "${numStr}".`);
      }
      const tok: Token = { kind: "number", value: val };
      const prev = tokens[tokens.length - 1];
      if (prev && prev.kind === "rparen") {
        tokens.push({ kind: "op", value: "*" });
      }
      tokens.push(tok);
      continue;
    }

    if (isIdentStart(ch)) {
      const start = i;
      while (i < input.length && isIdentPart(input[i])) {
        i += 1;
      }
      const ident = input.slice(start, i);
      if (
        ident !== "x" &&
        !ALLOWED_CONSTANTS.has(ident) &&
        !ALLOWED_FUNCTIONS.has(ident as MathFuncName)
      ) {
        throw new Error(`Tên biến hoặc hàm không được hỗ trợ: "${ident}".`);
      }
      const tok: Token = { kind: "ident", value: ident };
      const prev = tokens[tokens.length - 1];
      if (prev && canEndImplicitFactor(prev) && canStartImplicitFactor(tok)) {
        tokens.push({ kind: "op", value: "*" });
      }
      tokens.push(tok);
      continue;
    }

    if (ch === "(") {
      const tok: Token = { kind: "lparen" };
      const prev = tokens[tokens.length - 1];
      if (prev && canEndImplicitFactor(prev)) {
        tokens.push({ kind: "op", value: "*" });
      }
      tokens.push(tok);
      i += 1;
      continue;
    }

    if (ch === ")") {
      tokens.push({ kind: "rparen" });
      i += 1;
      continue;
    }

    if (ch === "+" || ch === "-" || ch === "*" || ch === "/" || ch === "^") {
      tokens.push({ kind: "op", value: ch });
      i += 1;
      continue;
    }

    throw new Error(`Ký tự không hợp lệ trong biểu thức: "${ch}".`);
  }

  return tokens;
}

class ExprParser {
  private readonly tokens: Token[];
  private pos = 0;

  constructor(tokens: Token[]) {
    this.tokens = tokens;
  }

  private peek(): Token | undefined {
    return this.tokens[this.pos];
  }

  private consume(): Token {
    const tok = this.tokens[this.pos];
    this.pos += 1;
    return tok;
  }

  parse(): ExprNode {
    const node = this.parseExpr();
    if (this.pos < this.tokens.length) {
      throw new Error("Cú pháp biểu thức không hợp lệ hoặc thừa dấu ngoặc đóng.");
    }
    return node;
  }

  private parseExpr(): ExprNode {
    let left = this.parseTerm();
    while (true) {
      const tok = this.peek();
      if (tok?.kind === "op" && (tok.value === "+" || tok.value === "-")) {
        this.consume();
        const right = this.parseTerm();
        left = { kind: "binary", op: tok.value, left, right };
      } else {
        break;
      }
    }
    return left;
  }

  private parseTerm(): ExprNode {
    let left = this.parseUnary();
    while (true) {
      const tok = this.peek();
      if (tok?.kind === "op" && (tok.value === "*" || tok.value === "/")) {
        this.consume();
        const right = this.parseUnary();
        left = { kind: "binary", op: tok.value, left, right };
      } else {
        break;
      }
    }
    return left;
  }

  private parseUnary(): ExprNode {
    const tok = this.peek();
    if (tok?.kind === "op" && (tok.value === "+" || tok.value === "-")) {
      this.consume();
      const arg = this.parseUnary();
      return { kind: "unary", op: tok.value, arg };
    }
    return this.parsePower();
  }

  private parsePower(): ExprNode {
    const base = this.parsePrimary();
    const tok = this.peek();
    if (tok?.kind === "op" && tok.value === "^") {
      this.consume();
      const exponent = this.parseUnary();
      return { kind: "binary", op: "^", left: base, right: exponent };
    }
    return base;
  }

  private parsePrimary(): ExprNode {
    const tok = this.peek();
    if (!tok) {
      throw new Error("Biểu thức kết thúc đột ngột, thiếu toán hạng.");
    }

    if (tok.kind === "number") {
      this.consume();
      return { kind: "literal", value: tok.value };
    }

    if (tok.kind === "lparen") {
      this.consume();
      const inner = this.parseExpr();
      const close = this.peek();
      if (close?.kind !== "rparen") {
        throw new Error('Thiếu dấu ngoặc đóng ")" trong biểu thức.');
      }
      this.consume();
      return inner;
    }

    if (tok.kind === "ident") {
      this.consume();
      if (tok.value === "x") {
        return { kind: "var_x" };
      }
      const constVal = ALLOWED_CONSTANTS.get(tok.value);
      if (constVal !== undefined) {
        return { kind: "literal", value: constVal };
      }
      if (ALLOWED_FUNCTIONS.has(tok.value as MathFuncName)) {
        const open = this.peek();
        if (open?.kind !== "lparen") {
          throw new Error(`Hàm "${tok.value}" phải kèm dấu ngoặc đơn, ví dụ ${tok.value}(x).`);
        }
        this.consume();
        const arg = this.parseExpr();
        const close = this.peek();
        if (close?.kind !== "rparen") {
          throw new Error(`Thiếu dấu ngoặc đóng ")" cho hàm ${tok.value}(...).`);
        }
        this.consume();
        return { kind: "call", fn: tok.value as MathFuncName, arg };
      }
    }

    throw new Error("Cú pháp biểu thức không hợp lệ.");
  }
}

function evalBinary(op: "+" | "-" | "*" | "/" | "^", left: number, right: number): number {
  switch (op) {
    case "+":
      return left + right;
    case "-":
      return left - right;
    case "*":
      return left * right;
    case "/":
      return left / right;
    case "^":
      return Math.pow(left, right);
  }
}

function evalCall(fn: MathFuncName, arg: number): number {
  switch (fn) {
    case "sin":
      return Math.sin(arg);
    case "cos":
      return Math.cos(arg);
    case "tan":
      return Math.tan(arg);
    case "cot":
      return Math.cos(arg) / Math.sin(arg);
    case "sqrt":
      return Math.sqrt(arg);
    case "abs":
      return Math.abs(arg);
    case "ln":
      return Math.log(arg);
    case "log":
      return Math.log10(arg);
    case "exp":
      return Math.exp(arg);
  }
}

function evalAst(node: ExprNode, x: number): number {
  switch (node.kind) {
    case "literal":
      return node.value;
    case "var_x":
      return x;
    case "unary": {
      const val = evalAst(node.arg, x);
      return node.op === "-" ? -val : val;
    }
    case "binary":
      return evalBinary(node.op, evalAst(node.left, x), evalAst(node.right, x));
    case "call":
      return evalCall(node.fn, evalAst(node.arg, x));
  }
}

export function compileMathExpr(expr: string): (x: number) => number {
  const tokens = tokenize(expr);
  const ast = new ExprParser(tokens).parse();
  return (x: number) => evalAst(ast, x);
}

export function validateMathExpr(expr: string): string | null {
  try {
    compileMathExpr(expr);
    return null;
  } catch (err) {
    return err instanceof Error ? err.message : "Biểu thức không hợp lệ.";
  }
}
