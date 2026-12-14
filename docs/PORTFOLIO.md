# DataFlow v1.0.0 — Portfolio case study

DataFlow is an independent, AI-assisted desktop project built around a common spreadsheet task. Two monthly orders files use different formats. The CSV stores quantities as text, while the workbook stores them as numbers. Both contain order identifiers that must keep their leading zeros.

## From two files to one table

The [import view](images/import.png) shows 46 rows from two sources, seven missing cells and one duplicate. Removing one empty record, removing the duplicate and filling the missing Status leaves [44 complete records](images/cleanup.png).

The second screenshot precedes conversion. Quantity and Revenue still show Mixed. Converting those two columns to Integer gives totals of 170 and 8,550 while Order ID stays text. The demo uses synthetic data and represents no client engagement.

## Engineering choices

DataFlow separates file handling, table operations and the Qt interface. A bounded history supports undo and redo. Export validates the output before replacing an approved destination. Automated tests check cell types, exact text, duplicate counts and preservation of existing files.
