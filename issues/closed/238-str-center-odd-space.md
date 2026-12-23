# 238 — `str.center` put the odd space on the wrong side

**Closed 2026-12-23. Silent wrong answer.**

`"ab".center(5)` gave `' ab  '`; CPython gives `'  ab '`. When the padding is
odd, CPython puts the extra space on the left if the width is odd, and on the
right if it is even. pyc always put it on the right. (`format(s, "^5")` does put
it on the right, in CPython too.)

Test: `tests/str_center_odd_width.py`. Gates and sweep in
[207](../207-core-library-batch.md), batch 7.
