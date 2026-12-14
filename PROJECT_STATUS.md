# DataFlow v1.0.0 — Project status

## Initial source release

The independent RC4 review reported 189 passing tests, including five Qt GUI cases, and successful Windows executable validation. The application behavior is frozen. Release preparation changes version metadata, build paths, documentation, dependency grouping and CI. The MIT license covers author-controlled project material. Third-party terms and binary redistribution remain separate.

Local v1.0.0 validation on Windows 11 with Python 3.12.10 passed all 189 tests in 10.47 seconds, including five offscreen Qt tests. Dependency checks passed in the existing environment. The Windows and Linux CI workflow awaits its first GitHub run. The RC4 executable evidence below is historical. No v1.0.0 executable was built or distributed.

## Historical RC4 record

## RC4 scope and baseline

The independent RC3 run passed 143 tests in 11.62 seconds. RC4 addresses the three additional cases reproduced against that build.

- XLSX headers and values are checked against the XML 1.0 character ranges before assignment. RC3 could replace a good workbook with malformed XML containing U+FFFE or U+FFFF. RC4 rejects the export with a coordinate and code point. The carriage-return rewrite remains unchanged.
- The malformed record `A;"broken,12` under `id;Name,EUR` previously passed as comma-separated. When a competing parser fails, the surviving interpretation must have valid quoting across logical records. Delimiter detection remains heuristic.
- CSV headers must be unique in the actual serialized text. Numeric 1 and text "1" now trigger a rename request before replacement.

## RC4 validation

The 46 new cases cover invalid XML in headers and values with and without CR, valid Unicode boundaries, competing delimiters, CSV header collisions and preservation of an existing workbook through the real offscreen GUI.

- On 14 December 2026 the full Windows build script completed offline in the existing Python 3.12.10 environment. Dependency checks passed. The single complete RC4 suite passed **189 tests in 8.87 seconds** with no failures or skips, including five offscreen GUI cases. The new GUI case reported B3 and U+FFFF and preserved both source and destination bytes.
- The demo went from 46 rows, 6 columns, 7 missing cells and 1 duplicate to 44 rows, 6 columns and zero missing cells or duplicates. Independent reconstruction matched all 44 CSV and XLSX records, including totals of 170 and 8,550. Cell types, filters, frozen header, strict and union behavior and all three original files were verified.
- The local build at `dist\rc4\DataFlow\DataFlow.exe` opened a responsive hidden Windows workspace and exited normally with code 0. SHA-256 `b1b392b4576b7df8b685f564949502125a51fc77c84428fb9fca243f1c776dfc`. All five embedded application modules and bundled assets matched the project. The optional pandas Styler hook reported missing `jinja2`. DataFlow does not use Styler.
- The 182 native filenames matched RC3. No Virtual Keyboard filenames, direct imports, delayed imports or embedded archive entries were found. The 26-package inventory still contains only commercial references for PySide6 notices. Executable redistribution remains suspended pending the separate licensing review. No repository, publication or project license assignment occurred.

## Historical RC3 record

Prepared for independent validation on 14 December 2026. No repository creation, commit, external publication or project license assignment. Executable redistribution remains a separate release decision.

### Earlier evidence

- The original RC1 Windows run had 33 passes and five failures at the restricted filesystem's hard-link operation. RC2 switched new Windows exports to a rename that refuses existing destinations.
- RC2 passed 87 tests locally in 9.96 seconds. The independent RC2 validation passed the same 87 in 6.05 seconds. That review confirmed the demo, GUI checks and Virtual Keyboard exclusion, then identified the seven issues below.
- All seven RC2 failures were reproduced locally on disposable files before correction. The RC2 worksheet XML contained CR CR LF for CRLF input. The reader also lost a final uncached formula record. The previous builds remain separate from RC3.

### RC3 corrections

| Finding | Decision and verification |
| --- | --- |
| HIGH-1 | Preserve CR as an XML character reference using the original text at affected coordinates. Verify XML, exact headers, values and distinct records through two XLSX cycles. |
| HIGH-2 | Quote all CSV fields. Round-trip one and two columns containing competing delimiters, quotes and line breaks. |
| MEDIUM-1 | Reject malformed quoted headers when a different separator would treat broken quotes as bare text. Preserve valid single-column files. |
| MEDIUM-2 | Validate Python, NumPy, pandas nullable and Decimal numbers before cell assignment. Reject unsafe or unsupported scalars with the cell coordinate. |
| MEDIUM-3 | Missing strings, whitespace, nulls and union blanks use a common duplicate key. Statistics and removal share the comparison and retain the first record. Boolean, numeric and textual values remain distinct. |
| LOW-1 | Check actual CSV output with the bounded reader before replacing the destination. The reference limit is 131,072 characters per field, including headers. |
| LOW-2 | Reject integral decimals outside the 15-digit integer range on the first write. Verify safe numbers over three XLSX cycles. |

The explicit empty inline-string mechanism remains in place. Tests cover empty text elements, ordinary numeric blanks, cached results and uncached trailing formulas. Import rejects a formula without a readable cached result and advises recalculation. The GUI retains its previous dataset after rejection.

### RC3 validation

Windows 11 build 26300, Python 3.12.10, pandas 2.2.3, NumPy 2.5.5, openpyxl 3.1.5 without lxml, PySide6 6.12.1, pytest 9.2.0 and PyInstaller 6.22.3. The restricted Windows environment uses the project's existing virtual environment.

- The full PowerShell build ran offline. `pip check` passed. The single complete RC3 pytest run reported **143 passed in 8.34 seconds**, with zero failures or skips. This includes the 87 RC2 cases, 55 serialization cases and one new GUI case.
- All four offscreen GUI tests passed with controlled dialogs. The new case verifies the union duplicate count, retained first row and workspace preservation after an uncached formula error.
- The demo went from 46 rows, 6 columns, 7 missing cells and 1 duplicate to 44 rows, 6 columns and zero missing cells or duplicates. Quantity totaled 170 and Revenue 8,550. Order 0003 received the only Unknown status. An independent calculation from the source CSV and workbook matched all 44 output records in both formats. XLSX cell types, text identifiers, frozen row and filters passed. Inventory failed strict merge as expected and succeeded in union mode. All three source files remained byte-identical.

### RC3 Windows validation build

- `dist\rc3\DataFlow\DataFlow.exe` opened a responsive hidden Windows window titled `DataFlow | Workspace` and exited normally with code 0. SHA-256 `4d2231b0cec9f44806e80ff2f360eed5805092170a5afb32705dc445c0f27e35`.
- All five embedded DataFlow Python modules matched compiled source after filename normalization. Bundled docs, dependency guide, demo files and checkbox SVG matched the project. PyInstaller reported missing optional `jinja2` from the pandas Styler hook. DataFlow does not use Styler.
- The 182 native filenames matched RC2. No Virtual Keyboard component was found by filename, direct or delayed binary imports, or embedded Python archive names. The environment inventory contains 26 distributions. PySide6 notices still contain only commercial references. Qt PDF, QML, Quick and other dependencies remain subject to review.

## Limitations and release gates

- CSV is text. It cannot retain type distinctions such as numeric 1 and text "1". Missing-value comparisons remain consistent across the tested union round trips. Encoding detection remains heuristic, especially for UTF-16 without a BOM. CSV limits follow the Python parser. Spreadsheet software can reinterpret CSV text.
- XLSX imports cached formula results, which may be stale. Recalculate before import. Other editors may remove explicit trailing empty strings or convert them into indistinguishable blank numeric cells. Formatting alone does not create records. Formatting, macros, original formulas and displayed zero padding are outside the flat dataset.
- Preview shows 1,000 rows. Statistics run synchronously. Snapshots and XLSX serialization use memory. Preserving CR text requires an extra worksheet XML pass. Ambiguous blank Excel cells may require reading the formula view.
- New non-Windows exports still require hard links. Confirmed replacement does not resolve concurrent external edits. Disk exhaustion, power loss, other platforms and alternate dependency combinations remain untested here.
- **Source** — The initial public source candidate includes the maintained `packaging/windows.spec`, synthetic demos, screenshots, tests and documentation. Generated specifications, environments, builds and inventories remain excluded.
- **Executable** — Local validation only. The [dependency review](DEPENDENCIES.md) and [manual validation](docs/VALIDATION.md) remain open. No clean-machine test, full interactive packaged demo, Microsoft Excel rendering or recalculation check was performed. Verify licenses, notices, corresponding source arrangements and all bundled native components separately.
