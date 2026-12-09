---
name: ocr-ingestion-qa
description: >-
  Run end-to-end verification for OCR service, DOCX/TeX/Markdown ingestion parsers,
  and the unified 3-column /import pipeline. Use after modifying ocr-service/,
  backend/app/services/{ingestion,ocr,imports}/, or UnifiedImportPage.
---

# OCR & Ingestion QA Workflow

Follow this checklist whenever changing OCR postprocessing, figure cropping, `.docx`/`.tex`/Markdown segmentation, or `/import`.

## Steps

1. **Rebuild OCR Sidecar When `ocr-service/` Changes**
   - `qbank-ocr-service` bakes `ocr-service/app` into the Docker image (no host bind mount). Rebuild without dropping volumes:
   ```bash
   docker compose -f /home/phuoc/Question-bank/ocr-service/docker-compose.yml up -d --build
   docker exec qbank-ocr-service grep -c "auto_cropped_figures" /app/app/main.py /app/app/schemas.py
   ```
   - Run `ocr-service` unit tests inside the container or service venv:
   ```bash
   docker exec qbank-ocr-service pytest /app/tests -v
   ```

2. **Run Backend Parser, OCR & Unified Import Checks**
   ```bash
   /home/phuoc/Question-bank/backend/.venv/bin/ruff check /home/phuoc/Question-bank/backend/app /home/phuoc/Question-bank/backend/tests
   /home/phuoc/Question-bank/backend/.venv/bin/ruff format --check /home/phuoc/Question-bank/backend/app /home/phuoc/Question-bank/backend/tests
   PYTHONPATH=/home/phuoc/Question-bank/backend /home/phuoc/Question-bank/backend/.venv/bin/pytest \
     /home/phuoc/Question-bank/backend/tests/imports/ \
     /home/phuoc/Question-bank/backend/tests/ingestion/ \
     /home/phuoc/Question-bank/backend/tests/ocr/ -v
   ```

3. **Parser Regression Invariants to Verify**
   - Multi-line `$$ ... $$` blocks never swallow subsequent `PHẦN ...`, `Câu N.`, or `Bài N.` boundaries (including prefix lines ending with `$$` like `Độ dài (m)   $$` followed by `\begin{array}`).
   - Essay sections (`PHẦN II. TỰ LUẬN`, `PHẦN IV. (3,0 điểm) Tự luận.`, `TỰ LUẬN`, `Bài N.`) parse cleanly into `question_type = "essay"`, `part_label = "IV"`, with `sub_questions` and points.
   - Unescaped `%` inside `$...$` / `$$...$$` is escaped to `\%` before KaTeX/LaTeX rendering.

4. **Restore Host Ownership (When Running as `root`)**
   ```bash
   chown -R phuoc:phuoc /home/phuoc/Question-bank/ocr-service /home/phuoc/Question-bank/backend
   ```
