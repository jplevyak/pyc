# 231 — A complex literal compiles to a float

**Status:** closed 2026-12-23, filed the same day, found while fixing
[229](229-type-of-a-builtin-value.md).

## Symptom

```python
print(1j)
print(1j * 1j)
```

CPython prints `1j` and `(-1+0j)`. pyc prints `1.0` twice, with no warning,
also under `--strict`. README.md says `complex` is not supported, and
`complex(1, 2)` is refused; the literal is not.

## Fix

`make_num_pyda` (`python_ifa_build_if1.cc`) refuses an imaginary literal,
naming it and its line, in every mode: there is no approximation to accept.
Supporting `complex` would be a new type, not planned here.

## Verification

`tests/complex_literal_refused.py`. No program in `tests/`, the library or the
corpus has a complex literal.
