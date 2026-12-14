# DataFlow v1.0.0 — Validation checklist

Record the operating system, Python and package versions, date and outcomes for each independent run. PROJECT_STATUS.md distinguishes v1.0.0 source validation from the historical RC4 executable checks.

## Automated checks

Install `requirements-dev.txt` and run `python -m pytest -q` in the project environment. The PowerShell build runs the same suite before packaging.

- `tests/test_core.py` covers backend operations, history, file protection and the orders pipeline. Expected metrics progress from 46 × 6 with seven missing cells and one duplicate to 44 × 6 with neither. Verify totals 170 and 8,550, text IDs, XLSX cell types, styling controls, CSV text and unchanged source bytes.
- `tests/test_integrity.py` covers cell limits and literals, actual error cells, mixed types, blank records, multiple worksheets, encodings, ragged and ambiguous CSV, exact numeric ordering, conversions, union trimming, concurrent destination creation and simulated replacement failure.
- `tests/test_serialization.py` verifies worksheet XML line endings, CSV structure and limits, scalar precision, missing-value comparisons, alternate empty cells, formula caches, repeated exports and destination preservation.
- `tests/test_rc4.py` checks XML 1.0 boundaries in headers and cells, existing workbook protection, CSV header collisions and competing separators. The GUI suite also verifies failed export over a valid workbook.
- `tests/test_gui.py` runs the real Qt window offscreen with controlled dialogs. It checks worker lifecycle, metrics, conversions, history, failed and successful imports, protected exports, cancellation and recovery.
- Rebuild using `build_windows.ps1`. Verify `dist\1.0.0\DataFlow\DataFlow.exe`, bundled SVG, example files, review inventory and absence of Virtual Keyboard libraries. Check startup and normal exit.

## Independent manual checks still required

- [ ] Repeat tests on unrestricted Windows. Launch from Explorer and a relocated folder on a clean offline machine without Python. Check icons, checkbox, file dialogs, keyboard input, resizing, shortcuts and drag and drop.
- [ ] Run the complete demo in the packaged UI. Inspect Excel values, SUM results, frozen row, filters, literal text and leading zeros in Microsoft Excel. Inspect CSV as text.
- [ ] Try inventory with orders in strict and union modes. Toggle source tracking. Exercise rename, filter, sort, keep, drop, conversion failure, reset and cancellation.
- [ ] Test locked files, storage exhaustion and external changes during a confirmed overwrite on disposable outputs. Verify original bytes. A new-file collision test does not cover simultaneous changes to a confirmed replacement.
- [ ] Review exact source publication contents and the separate executable redistribution checklist in DEPENDENCIES.md.
