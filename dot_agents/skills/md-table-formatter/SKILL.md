---
name: md-table-formatter
description: Formats markdown tables with consistent spacing while preserving content, column count, and alignment. Run every time a markdown table is created or modified in any file.
---

# Markdown Table Formatter

Formats valid pipe tables with consistent spacing while preserving content,
column count, and left/center/right alignment markers. Padding is
Unicode/display-width aware and based on the Markdown source text. Escaped pipe
characters inside cells are preserved, and tables inside fenced code blocks are
left unchanged.

```bash
python3 {skill_path}/format-table.py file.md
```

Pipe mode:
```bash
cat file.md | python3 {skill_path}/format-table.py
```

The formatter prints the whole file to stdout and does not change it. Check the
output, then apply it to the file yourself.

Valid tables only: 2+ rows, exactly one separator row (`|---|---|`) directly after
the header, equal column counts. Invalid/uneven tables are left unchanged.
Indentation of the first row is kept, so tables nested in list items stay nested.

Finish only after confirming the table still has the intended rows, columns,
content, and alignment.
