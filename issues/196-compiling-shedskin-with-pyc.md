# 196 — compiling shedskin with pyc

**Status:** open, tracking. Filed 2026-11-19; plan and measured frontier added 2026-12-08 (below, "Plan"). This lists what stands between
pyc and compiling shedskin's own compiler source
(`../shedskin/shedskin`, 7aef6e02, about 16.7k lines in its top-level
modules and `state/`), measured with a driver that calls
`Shedskin.commandline()`.

The first three blockers are fixed: [191](closed/191-base-class-named-through-a-module.md),
[192](closed/192-multi-line-parenthesized-import.md) and
[193](closed/193-zero-argument-super.md). `typing` and `@dataclass` landed
in [195](195-typing-and-dataclasses.md). The next stop is `typing.NamedTuple`
(`python.py:560`, below). With that class replaced by hand with the plain
class a lowering would produce, pyc stops within 3 seconds at `log.py:11`,
`class ShedskinFormatter(logging.Formatter)`, because there is no `logging`.

**This is an inventory, not a compile trace.** It comes from reading the
imports and grepping for features pyc is known to refuse, so it is a floor.
More is likely behind it, and whether ifa can type the program at all
(item 5) is unknown until everything else is through.

## 1. The `ast` module (decides feasibility)

shedskin is a Python compiler, and it parses with CPython's `ast` module,
which CPython implements in C: `python.py:376` returns
`ast.parse(filebuf)`. Twelve modules import `ast`, and everything after the
parse walks CPython's node classes (about 500 `isinstance` calls). pyc would
need:

- the node classes with CPython's exact fields and `_fields` (around 100);
- a parser producing them, either by exposing pyc's own C++ parser (DParser
  with `python.g`, whose AST is not CPython's) or with a parser written in
  Python;
- `ast.iter_fields`, a generic read of a node's fields by name, used by
  `BaseNodeVisitor.generic_visit` (`ast_utils.py:173`);
- `ast.unparse` (for example `infer.py:1965`) and `ast.walk`.

This is larger than everything else here put together.

## 2. Visitor dispatch by computed name (decides feasibility)

`BaseNodeVisitor.visit` (`ast_utils.py:160`) finds each node's handler like
this:

```python
method = "visit_" + node.__class__.__name__
visitor = getattr(self, method, None)
```

pyc refused both parts: `getattr` with "builtin 'getattr' is not supported
by pyc", and `x.__class__`. **The first line compiles since 2026-12-04**
([219](closed/219-class-values-type-and-getattr.md) part A: class values,
`type`, `__class__`, `__name__`), **and the second since 2026-12-05**
(219 part B, closed): the visitor, and `makefile.py`'s
`getattr(self, attr)` with `attr` a per-caller literal, match CPython on
both backends and under `--strict`. The design notes follow. A `getattr` whose name is a run-time string is a lookup of an
attribute from a string at run time. Two answers fit pyc's contract:

- support `getattr`/`hasattr` with a computed string on a receiver whose
  classes are known, compiled to a table of each class's attributes.
  Implementing CPython's own by-name lookup is not analysis by name. The
  table's result type is the union of the matching attributes, so
  visitors whose `visit_*` methods share a signature type cleanly;
- refuse it, which stops shedskin here.

There are also constant-string uses (`getattr(node, "level", None)`,
`getattr(self.options, "local_deps", False)`, 8 `hasattr` calls) and
`type(...)` / `__class__.__name__` elsewhere (26 and 18 matches). The
constant-string forms are easy: they are a member read, with the default
used when the class has no such member.

## 3. Missing standard-library modules

| module | imported by | note |
| --- | --- | --- |
| `ast` | 12 modules | item 1 |
| `logging` | `__init__`, `log`, `error`, `infer`, `typestr`, `cmake`, `extmod` | **done 2026-11-19** ([197](197-logging.md)); `logging.Formatter` subclassed |
| `pathlib` | 10 modules incl. `python`, `cpp`, `graph`, `state/*` | **done 2026-11-20** ([202](202-os-and-pathlib.md)), with a real `os.path` |
| `argparse` | `__init__`, `config`, `cmake` | the command line; **refused** ([206](206-argparse.md), decided 2026-11-20): its Namespace is named and typed at run time, so a shedskin driver must replace `commandline()` |
| `subprocess`, `platform` | `__init__`, `config`, `makefile`, `cmake` | **done 2026-12-06**: `platform.system()` and the rest of uname; `subprocess.run` and `check_output` in the four shapes shedskin uses (`tests/subprocess_argv.py`, `tests/subprocess_shell.py`). A program passing both a list and a str, as shedskin does, compiles since [222](closed/222-one-exception-class-with-two-field-types.md) (`tests/subprocess_mixed_cmd.py`). `capture_output` (`cmake.py:691`, `:927`) is not done |
| `shutil`, `glob`, `zipfile`, `sysconfig` | `makefile`, `cmake` | build-system generation only |
| `sqlite3`, `tokenize` | `stats` | statistics only |
| `textwrap` | `cpp` | **done 2026-11-20** ([205](205-textwrap.md)) |
| `importlib` | `python` | **done 2026-12-06**: `importlib.util.decode_source`, the only call (`python.py:369`); `tests/platform_decode_source.py` |

`typing`, `dataclasses`, `sys`, `os`, `re`, `collections`, `time`, `io`,
`struct`, `string`, `random`, `math`, `itertools`, `functools` and `copy`
have pyc stubs. Those stubs probably lack some functions shedskin calls;
not checked yet.

A driver that only translates `.py` to `.cpp` could leave out the
build-system and statistics modules (`makefile`, `cmake`, `stats`), but
`__init__.py` imports all of them at the top. That would be a corpus-style
edit to shedskin, and `logging` and `pathlib` would still be needed.

## 4. `typing.NamedTuple`

**Done 2026-12-06** ([220](closed/220-a-tuple-that-carries-its-class.md)): a
NamedTuple is a real tuple whose type is its class, so the tuple uses below
are CPython's rather than refused. `tests/namedtuple_varlookup` is
`VarLookup`, `smart_lookup_var` and both callers as shedskin writes them,
and it matches CPython on both backends and under `--strict`. The rest of
this section is the analysis as it stood before.

One use: `VarLookup(var, is_global)`, `python.py:560`. Its five
constructions are in `smart_lookup_var`, and its two callers
(`python.py:554`, `cpp.py:4436`) only test it for truth and read `.var` and
`.is_global`. A lowering to an immutable class (the frozen-dataclass
machinery of 195) serves it exactly, provided every use of the instance as a
tuple is refused: indexing, unpacking, `len`, iteration, `==` against a
plain tuple, `hash` agreeing with the plain tuple, and
`isinstance(p, tuple)`. The last two compile silently unless refused
explicitly.

A NamedTuple that is a real tuple needs subclassing of built-in containers,
which pyc does not have at all: `class P(tuple)` and `class P(list)` both
fail at construction ("illegal call argument type 'P'"). A tuple is made by
the `make`/`make_seq` primitive on `sym_tuple` (`python_ifa_build_if1.cc`
around line 1159); a user class by cloning its prototype and calling
`__init__` (`python_ifa_build_syms.cc` around line 3140). A subclass takes
the second path and so has neither a constructor taking the iterable nor
any elements. Fixing that is ifa work: a sequence CreationSet that carries a
class, with codegen giving it tuple layout and the class's methods.

## 5. The analysis itself (unknown)

16.7k lines of AST-walking code with 62 lambdas and 59 generators. The node
classes share the `ast.AST` base, so a field holding many node kinds is
polymorphism under one user-visible base (hoisted, not split), not a union
pyc must refuse. Nothing can be measured here until items 1 to 3 are done.

## Where it stops (measured 2026-12-08)

`pyc drv.py`, with `drv.py` doing `from shedskin import infer, cpp, graph,
config` against a copy of 7aef6e02, stops on imports only: `ast` (11
modules), `argparse` (`__init__.py:10`, `config.py:8`, and a function-local
`import argparse as ap` at `cmake.py:60`), `collections.abc`, and `glob`,
`shutil`, `zipfile` (`cmake.py`). The package `__init__.py` imports
`cmake`, `makefile` and `stats`. The modules that translate `.py` to `.cpp`
do not (`ast_utils`, `config`, `state/*`, `error`, `extmod`, `graph`,
`infer`, `python`, `typestr`, `virtual`, `utils`, `log`, `cpp`: about 12k
lines).

## Plan (2026-12-08)

Scope: `shedskin translate` only. Done means a pyc-built shedskin writes
byte-identical `.cpp`/`.hpp` to CPython-run shedskin for all 77
`shedskin_examples` programs.

**Step 0: the `Constant.value` shape.** Done:
[closed/223](closed/223-dispatch-on-an-argument-every-clone-folded.md), a
dispatch on an argument every clone had folded, aborting at run time, and
[closed/224](closed/224-an-undecidable-isinstance-is-not-a-demand.md), an
`isinstance` or field read on such a field refused instead of demanding a
split.

**Step 1: a port tree, checked with CPython first.** Done 2026-12-08:
[shedskin_port/](../shedskin_port/README.md). `export.sh` unpacks upstream
`shedskin/` at the pinned `COMMIT` and applies `pyc_port.patch` plus
`driver.py`. The README tables each edit:

- `__init__.py` gives way to `driver.py`, `getopt` into a plain `Options`
  class, `translate` only (option 3 of [206](206-argparse.md) done by hand).
  `cmake`, `makefile` and `stats` drop out, with `glob`, `shutil`,
  `zipfile`, `sysconfig`, `sqlite3` and `tokenize`.
- `config.py`'s `import argparse` (an annotation only) moves under
  `TYPE_CHECKING`.
- `ast_utils.generic_visit` uses `iter_child_nodes`.
- The planned `infer.py:1965` guard is not needed: upstream already wraps
  it in `isEnabledFor`.

`oracle.sh` translates every corpus program with both trees under CPython.
**Upstream is not deterministic, even with `PYTHONHASHSEED=0`**: `#include`
order and lambda numbering follow object identity (two seeded upstream runs
of `sieve`, or of `mastermind2`, differ). So the oracle reports SAME,
PERMUTED (the same lines in another order) or UPSTREAM-VARIES (upstream
differs from itself too), and DIFF only where upstream is stable. Result on
the 77 programs (about 20 minutes at `nproc`): 18 SAME, 54 PERMUTED,
1 UPSTREAM-VARIES (`mastermind2`), 0 DIFF. 4 fail in both arms: `msp_ss` and
`rsync` with rc 1, and `amaze` and `othello3` timing out at 600 s. The port is
a CPython no-op.

For Step 4 this means the target cannot be byte-identical output. The order
depends on hashing and on object identity, and a pyc-built shedskin has
neither CPython's str hash nor its addresses. PERMUTED is the bar, or
shedskin's ordering made independent of both.

**Step 2: the `ast` bridge.** Done 2026-12-08. CPython parses; pyc reads.

- `scripts/gen_ast_module.py` (run once by CPython) introspects the running
  `ast` module and generates `pyc_lib/ast.py`. The field kinds come from
  each class's ASDL docstring, since 3.12 has no `_field_types`. It emits:
  - the classes with their real bases; omitted fields are None (an `int`
    field is 0) and positions default to 0;
  - the deprecated `Index`/`ExtSlice`/`Param`/`Suite` as never-built
    classes;
  - one reader per class, with readers per ASDL type that never return
    None except for a `T?` field, and for the two lists whose items may be
    None (`Dict.keys`, `arguments.kw_defaults`);
  - per-class `_dump` (CPython's `ast.dump` with its defaults) and
    `_children`;
  - `dump`, `iter_child_nodes`, `walk`, `get_docstring` and
    `NodeVisitor`.

  The dumper CPython runs is embedded in the module.
- `ast.parse(src)` writes a temp file and runs `python3 -I -c DUMPER`
  through `subprocess.check_output`. The dump is one token per line, prefix
  order, and its header carries the Python version, which the reader checks.
  A `SyntaxError` comes back with CPython's message.
  Since 2026-12-20 any `python3` from 3.12 on will do: the module is
  generated by 3.12 (pyc's target, `TARGET_PYTHON` in `test_pyc.py`), and
  the dumper writes only 3.12's fields. A node class or newer field that
  3.12 lacks is a `SyntaxError` at its line
  (`tests/ast_parse_past_target.py`). Before, any other version refused to
  parse at all, so a program using `ast` failed on a machine with 3.13.
- Refused: ints past int64 (`othello2`, `othello3/ref.py` have one) and
  complex constants, as `SyntaxError`. Not provided: `_fields`,
  `iter_fields`, `unparse`, `literal_eval`, and the `Num`/`Str` aliases.
- A `Constant` built per value type keeps each CreationSet to one type
  (closed/224). `get_docstring` tests through a `_docstring` method so the
  analysis answers it per Constant.
- Measured: a pyc-built program parsing and `ast.dump`ing the 176 corpus and
  shedskin source files matches CPython on all but the two refused ones.
  `tests/ast_bridge.py` (`--strict`, both backends) covers construction,
  dump, walk, docstrings, positions and SyntaxError. Its compile takes 45 to
  70 s, so `test_pyc.py` gained a per-test `.timeout` sidecar.
- **`NodeVisitor` on a real tree: working since 2026-12-09**
  ([closed/225](closed/225-a-visitor-over-a-heterogeneous-tree.md)). The
  computed `"visit_" + class name` over a formal holding ~60 node classes
  compiles under `--strict` and matches CPython. Still open:
  [226](226-a-constants-value-over-the-whole-ast-walk.md), a Constant's
  value read over a whole `ast.walk`. Step 4's next measurement is one
  real shedskin pass.

**Step 3: small pyc fixes.** `collections.abc`: done 2026-12-08.
`pyc_lib/collections` is a package, and `abc` binds the ABC names as
annotation placeholders, as `typing` does (shedskin uses only `Iterable`
and `Iterator`, only in annotations; `tests/collections_abc_annotations.py`).
`isinstance` against one is not supported. The `if TYPE_CHECKING:` elision
this step first listed already exists (`python_ifa_dataclass.cc`,
`lower_typing`).

**Step 4: compile the translator in phases, each against the oracle.**
(1) `graph.parse_module` only, printing per-module counts of functions,
classes and variables; (2) plus `infer.analyze`, printing every
variable's type set sorted; (3) plus `cpp.generate_code`, the full diff.
Risk: compile time (othello3, far smaller, takes about 170 s). Measure
`PYC_DBG_PHASES=1` at (1) first. **Stop condition:** if FA on (1) alone
exceeds about 30 minutes or memory, analysis scale is the next issue, ahead
of features.

*Phase (1), 2026-12-09.* The driver is `shedskin_port/phase1.py`. It runs
`pre_analyze` and prints, per module, the number of functions, classes,
globals and lambdas the visitor found. Under CPython: `sieve` gives
builtin 52 49 3 0, math 61 0 9 0, sieve 3 0 9 0, time 13 1 6 0. With pyc:

- The frontend first stopped on four missing names. `oct`, `ImportError`,
  `ModuleNotFoundError` and `frozenset` are now builtins, and so are
  `str.zfill` and `sys.path`. Then `str.format`, which did not exist:
  shedskin calls it 33 times, 26 of them on a literal. A literal's
  `.format(...)` is lowered at compile time like an f-string; any other
  receiver goes to a run-time `str.format` over `*args` of one type
  (`tests/str_format.py`, `frozenset_basic.py`, `oct_and_import_errors.py`).
- Then about 80 cascading "has no type" errors, from one cause: a module
  first imported inside a function body was initialized only by that
  function. `error.error()` does `from . import infer`, so `infer`,
  `utils`, `graph` and `log` never ran. An imported module's code is now
  a function, run once on the first import that executes, as in CPython
  (PYTHON_FRONTEND.md §6.5, `tests/import_runs_once.py`). The corpus
  check sweep `check__default__3e8ab9f0+aff69568` has every verdict
  unchanged from `d5e9d6e6+01d3955e`. Contours: EntrySets +1.8% and
  CreationSets +2.6%, each program's share of the new builtins' method
  values; shapes unchanged; one container CreationSet more in each
  program that imports `sys` (`sys.path`).
- With every module initialized, analysis reaches all of shedskin. It
  converges in 663 s, 5.4 GB, under the stop condition. The remaining
  errors are typing and library gaps: `str.rsplit` (missing),
  `sorted(ERRORS, key=lambda x: ...)` over a set of tuples, and
  `graph.py`'s `_mv` global, which `getmv` reads inside a
  `try`/`except NameError` before `setmv` binds it.
- 2026-12-10. `str.rsplit` and `ast.unparse` now exist; `ast.unparse` has
  CPython rebuild the tree from its `ast.dump` text and unparse it
  (`tests/str_rsplit.py`, `ast_unparse.py`). The `ERRORS` sort failed on
  `Optional[int]` line numbers, a `None`-or-int slot pyc refuses
  ([048](closed/048-none-int-field-pair-runtime-abort.md)); the port's
  `error.py` now uses `-1` for "no line" (`shedskin_port/README.md`). The
  `_mv` errors were downstream: a standalone copy of that code gives
  CPython's output.
- 2026-12-10, later. `{None, S}` is now exact
  ([048](closed/048-none-int-field-pair-runtime-abort.md) closed), and
  `x is not None` now narrows. Upstream's `error.py` still does not compile:
  the `Error` tuples are several tuple CreationSets, one per contour of
  `error()`, and `print_error`'s unpack reads their union at a stride
  ([ifa/217](../ifa/issues/closed/217-a-union-of-tuples-read-at-a-stride-with-an-optional-position.md)).
  Its sort key, `x[2] if x[2] is not None else -1`, also re-reads `x[2]`,
  and no narrowing reaches the second read. The port keeps its `-1` edit.
  217 closed the same day: the union of `Error` tuples reads, compares
  and unpacks (`tests/tuple_set_optional_fields.py`, which also needed
  the None arm keyed on `self` and `int.__eq__` testing None first). The
  sort key's second `x[2]` is the one thing left.
- 2026-12-10, last. The second `x[2]` narrows. A test of one constant-key
  read of a tuple now restricts every equivalent read it dominates: the
  same selector, the same constant and the same receiver value. A tuple
  is immutable, so the reads are one value (`fa.cc`
  `narrow_repeated_reads`). The receiver being tuple-only is a converged
  fact: it is checked at quiescence, and a site that fails it is
  disabled and the analysis runs again. In a lambda this also needed the
  parameter to be a local, SSU-converted like a `def`'s; lambda scopes
  never ran that marking. Upstream's `error.py` compiles as written
  (C, LLVM and `--strict`), and the port's `-1` edit is gone.
- `python.py`'s `next(path for path in ...)` needed a lazy generator
  expression. Every generator expression is now CPython's hidden generator
  function, with `next(it, default)` and `zip`, `min` and `max` over any
  iterable (PYTHON_FRONTEND.md §5.2, `tests/genexpr_lazy.py`,
  `zip_iterables.py`). That exposed two generator bugs on the C backend: a
  `bool`-yielding generator segfaulted (its handle was cast through the
  yielded type), and a `float` yield was converted to an int and back on
  both backends (`tests/generator_yield_types.py`). Corpus check sweep
  `check__default__362ab246+22b850ed` (final tree; `+2431d58f` before the `zip` change is identical) against `3e8ab9f0+aff69568`: every
  verdict unchanged, EntrySets +0.5%, CreationSets +0.3%, container
  CreationSets −2. Cost: `sat`'s `all(... for info in self.assigns)` in its
  solve loop now creates a coroutine per call and resumes it per element.
  Alone, 17.5 s against 14.5 s with the eager list.
- With these, analysis reaches further, and the next errors are new:
  `ast_utils.py:166`'s `getattr(self, "visit_" + ...)` on a node whose
  type is unknown, `logging.py:308`, `re.py:1557` and `python.py:378`, all
  "has no type", and `python.py:407`'s `__iter__`. A standalone copy of
  `python.py:407`'s function compiles and runs, so that one at least starts
  from an untyped value upstream, not yet found.

- 2026-12-10, re-probe on the unedited `error.py` and no stubs. It first
  found a regression from the run-once change (362ab246): a function-local
  `from M import name` made M's global `name` a local of the importing
  function ("'nodetypestr' is used before assignment on every path",
  `infer.py`'s `from .typestr import nodetypestr`). Fixed in
  `python_ifa_build_syms.cc`:
  - an imported binding is skipped by the local-marking loops;
  - while M is still being built (a circular import, as `infer` and
    `typestr` are), the import creates the name in M ahead of M's own
    binding;
  - an import error results if M never binds it.

  `tests/function_local_from_import.py` covers it. With that, phase (1)
  runs in 21:49 and 6.3 GB (663 s and 5.4 GB before; the analysis now
  reaches more code). The error sites, most of them cascades:
  - `ast_utils.py:166`, `getattr(self, "visit_" + ...)` on a node with no
    type, 8 sites;
  - `logging.py:308`, `for f in self.filters` when no filter is ever added
    (an element that is never written,
    [ifa/072](../ifa/issues/072-FA-empty-container-notype-current-mechanism-and-plan.md));
  - `python.py:378`, `SyntaxError`'s `lineno` and `msg` (pyc's
    `SyntaxError` has neither);
  - `graph.py:209`, `(node, 0, 0) in self.gx.cnode`, a tuple key whose
    `__eq__` does not resolve;
  - `infer.py:2178`, `for cl in gx.allclasses`, with `cl` untyped;
  - `next(... for ...)` and `range(len(l))` sites in `python.py:407`,
    `graph.py:2764` and `extmod.py:41`, where `l` has no type;
  - `error.py:45`, `typestr.py:109`, `python.py:364` and `:542`,
    `python.py:581`.

- 2026-12-10, `python.py:378`. `SyntaxError` has CPython's fields and
  constructor: `msg`, `filename`, `lineno`, `offset`, `text`, `end_lineno`,
  `end_offset`, set from `SyntaxError(msg, (filename, lineno, offset,
  text[, end_lineno, end_offset]))`, None otherwise. `str()` appends the
  file's basename and the line, as CPython's `SyntaxError_str` does.
  `ast.parse` raises it with the position CPython's parser reported: the
  dumper now writes the fields, not `str(e)` (`scripts/gen_ast_module.py`).
  Getting it right exposed three codegen bugs, each silent wrong output:
  - **A prototype copied into an instance of another layout.** A class
    default that only ever holds None is a pointer in the prototype's
    CreationSet; an instance that also stores an int there holds a
    `{None, int}`. The instance was the prototype's bytes, so an instance
    that never wrote the field read its default as a number: `class E:
    lineno = None` with an `__init__` that sets it only sometimes printed
    `2` for an object that never set it, with no warning, on both
    backends. A clone or copy now stores again each member its bytes are
    not readable as through the destination's layout, converted from the
    source's (`cg_copy_reconvert_slots`, using `cg_field_compatible`, as
    a union read does; only for the same field and when the destination's
    type admits the source's). `tests/class_default_none_scalar.py`.
  - **The C backend refused a float stored into a `{None, float}`**
    ("field type mismatch storing a '_CG_float64' into a
    '_CG_opt<_CG_float64>'"): `cg_float_crossing` read every non-scalar as
    a pointer. A `_CG_opt` converts by value, so it crosses nothing.
  - **LLVM emitted with LLVM's default data layout**, not the target's:
    `TheModule` got the target's layout only in `llvm_optimize_module`,
    after emission. Emission sizes structs with it; in the default layout an
    i64 is 4-byte aligned, so a tuple of `{i64, i8}` members came out
    smaller than the target lays it out, and `_CG_to_list_runtime` copied
    only that many bytes: the 6-tuple `ast.parse` builds lost
    `end_offset`. The layout is now set when the module is created
    (`llvm.cc`). The union read through clones that disagree also converts
    a None-only member into a `{None, S}` (`nil_scalar_adapt`).

  `tests/syntax_error_fields.py` covers the fields on both backends and
  `--strict`. Check sweeps (`check__default__e2ed8409+8d7d6638`,
  `check__PYC_LLVM_1__e2ed8409+9710c283`) against the previous pair: no
  verdict changed on either backend, and EntrySets moved only in genetic2
  (+1), loop and pylife (-2). Every program has about 10 more CreationSets
  (exactly 10 in 67 of 77), a fixed cost of the larger `SyntaxError` in
  the builtin module.

  Phase (1) re-probed: 17:51 and 5.8 GB, 158 error lines (171 before).
  `python.py:378` is gone, and with it `typestr.py:109`, `graph.py:2776`
  and `infer.py:742`, `:747`, `:976`, `:1007`, `:1015`, `:1085`. One new
  site appears, `re.py:1577` (3 lines). The rest of the frontier above
  stands.

- 2026-12-11, `graph.py:209`. Root cause upstream: `python.parse_file`
  was typed `{None, Module}`. Its handler ends in `sys.exit(1)`, FA walked
  the exception check after that call before the call's edge existed, took
  the "no exception" branch, and the implicit fall-off `None` joined the
  result. Every `visit(node)` downstream then saw a None node. The
  general defect and an FA fix that was built and withdrawn are
  [ifa/219](../ifa/issues/219-FA-an-exception-checks-follow-branch-is-live-after-a-call-that-cannot-return.md):
  on shedskin the analysis stopped converging with it. What landed is the narrow frontend
  fix: `compute_no_return` finds functions that never return normally,
  resolving calls by Sym (`sys.exit` through its module), and a function
  that returns a value and whose body cannot complete gets no fall-off
  `None`. `tests/except_exit_no_none.py`.

  Found on the way: the unset-field bit of [219](closed/219-class-values-type-and-getattr.md) for a field written through a
  receiver that is a union of classes (a shared `Handler.__init__` setting
  `level`) stamped one representative class's bit, so another class read
  the field as unset and raised AttributeError (`tests/logging_handlers`
  under the FA change). The setter now stamps each class's own bit,
  selected by tag (`cg.cc`, `cg_emit_llvm.cc`).

  Check sweeps (`check__default__082a486d+40e26111`,
  `check__PYC_LLVM_1__082a486d+40e26111`) against the previous pair: no
  verdict and no contour count changed on either backend. Four timeouts
  were taken while another job loaded the machine to about 30, and re-run
  alone all are within their caps: chaos (71 s) and dijkstra2 (57 s) on C,
  kmeanspp (97 s) and the othello3 compile (333 s of 400) on LLVM.
  othello3's flow analysis is 187 s, and HEAD's is 197 s on the same
  machine, so the rise from ifa/207's 138 s predates this change.

  **Phase (1) does not finish with the fix** (killed at 30 min; 17:51
  before). Passes track the old run to a clean settle (63 violations at
  pass 51, 68 before). Then TYPE_CONFL finds 3190 confluences where it
  found 3165, splits 245 EntrySets, and the next reanalyze reports 17,772
  violations and does not end a pass in 8 minutes. The FA cut did exactly
  this (+241 EntrySets, then 16,241), so the trigger is the None leaving
  `parse_file`'s result, not anything the cut did; ifa/219 is corrected.
  A more precise result must not make the analysis diverge: **the next
  step is which 25 confluences are new, why TYPE_CONFL answers them with
  245 contours at once, and why those contours start out violating.**

- 2026-12-12, the divergence, located. `PYC_DBG_CONFLDUMP=1` (new) lists
  the confluences TYPE_CONFL is handed. The 25 new at pass 51 are all
  formals of builtin int operators (`__add__`, `__lt__`, `__eq__`,
  `__sub__`, `__mul__`, `__neg__`, `__pyc_to_bool__`, ...), typed plain
  `int64`. They are constant positions, not type confluences.
  `IFA_DBG_CONSTDEMAND=1` shows who set them: at the pass-50 settle (63
  violations), CONST_DEMAND
  ([ifa/151](../ifa/issues/closed/151-split-an-entryset-on-a-constant-argument-on-demand.md))
  walks back from four violations (AVars 397769, 601247, 678536, 973430)
  into the shared int-operator contours. It nominates 24 formals whose
  callers disagree on a constant, `__add__`'s `self` with 54 constants and
  `x` with 51, `__eq__`'s `x` with 29. TYPE_CONFL partitions them next pass:
  245 EntrySets. After that, values all over the program hold a union of
  nearly every type (`list tuple None bool int64 float64 str bytes dict
  set _Piece Logger ...`): 10,940 error lines at a pass-51 cap. (First
  read as a wrong result; the next entry shows it is not.)

  Without the fix, the run to a pass-53 cap made no such split (an extend
  at pass 52, 76 violations, then one EntrySet).

- 2026-12-12, **what the split does: it unblocks code, it corrupts
  nothing.** The first reading, that a constant partition of the int
  operators produced a wrong, near-top result, is withdrawn. Measured with
  diagnostic probes in `fa.cc`: `PYC_DBG_VIOLLOC=N`, a histogram of where
  the violations are when a pass ends with more than N;
  `PYC_DBG_NEWFUNS=1`, the live function count each pass and the functions
  that became live; `PYC_DBG_IDXREC=1`, the record and creation points
  behind each ifa/134 tuple-index violation. The bisection used a
  temporary filter on which functions CONST_DEMAND may nominate, by name
  and by formal type; it changed what the analysis does, so it was not
  kept:
  - **Bisection.** Of the 24 nominations, only `__add__` reproduces the
    jump, and within it only `str.__add__` (es 1995: 54 constant `self`
    strings, 51 constant `x`, 100 EntrySets, then 16,544 violations).
    `int.__add__` (8 EntrySets), the comparisons, `__sub__` and the rest
    all settle.
  - **Why `str.__add__`.** `P_prim_strcat` folds two constant strings to
    a constant (issues/219). The demand is the visitor's
    `getattr(self, "visit_" + node.__class__.__name__, None)`
    (`ast_utils.py:166`): the name was a plain `str`, so `to_symbol`
    could not resolve it and the dispatch reached no `visit_*` method.
    Split by constant, the name is one constant per class and the dispatch
    resolves. That is exactly what issues/219 meant it to do.
  - **What it unblocks.** Live functions go from 1,414 to 2,094 on the
    pass after the split: 680 functions analyzed for the first time,
    shedskin's whole inference engine (`infer.py`'s `cpa`, `ifa`,
    `iterative_dataflow_analysis`, `propagate`, 89 in all) and its C++
    backend (`cpp.py`'s `generate_code`, 78), with the `ast`, `typestr`,
    `config` and `logging` code they use. The 16,544 violations and the
    near-top unions are the first pass over that code with start-merged
    contours. The tuple reads with non-constant keys are its victims.

  So **every phase (1) probe so far, the 158-error baseline included,
  analyzed only the half of shedskin before the visitor dispatch**, and
  the 13-error convergence with `PYC_CONSTDEMAND=0` is hollow for the same
  reason. The `None` fix let the analysis reach the dispatch's demand.
  The real frontier is now the whole program: whether FA converges on
  2,094 functions, and how long each pass takes there (several minutes
  each, measured, against about 5 s before).

  Not settled by this: whether nominating a shared builtin contour such as
  `str.__add__` with 54 constants is the right shape for this demand. It
  partitions every string concatenation in the program to fold one name.
  It is still demand-driven (one violation, which the split answers),
  so it is not ruled out by ifa/146's test.

  **Whole program, uncapped (2026-12-12).** The run reaches the split at
  pass 52 as before (2,110 live functions), and then the reanalyze that
  follows does not end a pass in 67 minutes (11.3 GB; passes before the
  split take about 5 s). Sampled under gdb (interrupt every 2 minutes;
  `perf` is blocked and gdb cannot attach here): **4 of 4 samples are call
  matching**, `function_dispatch` -> `pattern_match` ->
  `Matcher::find_all_matches` -> `find_arg_matches`
  (`update_match_map`, `pattern_match_sym`), reached from
  `add_send_edges_pnode` both directly and through
  `add_prim_send_constraints`. That is
  [ifa/207](../ifa/issues/207-FA-call-matching-re-matches-a-whole-union-per-member.md)'s
  cost, with arguments holding ~200-type unions on the first pass over the
  newly live code. So the frontier is cost, not a wrong result: matching
  on near-top unions, before any demand has split the new code's
  contours.

  Measured with a new probe, `PYC_DBG_MATCHCOST=1` (`fa.cc`): it times
  every `function_dispatch` per call site and prints the costliest sites
  at each pass end, and a cumulative snapshot every 2 minutes inside a pass
  that does not end, with the EntrySet and CreationSet totals and the
  collector's count.

  | | before the split (pass 52) | the reanalyze after it |
  | --- | --- | --- |
  | dispatches | 38,227 | 4,531,339 |
  | time in dispatch | 0.13 s | 498 s (about 10 min, nearly all of the pass) |
  | call sites dispatched | 11,263 | 18,763 |
  | EntrySets | 2,924 | 6,563 |
  | CreationSets | 27,774 | 37,721 (42,782 ever made) |
  | collections | 1 | 97 |

  - **Volume, not slow matches.** About 0.11 ms per dispatch on average,
    but 120 times as many dispatches as a pass before the split. Argument
    unions on the costliest sites are 140 to 400 CreationSets wide and grew
    during the pass (the widest from 290 to 399 in 4 minutes).
  - **New CreationSets taper**: 1,630, 626, 241, 126 per 2 minutes. The
    growth is bounded; the dispatch rate (about 1 M per 2 minutes) is not
    falling.
  - **The collector is a large share**, unmeasured: about 20 full
    collections every 2 minutes on a 7 to 11 GB heap. The per-site times
    cluster at about 4.2 s on sites with as few as 16 calls, which is the
    signature of a collection charged to whichever dispatch allocated.
    `GC_get_full_gc_total_time` read 0 (timing is not on).
  - **The next pass (53) has the same profile**: 117 s of dispatch in a
    2-minute window, and CreationSet creation resumes (+999). In the
    uncapped run this pass did not end in 67 minutes.

  So each pass after the split costs on the order of 10 minutes or more.
  The analysis may converge, but not at a usable speed.

  **Where the dispatch time goes** (the probe also splits dispatches by
  path, counts full matches per call site, and turns on the collector's
  timing; two 2-minute windows after the split):

  | | window 1 | window 2 |
  | --- | --- | --- |
  | answered by 207's witness rule | 864,203 (0.3 s) | 1,008,221 (0.4 s) |
  | memo + standing path | 63,876 (4.3 s) | 185,894 (4.5 s) |
  | full matches | 151,043 (103.7 s, 0.69 ms each) | 59,984 (110.1 s, 1.8 ms each) |
  | full collections | 22 (78 s) | 23 (86 s) |

  - **The collector is most of it**: about 70% of the wall time in both
    windows, at about 3.5 s per full collection on a 7 to 11 GB heap. It
    already took 342 s, about a third, of the run before the split. The
    allocation that triggers it is in the full matches
    (`Matcher::update_match_map` growing `Vec`s, as in the first gdb
    sample).
  - **207's memo and witness rule work**: they answer 85 to 90% of the
    dispatches for under 5 s. The full matches that remain cost more as
    the unions widen: 0.003 ms each before the split, 0.69 ms, then 1.8 ms.
  - **Repeats are real**: per pass, 18 call sites ran more than 1,000 full
    matches (the most, 3,873) and 290 ran 101 to 1,000, as their unions
    grew.

  So the two costs are the collector, which is
  [ifa/209](../ifa/issues/209-compiler-memory-arenas-instead-of-the-collector.md)'s
  subject, and full matches repeated per call site on growing unions,
  which is 207's.

  **The collector, tried two ways (2026-12-12; numbers in
  [ifa/209](../ifa/issues/209-compiler-memory-arenas-instead-of-the-collector.md#parallel-marking-measured-on-shedskin-2026-12-12)).**
  `GC_FREE_SPACE_DIVISOR=1` changed nothing. Parallel marking had never
  been on: the installed `libgc` starts marker threads only on an explicit
  `GC_start_mark_threads()`, which pyc did not call. With it
  (`PYC_GC_PARALLEL=1`, an experiment gate in `pyc.cc`), the run reaches
  the split in half the time, the reanalyze pass's dispatch goes from 498
  to 202 s, and pass 53 gets about 2.5 times as far in the same wall time.

  **An FA crash past the old frontier.** That faster run got further into
  pass 53 than any before and aborted after 44 minutes, at 29,326 live
  call sites: `unique_AVar: Assertion 'es' failed`, from
  `make_period_closure` → `make_closure_var` → `make_AVar`. The
  bound-method closure's temporary (`pn->tvals[i]`) was made with the
  RECEIVER's Sym (`new Var(av->var->sym)`), not one of its own, so it
  inherited that Sym's nesting depth. The receiver is often a CreationSet
  member. Here it was a `func` three scopes deep, read by `node.func` at
  `infer.py:562` in `callfunc_targets` (depth 1) while `node`'s type was
  still a near-top union. `make_AVar` then looked the temporary up in
  `es->display[2]`, past the end of a one-entry display. Fixed in `fa.cc`:
  the temporary gets a fresh Sym at `es->fun`'s depth + 1, as `fill_tvals`
  and `vector_elems` already make theirs. A side effect: the temporary no
  longer borrows a user Sym's source position, so the numeric-coercion
  warning stops counting it as a widened expression. That is why
  `tests/numeric_unification.py.check` and `tests/builtins_batch.py.check`
  each lose one phantom expression (the one on line 38 was `main()`).

  **With the fix, the analysis runs on and does not finish in 6 hours.**
  One run, parallel marking on, stopped at 5 h when the next pass could
  not end inside the cap:

  | pass | ends at | call sites | dispatches | EntrySets | CreationSets | collector share | heap |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | 52 (before the split) | about 11 min | 11,263 | 38,227 | 2,924 | 27,774 | | |
  | the reanalyze | | 18,763 | 4.5 M | 6,563 | 37,721 | | |
  | 53 | 1 h 18 | 32,595 | 20.0 M | 7,356 | 43,605 | 46% | 14 GB |
  | 54 | 2 h 50 | 32,931 | 24.2 M | 7,390 | 43,695 | 69% | 29 GB |
  | 55 | about 5 h | 32,982 | 23.8 M | 7,392 | 43,717 | 76% | 38 GB |

  - **The contours are converging**: +34 and +2 EntrySets, +90 and +22
    CreationSets in the last two passes. One or two more passes would
    probably end FA. It is the cost of a pass, not divergence, that stops
    it.
  - **Each pass costs 1.5 to 2 hours, and the collector is most of it**,
    a growing share: 46%, 69%, 76%.
  - **The heap grows by about 10 GB a pass** although every pass
    re-derives its types from bottom. Collections are frequent, so this is
    LIVE data carried from pass to pass, not uncollected garbage. The first
    suspects are the per-send caches that survive a pass (`match_cache`
    and 207's dispatch memo), which 209 already names as the pointers from
    a longer tier into a shorter one.

  So the whole of shedskin is now blocked on compile speed and memory, not
  on a missing feature or a wrong result: 209's subject.

  **The growth was the match cache, holding ~160 copies of each Match
  (2026-12-13; method and numbers in
  [ifa/209](../ifa/issues/209-compiler-memory-arenas-instead-of-the-collector.md#what-the-live-heap-is-the-match-cache-2026-12-13)).**
  An exact census of the live heap at pass 53's end: 13.2 GB reachable, of
  which 7.3 GB was 47.8 M Matches stored in match-cache entries, 18,228
  distinct in a 2.95 M sample. Interning them, and dropping entries idle
  for 2 passes, leaves the analysis unchanged and gives:

  | pass | ends at | reachable heap | dispatch time | collector in the pass |
  | --- | --- | --- | --- | --- |
  | 53, before | 1 h 18 | 13.2 GB | 3,965 s | 1,446 collections to here, 2,546 s |
  | 53, after | | 6.3 GB | 2,345 s | 700 collections to here, 1,052 s |
  | 54, before | 2 h 50 | (29 GB heap) | | 69% of the pass |
  | 54, after | 1 h 48 | 7.4 GB | 2,314 s | 292 collections, 527 s |
  | 55, before | about 5 h | (38 GB heap) | | 76% of the pass |
  | 55, after | 2 h 34 | 8.9 GB | 2,493 s | 293 collections, 599 s |
  | 56, after | not reached in 4 h 13 | 18.8 GB peak RSS | 5,658 s at 17.5 M of ~24 M dispatches | |

  (The "before" times are the earlier run's; the two runs' loads differ.)

  Contours are identical to the earlier run pass for pass (pass 55:
  7,392 EntrySets, 43,717 CreationSets). Pass 55 ended with an `extend`
  and no reanalyze, +2 EntrySets and +22 CreationSets, and the run went
  further than any before: into pass 56, stopped at a 2-hour limit (4 h 13
  in all). Pass 56 was the slowest yet. Its extend raised the CreationSet
  registry from 49.6 K to 57.7 K, the widest receiver unions went from
  about 300 to 379, and its last 0.5 M dispatches took 616 s.

  **Now the cost is full matches, and the cache misses after the split.**
  Pass 54 spent 2,296 of its 2,314 dispatch seconds in 1.2 M full matches.
  It made 550 K new cache entries and hit 176 K: after the split, a pass
  does not repeat the previous pass's type states, because the contours are
  still moving (+34 EntrySets) and new canonical ATypes keep appearing
  (291 K → 340 K). That is [ifa/207](../ifa/issues/207-FA-call-matching-re-matches-a-whole-union-per-member.md)'s
  subject: matching on 300-wide receiver unions, mostly at `__deepcopy__`
  sites.

  **After incremental matching (2026-12-14, tree `70f9699d`): the growth
  does not converge, and matching is no longer the cost.** The port
  unedited (no scratch stubs: `ast.unparse` and `frozenset` exist),
  `pyc phase1.py` with `PYC_GC_PARALLEL=1 PYC_DBG_PASSCONT=1
  PYC_DBG_MATCHCOST=1 PYC_DBG_VIOLLOC=1000`, under `ulimit -v` 26 GB on a
  29 GB machine. It ended pass 54 at about 70 minutes (1 h 48 before) and
  died in pass 55 with `bad_alloc` at a 24 GB heap.

  | pass | EntrySets | CreationSets | `type_dup_ess` | violations |
  | --- | --- | --- | --- | --- |
  | 51 (before the split) | 2,924 | 27,774 | 400 | about 1.3 K |
  | 52, end | 7,392 | 43,717 | 1,570 | 36.5 K |
  | 53 | 10,048 | 51,442 | 2,493 | 38.9 K |
  | 54 | 13,399 | 56,766 | 3,956 | 38.8 K |

  - **The splits do not answer the demands.** The violations hold at about
    38.8 K while the analysis adds about 3,000 EntrySets a pass.
  - **The new EntrySets are mostly type duplicates.** `type_dup_ess` (an
    EntrySet whose types equal a sibling's) roughly doubles each pass: 1,463
    of pass 54's 3,351 new EntrySets. These are means splits (`PYC_ESBLOCK`)
    whose CreationSet partition never follows.
  - **The largest violation group is NOTYPE in synthesized
    `__deepcopy__`s**, on values with an empty type. The top sites are the
    `dict` (1,848), `set` (1,290), `__pyc_file__`, `__pyc_binfile__` and
    `frozenset` methods (a synthesized method takes its class's line in
    `__pyc__.py`), plus SEND_ARGUMENT at the same sites. The deepcopy is
    the program's: `graph.py:696`, `:1479`, `:2262` and `:2730` deep-copy
    AST nodes. An empty type there is a contour minted on transient types
    ([ifa/170](../ifa/issues/170-FA-contours-minted-on-transient-types-are-never-remerged.md)).
  - **Receivers are near-top at unrelated sites**, about 380 types:
    `cpp.py` `name_str` `.ident`, `logging.py:265` `.spec`, `infer.py:1548`
    `.thing`. `pyc_lib/ast.py` has about 120 node classes, so this is more
    than "every AST node": it points to one start-merged container
    CreationSet feeding the whole program, whose demand is observed
    downstream in `__deepcopy__` and not backtracked to it (the ifa/152
    shape). Not yet located.
  - **Cost:** pass 54 spent 94 s in dispatch (18 M calls) and 339 s in the
    collector. The costliest site is `list.__deepcopy__`'s
    `self[k].__deepcopy__()` (291 K full matches, 384 wide).

  **The merge, located (same day, `IFA_DBG_ELEMCONF IFA_DBG_CSDEFSPLIT`).**
  The 380 in `width` counts CreationSets, not classes:

  - **One union, everywhere.** 191 of the 201 element confluences are one
    130-class set: the AST nodes plus `int64`, `str`, `bytes`, `float64`,
    `bool`, `None`, `list`, `tuple`, `set`, `frozenset`, `Logger`,
    `RootLogger`, `StreamHandler`, `Path`, `_Piece`, and shedskin's `CNode`,
    `Variable`, `Function`, `Class`, `StaticClass` and `Module`.
  - **It is born at pass 52**, the first pass over the 680 newly live
    functions. Before it, no CreationSet split decision involves an
    AST-holding element. At pass 52, 60 do, every one of them with `Logger`
    in the element.
  - **The confluence is `cs=24658`**, the start-merged `list` CreationSet
    holding 530 creation points of the new code. Route 4 builds its key on
    38 assign sets and finds only 15 groups. A pass later it still holds
    404 creation points. **Bit 0 of the signature is set on every
    creation point**, so all 530 lists reach one assign set. The group
    that reaches only that set becomes `cs=49361`, and that CreationSet
    carries the 130-class union.
  - **Downstream, the demand cannot act.** It is added on single-creation-
    point CreationSets inside shared builtin contours (`__add__`,
    `__pyc_getslice__`, `__pyc_star_args__`, `__pyc_fmtconv__`) and
    declined there, or backtracked. Meanwhile, EntrySets that the types do
    not distinguish accumulate.

  Next: name assign set 0. If it is an element write inside a shared
  builtin EntrySet whose `self` is the merged CreationSet, the split is
  circular. The CreationSet cannot partition, because that EntrySet unites
  its creation points. The EntrySet cannot split, because the CreationSet
  is one type. `IFA_DBG_CSFLOW` now prints each set's target sites.

  **Set 0, named (same day, `IFA_PASS_LIMIT=51 IFA_DBG_CSFLOW=1`, 17 min).**
  The CSFLOW report is taken at FA's end, after pass 52's partition had
  moved some creation points out. At that point `cs=24658` held 205 defs on
  32 sets.

  - **Set 0 is not one place. It is the union itself.** Route 4 keys a
    set on the type written. Set 0's key is the whole 130-class element,
    and it has 124 targets: the `self` of `list.append` EntrySets
    (`04_sequence.py`'s `append`), list `__setitem__`, and
    `set.__pyc_rehash__`'s `idx`.
  - **Its path reaches every creation point.** The backward walk from
    those targets covers 10,240 nodes and all 145 creation points.
    125 of them are confused (on two or more sets) and 20 unconfused.
  - **The other 31 sets are precise**: `{Variable}`, `{Module}`, `{CNode}`,
    `{int64}`, `{str}`, `{set}`, and so on. Their writes say what they
    hold. But every creation point also sits on set 0, so these bits never
    separate them.

  The mechanism: an element read out of the merged CreationSet holds the
  union, and an `append` of it into another list of the same CreationSet
  writes the union back. That is one more assign set of "type = the
  union", reachable from everything. The merge has become part of the key
  meant to undo it, so re-deriving each pass (ifa/170) cannot take it
  back. `dict`'s own source records the same feedback for its
  `_keys`/`_vals`/`_index` lists: "every list reaches every field, and the
  partition that keeps them apart finds one group".

  **The seed (same day, `IFA_PASS_LIMIT=51 IFA_DBG_CSVARS=24658`; the probe
  now takes a CreationSet id as well as a sym name).** The dump fires at
  each pass end:

  | | creation points | element |
  | --- | --- | --- |
  | end of pass 51 | 19 | empty: nothing written |
  | end of pass 52 | 205 | the 211-CreationSet, 130-class union |

  - **The seed is empty lists made in its 19 creation points**, almost all
    in `__init__`s (`es=14`, `15`, `60`, `391`, `1395`), plus `getopt`'s and
    a few in `ifa`, `iterative_dataflow_analysis` and `smart_lookup_var`.
    The code that fills them goes live only at pass 52. With no content, no
    demand separates them, so start-merging them is correct.
  - **The union forms within one pass.** At pass 52, 680 functions go live
    at once and fill those fields with `Variable`, `Module`, `CNode`, AST
    nodes, `int`, `str` and so on, all into the one CreationSet. Every read
    of a field then sees the union. Every `append` or `+` of what was read
    writes it into the lists the same code creates, and those join the same
    CreationSet. Of 169 element writers, 127 write the whole union. Splits
    are decided only at the end of a pass, so the merge is complete before
    any split can act.
  - **The CreationSet contains itself** (`list#24658` is in its own
    element): lists of lists from this code share it, so an element read at
    any depth gives the same union.
  - **Precise writers exist but are outnumbered**: `es=3602` writes
    `{Variable}`, `es=3223` the operator nodes, `es=5335` the `Match*` nodes,
    and `es=3210` the expression nodes. These are CSFLOW's 31 precise sets.
    The union-carrying writes link every creation point to set 0.

  So no merge outside this CreationSet joins these lists: the merge is the
  CreationSet's own content flowing back into it. That supports the
  direction below.

  A direction, not tried: build Route 4's key without a set whose type is
  the CreationSet's own element union, that is, a value that came back out
  of this same contour and so carries no information for partitioning it.
  It has to be measured against the `PYC_CSKEYSETS` warning in `fa.cc`
  (removing a key that looked uninformative cost +129 CreationSets), with a
  corpus check sweep.

  **A diagnostic bug found on the way, fixed.** `classes_are_related`
  (`fa.cc`) called a set RELATED when any ONE PAIR shared a user
  ancestor. The 130-class set qualified because `Add` and `Sub` share
  `ast.operator`. It now intersects user ancestors over every class, like
  the hoist's `union_shares_user_ancestor`. It feeds only the ELEMCONF
  report and the dispatch census. The hoist itself always had the correct
  test, so no analysis decision changes.

The probe ran on a scratch copy of the port with two stubs, neither in
the patch: `ast.unparse` (one `logger.debug` call in `infer.py`;
`pyc_lib/ast.py` has no unparser) replaced by `ast.dump`, and
`frozenset(` replaced by `set(` before `frozenset` existed.

**Step 5 (optional): no CPython at run time.** pyc's own parser
(`python.g`) emits the same serialization behind a primitive; the reader is
unchanged.

The "Next steps" table in
[the issue index](README.md#next-steps-compiling-shedskin-and-the-library-set-under---strict)
row 5 is this plan.
