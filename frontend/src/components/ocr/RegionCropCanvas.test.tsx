import { fireEvent, render, screen } from "@testing-library/react";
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
    expect(computeNormalizedBox(400, 500, 100, 200, 1000, 1000)).toEqual({
      x1: 0.1,
      y1: 0.2,
      x2: 0.4,
      y2: 0.5,
    });
    expect(computeNormalizedBox(100, 100, 102, 102, 1000, 1000)).toBeNull();
  });

  it("renders floating quickTargetLabel crop button right next to drawn region", () => {
    const onCropFigure = vi.fn();
    render(
      <RegionCropCanvas
        imageUrl="/api/ocr/sessions/s1/files/page_001.png"
        pageNumber={2}
        quickTargetLabel="Câu 3"
        onAction={vi.fn()}
        onCropFigure={onCropFigure}
      />,
    );

    const img = screen.getByAltText("Trang 2");
    expect(img).toHaveAttribute("src", "/api/ocr/sessions/s1/files/page_001.png");
    const boxSurface = img.parentElement!;
    vi.spyOn(boxSurface, "getBoundingClientRect").mockReturnValue({
      left: 0,
      top: 0,
      width: 1000,
      height: 1000,
      right: 1000,
      bottom: 1000,
      x: 0,
      y: 0,
      toJSON: () => ({}),
    });

    const dispatchPointer = (type: string, clientX: number, clientY: number) => {
      const evt = new MouseEvent(type, { bubbles: true, clientX, clientY, button: 0 });
      Object.defineProperty(evt, "pointerId", { value: 1 });
      fireEvent(boxSurface, evt);
    };

    dispatchPointer("pointerdown", 100, 100);
    dispatchPointer("pointermove", 400, 300);
    dispatchPointer("pointerup", 400, 300);

    const placeDirectBtn = screen.getByRole("button", { name: /Cắt hình → Câu 3/ });
    fireEvent.click(placeDirectBtn);
    expect(onCropFigure).toHaveBeenCalledWith(
      { x1: 0.1, y1: 0.1, x2: 0.4, y2: 0.3 },
      null,
    );
  });
});
