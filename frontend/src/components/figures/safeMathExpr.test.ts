import { describe, expect, it } from "vitest";
import { compileMathExpr, validateMathExpr } from "./safeMathExpr";

describe("safeMathExpr", () => {
  it("evaluates polynomials, implicit multiplication, unary minus, and right-associative power", () => {
    const poly = compileMathExpr("x^3 - 3x + 1");
    expect(poly(0)).toBe(1);
    expect(poly(2)).toBe(3);

    const implicit = compileMathExpr("3(x - 1) + x(x + 1)");
    expect(implicit(2)).toBe(9);

    const negPow = compileMathExpr("-x^2");
    expect(negPow(3)).toBe(-9);

    const rightAssoc = compileMathExpr("2^3^2");
    expect(rightAssoc(0)).toBe(512);
  });

  it("supports constants pi/e and trigonometric/logarithmic functions", () => {
    const trig = compileMathExpr("sin(pi / 2) + cos(0) + cot(pi / 4)");
    expect(trig(0)).toBeCloseTo(3, 10);

    const logs = compileMathExpr("ln(e) + log(100) + sqrt(9) + abs(-4) + exp(0)");
    expect(logs(0)).toBeCloseTo(11, 10);

    const expE = compileMathExpr("2e^x");
    expect(expE(0)).toBeCloseTo(2, 10);
    expect(expE(1)).toBeCloseTo(2 * Math.E, 10);
  });

  it("rejects unsafe identifiers and malformed syntax with clear Vietnamese errors", () => {
    expect(validateMathExpr("")).toMatch(/không được để trống/);
    expect(validateMathExpr("window.alert(1)")).toMatch(/không được hỗ trợ/);
    expect(validateMathExpr("constructor")).toMatch(/không được hỗ trợ/);
    expect(validateMathExpr("__proto__")).toMatch(/không được hỗ trợ/);
    expect(validateMathExpr("x + 1; alert(1)")).toMatch(/không hợp lệ/);
    expect(() => compileMathExpr("sin x")).toThrow(/ngoặc đơn/);
    expect(() => compileMathExpr("(x + 1")).toThrow(/ngoặc đóng/);
  });
});
