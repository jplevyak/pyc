# 257 — the REPL's bitcode cache outlives the compiler

**Status:** open. Found 2026-12-25.

`pyc --repl` keeps the bitcode of each input in `~/.cache/pyc_repl`, keyed on the input's text
and the permissive flag alone (`try_compile_jit`, `repl.cc`). After pyc is rebuilt or upgraded,
the same input runs the old compiler's code, so a fixed bug still shows.

A second fault: with stdin redirected from a file, the REPL reads the file again and again.
The forked child's exit moves the offset it shares with the parent. A pipe is unaffected.

**Proposed fix.** Mix the version stamp and the binary's size and modification time into the
key. Close stdin in the child, or leave through `_exit`.

**Verification.** Run an input, rebuild with a change to its answer, and run it again; and
`pyc --repl < file` ends at the end of the file.
