import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { clampNormalized, computeNormalizedBox, RegionCropCanvas } from "./RegionCropCanvas";

describe("RegionCropCanvas helpers and rendering", () => {
  it("clamps normalized coordinates safely within [0, 1]", () => {
    expect(clampNormalized(-0.25)).toBe(0);
    expect(clampNormalized(1.5)).toBe(1);
    expect(clampNormalized(0.34567)).toBe(0.3457);
  });

  it("computes normalized drag bounding boxes and rejects tiny accidental clicks", () => {
    expect(computeNormalizedBox(100, 200, 400, 500, 1000, 1000)).toEqual({
      x1: 0.1,
      y1: 0.2,
      x2: 0.4,
      y2: 0.5,
    });
    // Reverse drag direction still yields ordered x1 < x2, y1 < y2
    expect(computeNormalizedBox(400, 500, 100, 200, 1000, 1000)).toEqual({
      x1: 0.1,
      y1: 0.2,
      x2: 0.4,
      y2: 0.5,
    });
    // Sub-1% micro click returns null
    expect(computeNormalizedBox(100, 100, 102, 102, 1000, 1000)).toBeNull();
  });

  it("renders page image with Vietnamese crop instructions", () => {
    render(
      <RegionCropCanvas
        imageUrl="/api/ocr/sessions/s1/files/page_001.png"
        pageNumber={2}
        onAction={vi.fn()}
      />,
    );
    expect(screen.getByText(/Trang 2/)).toBeInTheDocument();
    expect(screen.getByAltText("Trang 2")).toHaveAttribute(
      "src",
      "/api/ocr/sessions/s1/files/page_001.png",
    );
  });
});
