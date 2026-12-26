# 257 — the REPL's bitcode cache outlives the compiler

**Status:** closed 2026-12-25. Found the same day.

`pyc --repl` keeps the bitcode of each input in `~/.cache/pyc_repl`. It was keyed on the
input's text and the permissive flag alone, so after pyc was rebuilt or upgraded the same input
ran the old compiler's code, and a fixed bug still showed.

A second fault: with stdin redirected from a file, the REPL read the file again and again. The
forked child exits with input still in its copy of the buffer, and seeks the shared file back
to it.

**Fix** (`repl.cc`). The key includes the compiler (`compiler_id`): its version, and the size,
time and inode of the binary (on Linux) and of every library file. Stdin is unbuffered, so the
child has nothing to give back.

**Verification.** By hand, since the harness does not drive the REPL: an input run twice adds
one cache entry, and once more after a library file changes adds another; `pyc --repl < file`
ends at the end of the file.
