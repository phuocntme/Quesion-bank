import { describe, expect, it } from "vitest";
import {
  STARTER_GROUPED_STATS_TEMPLATE,
  STARTER_OXYZ_TEMPLATE,
  STARTER_TEMPLATES,
} from "./starterTemplates";

describe("starterTemplates", () => {
  it("provides two valid Vietnamese starter templates", () => {
    expect(STARTER_TEMPLATES).toHaveLength(2);
    for (const entry of STARTER_TEMPLATES) {
      expect(entry.template.name.length).toBeGreaterThan(5);
      expect(entry.template.params_schema_json.length).toBeGreaterThan(0);
      expect(entry.template.expressions_json.length).toBeGreaterThan(0);
      expect(entry.template.stem_template.length).toBeGreaterThan(0);
      expect(entry.template.validation_profile_code).toBe("cv_7991_thpt");
    }
  });

  it("includes grouped_stats_table block in grouped stats starter", () => {
    const tableBlock = STARTER_GROUPED_STATS_TEMPLATE.stem_template.find(
      (b) => b.type === "grouped_stats_table",
    );
    expect(tableBlock).toBeDefined();
  });

  it("uses vec_dot expression in Oxyz starter", () => {
    const hasDot = STARTER_OXYZ_TEMPLATE.expressions_json.some((e) => e.expr.includes("vec_dot"));
    expect(hasDot).toBe(true);
  });
});
