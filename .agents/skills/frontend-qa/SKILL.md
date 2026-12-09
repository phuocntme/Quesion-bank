---
name: frontend-qa
description: >-
  Run the full verification, unit testing, and 1-way architecture layering check
  for Question Bank Frontend changes. Use after implementing, refactoring, or
  updating React/TypeScript pages or UI components in frontend/.
---

# Frontend QA & Layering Verification

Follow this checklist whenever Frontend code (`frontend/src/`) is modified.

## Steps

1. **Run Typecheck, Lint, Unit Tests, and Production Build**
   - Always run `cd /home/phuoc/Question-bank/frontend` first (never use `pnpm -C` or `pnpm --dir` with `vitest` on `pnpm` 9.x, and never use plain `tsc --noEmit` without `-b`):
   ```bash
   cd /home/phuoc/Question-bank/frontend && pnpm exec tsc -b --noEmit && pnpm lint && pnpm vitest run && pnpm build
   ```

2. **JSDOM Testing Note for Math Editors**
   - When writing Vitest tests for cursor-aware components like `MathRichTextArea` or `LatexComposerPanel`, remember JSDOM initializes `<textarea>.selectionStart` at `0`. Call `textarea.setSelectionRange(pos, pos)` explicitly before clicking toolbar insert buttons.

3. **Verify 0 Layering Violations (`components -> pages` & cross-page imports)**
   ```bash
   python3 - <<'EOF'
   import pathlib, re
   src = pathlib.Path("/home/phuoc/Question-bank/frontend/src")
   import_re = re.compile(r"""from\s+["']([^"']+)["']""")
   violations = []
   for p in src.rglob("*.ts*"):
       text = p.read_text(encoding="utf-8")
       rel = p.relative_to(src)
       parts = rel.parts
       for m in import_re.finditer(text):
           spec = m.group(1)
           if not spec.startswith("."):
               continue
           try:
               t_parts = (p.parent / spec).resolve().relative_to(src.resolve()).parts
           except ValueError:
               continue
           if parts[0] == "components" and t_parts[0] == "pages":
               violations.append(("components->pages", str(rel), spec))
           if parts[0] == "pages" and t_parts[0] == "pages" and len(parts) >= 2 and len(t_parts) >= 2 and parts[1] != t_parts[1]:
               violations.append(("cross-page", str(rel), spec))
   print("Violations:", violations)
   assert not violations
   EOF
   ```

4. **Sync Docs & Restore File Ownership**
   - If routes, pages, or shared UI components were added/removed, update `docs/ARCHITECTURE_MAP.md` and `docs/PROGRESS.md`.
   - **Live Browser QA Note (Vite HMR & Container Restarts):** After changing props between parent/child components (e.g. `UnifiedImportPage` ↔ `OcrSourceColumn`) or restarting `qbank-ocr-service`, hard-refresh (`F5`) the open browser tab before live testing so stale HMR parent modules or cached health queries do not cause false runtime errors.
   - When running in a `root` session on the Ubuntu host, restore ownership before finishing:
   ```bash
   chown -R phuoc:phuoc /home/phuoc/Question-bank/frontend /home/phuoc/Question-bank/docs
   ```
