# DataFlow v1.0.0 — User guide

Start DataFlow from source or launch DataFlow.exe from its complete validation folder. Use Ctrl+O or drop CSV and XLSX files onto the window. Select a worksheet when prompted.

## Import

Strict mode requires matching headers. Union keeps differing columns and fills absent cells with missing values. Track source file adds `_source`. This column participates in duplicate and empty-row checks. Disable it for cross-file cleanup or drop the column first.

CSV data stays text. Use UTF-8 or UTF-16 with a byte order mark. DataFlow also tries Windows-1252 and Latin-1. Quote delimiters within fields, including column names. If a delimiter is ambiguous or records differ in width, fix the file before importing.

CSV output uses UTF-8 with a byte order mark and quotes every field, including headers. Commas, tabs, pipes, semicolons, quotes and line breaks stay inside their fields. The reference Python parser allows 131,072 characters per field after unquoting. Import and export use the same limit. Shorten larger fields before saving.

Rename headers that would produce identical CSV text, such as numeric 1 and text "1". When a header admits multiple separators and a quoted record is malformed, DataFlow checks the competing interpretation for bare quotes. Use paired quotes around fields and double embedded quotes. Delimiter detection remains heuristic.

Excel imports stored cell values. Display padding on numeric identifiers is lost. Recalculate and save formulas before import because only cached results are read. A formula with no readable cached result can block import, including in the final row. Recalculate and save or replace the formula with a value. Genuine Excel errors such as `#REF!` become ordinary text codes. The preview shows up to 1,000 rows. Changes affect all rows.

## Clean and transform

- Trim removes surrounding whitespace from text. Missing includes empty and whitespace-only text and nulls. Remove empty rows deletes records with all cells missing.
- Duplicate counts and removal use the same comparison and keep the first occurrence. TRUE, 1 and text "1" are distinct. Numeric 1 and 1.0 compare equal. Empty strings, whitespace-only text, nulls and blanks introduced by union are equivalent. Text such as "NA" and "nan" remains a value.
- Numeric sorting uses exact decimal keys, keeps equal values in input order and places blanks last in either direction. Sorting leaves the original values and types intact.
- Integer and Decimal accept signs, a decimal point and scientific notation such as `-1.25e2`. Underscores, grouping separators, decimal commas, booleans and non-finite text are invalid. Invalid values cancel the operation. Keep IDs as Text to retain leading zeros.
- Undo (Ctrl+Z) and Redo (Ctrl+Y or Ctrl+Shift+Z) use up to ten prior snapshots. Reset restores the import. Successful replacement imports clear history.

## Export

Use a fresh filename. DataFlow blocks imported paths and prompts before replacing existing outputs. Close open workbooks if replacement fails. Avoid concurrent edits to the destination.

XLSX writes a flat worksheet with styled headers, filtering and a frozen top row. Formula-like and error-like strings remain literal. DataFlow preserves explicit empty records on reimport, including trailing rows. CRLF, LF, CR and intentional blank lines are preserved. Other editors may remove explicit empty text cells. Ordinary empty numeric cells and formatting alone do not mark a trailing record. Blank cells return as empty strings. Workbook formulas, original formatting, charts and macros are omitted.

DataFlow rejects characters outside the XML 1.0 character set before writing the workbook. The error identifies the cell (row 1 for headers) and Unicode code point. Correct that character in the source and retry. Tabs, CR, LF, emoji and other valid supplementary characters are preserved.

The XLSX maximum is 1,048,575 data rows plus headers, 16,384 columns and 32,767 characters per cell including headers. All integral values, including Decimal inputs such as 1e15, must fit 15 digits. DataFlow rejects 1e15 on the first export. Decimals must survive conversion to a finite float with at most 15 significant digits. If export flags a cell, convert unsafe numbers to Text or use CSV within its field limit. CSV has no type metadata. Spreadsheet software may interpret values as formulas or remove leading zeros.

Import both orders files in strict mode with source tracking off. Trim, remove empty rows, remove duplicates, fill Status with Unknown, then convert Quantity and Revenue to Integer. Expect 46 imported rows and 44 cleaned rows with no missing cells or duplicates.
