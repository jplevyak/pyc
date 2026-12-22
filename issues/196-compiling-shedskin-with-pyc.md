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

- 2026-12-15, **why the surge outruns every split, and five levers that
  do not stop it.** Tree `0e53eb84` plus diagnostic probes (uncommitted);
  `pyc phase1.py` under `ulimit -v` 22 GB, `PYC_GC_PARALLEL=1`. A run now
  reaches pass 52 in about 7 minutes, so each probe below is cheap.

  **The cascade at the surge** (`PYC_DBG_STAGEDELTA PYC_DBG_CASCADE`):

  | pass | stage that acts | effect |
  | --- | --- | --- |
  | 46-49 | Route 4 | +1-2 EntrySets a pass |
  | 50 | none (`idle=1`); CONST_DEMAND then acts | `str.__add__` etc. get constant positions |
  | 51 | TYPE_CONFL | +245 EntrySets, live functions 1,414 -> 2,110 next pass |
  | 52 | TYPE_CONFL, then Route 4 | +3,447 EntrySets (29,462 confluences); Route 4 splits `cs=24658` into 15 groups |
  | 53 | TYPE_CONFL | +3,856 EntrySets |
  | 54 | | out of memory |

  CONST_DEMAND waits behind the whole cascade (ifa/151 made it the last
  rung), so the visitor's computed-name dispatch, and with it half the
  program, stays unreachable for 50 passes. `IFA_DBG_CONSTDEMAND=2` now
  prints each seed violation (`[constdemand-viol]`); `PYC_DBG_NEWFUNS`
  prints the frontier edges of newly live code (`cpp.py:195-261`,
  `ast_utils.py:168-170`).

  **At pass 51 the analysis is healthy** (`PYC_DBG_ELEMWIDE=51`, new). The
  widest element of any CreationSet is 34: AST expression, statement,
  pattern and comparison-operator lists, every one hoisted (related classes)
  and representable. The 60-type element earlier read as carried over into
  pass 52 is growth WITHIN pass 52 (types reset each pass).

  **Where the union forms** (`PYC_DBG_MIXFIRST=52`, new: the first AVars
  whose type stops being a hoisted union, with the writer that broke it).
  The first unrelated type is a `str`, written by `list.__setitem__`
  (es5828) into `cs=37773`, a 12-class AST list, read back by
  `list.__getitem__` and by `get_docstring` (`pyc_lib/ast.py:4051`).
  `PYC_DBG_CSJOIN=37773,51` (new) lists that CreationSet's creation points:
  all six are ONE site, `list.__add__`'s `_CG_list_add` result
  (`__pyc__.py:2281`), in `es=401` and its type-split children (routes
  `cs_map` and `split_parent`). So `cs=37773` is the result of every list
  `+` in the program. Through pass 51 every concatenation joined AST lists;
  at pass 52 a newly live caller concatenates str lists, binds into an
  existing `__add__` contour, and its result reaches every reader of every
  AST-list concatenation inside the same pass. From there it spreads through
  `append`, `__add__`, `__setitem__`, `__hash__`, `__eq__`, `__bool__` and
  `__len__` to about 290 types (`PYC_DBG_WIDEFIRST`, new, gives the order).
  The merge is the ES side as much as the CS side: the newcomer is bound
  into a contour that already carries a creation point mapped to a
  demand-specialized CreationSet. Not yet established: which call site is
  the str-list concatenation.

  **Ruled out, each measured (all flags deleted after measuring):**
  - Letting the single-creation-point rungs (climb, ifa/156) run while
    TYPE_CONFL acts, for an irrepresentable element: they fired 322 times,
    +19 EntrySets, the same surge four passes later.
  - **Deep copy as the source.** A static origin probe
    (`PYC_DBG_WIDEORIGIN`, new: wide AVars none of whose sources is wide)
    pointed at the synthesized `__deepcopy__`s, but a dispatch result over a
    wide receiver always passes that test. Two small programs (a tree of
    tuple-holding records; an AST-shaped hierarchy deep-copied whole, by
    subtree and through a side record) converge with nothing wider than 4.
  - **Route 4 before TYPE_CONFL** (`PYC_CSFIRST`; TYPE_CONFL skipped in a
    pass where Route 4 split for an irrepresentable element): first idle
    pass moves to 87; then eight passes of Route 4 (27, 2, 13, 7, 7, 3, 1,
    2 partitions) with EntrySets flat, after which Route 4 has nothing to
    name and 24,839 confluences remain (85%): +2,963 EntrySets, out of
    memory at pass 98.
  - **The same with `PYC_CSKEYFEEDBACK=1`**: never idle in 102 passes, so
    the code generator is never reached; Route 4 peels one creation point
    per two passes off one list CreationSet (`cs=38526`, 20 -> 17 -> ...),
    violations 500-750, `fail: program does not type` at the pass limit.
  - **A neutral root CreationSet** (`PYC_CSNEUTRALROOT`: Route 4's
    partition of an unsplit CreationSet gives every group a new contour, so
    newly seen creation points do not join the first def's group): the same
    surge at pass 58 (28,391 confluences, +3,328 EntrySets), out of memory
    at pass 60. Consistent with the CSJOIN result: the newcomers are not new
    creation points but new callers of an existing one.

  **The callers, named** (`PYC_DBG_ESEDGES=401,52`, new: every in-edge of
  every EntrySet of a function, with each argument's element types). At the
  end of pass 52 nearly every list's element is already the 211-type union,
  so the dump shows contours, not the order. `list.__add__`'s result
  creation point maps to `cs=37773` in `es=401` (61 callers, most newly
  live: `module_cpp` at `cpp.py:684-701`, `extmod.py:41`), in `es=2108`
  (`pathlib.with_suffix`, `pyc_lib/pathlib.py:203`,
  `self._tail[:-1] + [name]`) and in `es=2112` (`os.path.relpath`,
  `rel_list = [pardir] * n + path_list[i:]`). Path-string lists and AST-node
  lists share one data contour because every list `+` makes its result at
  one site. A merge pyc invents, harmless while only one kind of caller is
  live, and complete within the one pass in which both kinds arrive.

  Next: decide what should keep two unrelated callers' results of one
  builtin creation site apart before they meet. The demand exists only
  after the merge (the irrepresentable element), and every split acts a
  pass later, so as measured above no existing stage can get ahead of it.

- 2026-12-17, **the surge with bound sites and the site-scoped constant
  demand, and what the split order does to it.** Uncommitted tree:
  `PYC_BOUNDSITE=1` ([ifa/221](../ifa/issues/221-FA-an-immediately-called-bound-method-mints-a-closure-creation-set.md)),
  `PYC_CONSTSITE=1` ([ifa/223](../ifa/issues/223-FA-a-constant-demand-on-a-shared-callee-splits-every-caller.md)),
  `IFA_NONIMPROVE_LIMIT=200`, `ulimit -v` 22 GB. Two fixes on the way, both
  pre-existing at HEAD: `object.__init__` (a `Base.__init__(self)` call
  when no class in the MRO defines one, `graph.py:181`;
  `tests/base_init_without_init.py`), and `logging.LogRecord`'s
  `args[0]` dict check, rewritten so a non-tuple `args` types.

  **The visitor now folds.** CONST_DEMAND acts at pass 54 (22 violations),
  TYPE_CONFL mints 41 contours at pass 55 (`str.__add__` for the visitor's
  one site, int `__eq__` 32, `__rshift__` 6, `__and__`, `__pyc_to_bool__`),
  and at pass 56 `getattr(self, "visit_" + name)` resolves: about 1,500
  functions of the code generator are reached for the first time.

  **The same surge as 2026-12-15, located by order.** On that pass's first
  flow violations go 22 -> 17,002, mostly BOXING, with every shedskin line
  holding `{bool, int, str, None, float, bytes, list, set, RootLogger,
  _EllipsisType, ...}` (`PYC_DBG_WIDEUNION`, new: 4,291 lines).
  `PYC_DBG_WIDEFIRST=3,56,2` (extended: a minimum count of scalar types, and
  each AVar's sources) names the first value to form the mix: a
  `list.__getitem__` reading the element of `cs=24601`, the start-merged
  list CreationSet, which already holds 14 types. The newly reached list
  creation points join it, as start-merged identity intends until a demand
  splits it. Two earlier readings were wrong leads and are recorded as such
  in [226](226-a-constants-value-over-the-whole-ast-walk.md): `_docstring`
  (a workaround there changed nothing and was reverted) and the visitor's
  `node`, both downstream.

  **The frontend's repair rounds turn the surge into the OOM**
  (`PYC_DBG_HEAPLIVE=1`):

  | end of | live heap | violations | match-cache entries / matches |
  | --- | --- | --- | --- |
  | pass 55 | 1.8 GB | 22 | 22.5 k / 23 k |
  | pass 56, first flow | 4.8 GB | 17,002 | 173 k / 573 k |
  | repair round 2 | 8.0 GB | 38,914 | 789 k / 43 M |
  | repair round 3 | 11.3 GB | 40,236 | 1.48 M / 101 M |

  `PYC_PROMOTE_FIRST=2` runs structural repair before splitting, so two
  rounds react to the surge's violations (flipping the dispatch-arity
  epoch) before any split stage runs. Each match-cache entry then carries
  about 70 matches (15,000 distinct in a sample of 6.5 M). The counted
  structures hold about 4 GB of 11.3; the rest is uncounted. TYPE_CONFL
  then splits 28,509 confluences into 3,162 EntrySets and the heap runs
  out. With `PYC_CSFIRST=56` alone, Route 4 does take the demand
  (`cs=24601`, 556 creation points, 16 groups by write signature) but the
  heap runs out inside that same stage.

  **Splitting first from the surge pass avoids the OOM but does not
  converge.** `PYC_PROMOTE_FIRST=2,56 PYC_CSFIRST=56` (both temporary
  from-pass forms): passes 1-55 unchanged; at pass 56 Route 4 partitions 86
  CreationSets (25 for an irrepresentable element) on the first flow's
  17,002 violations, at 2.1 GB live. Violations 15,469 at pass 57, about
  14,000 at pass 70, 2,500-5,900 at passes 99-102; live heap 4.7-7.2 GB;
  TYPE_CONFL rounds of 800-1,300 EntrySets every three or four passes. The
  pass cap ends it in about 34 minutes: `fail: program does not type`, 1,503
  errors across `infer.py`, `cpp.py`, `graph.py`, `python.py` and
  `typestr.py`, most "expression has no type"; the visitor `getattr` error
  is gone. So the order decides whether the surge is affordable, and the
  list CreationSet is not the whole confluence: its partition takes 17,002
  only to 15,469. Next: the confluences behind those 15,469.

  The pass-57 census (`PYC_DBG_WIDEFIRST=3,57,2`, `PYC_DBG_VIOLCENSUS=58`)
  shows why: after the partition no list CreationSet's element mixes
  scalars by itself. The mix forms at shared library EntrySets
  (`list.__getitem__`, `__setitem__`, `__contains__`, `__eq__`) whose
  receiver holds two to four of the newly partitioned CreationSets, each
  contributing one scalar type, plus `Constant._docstring` over several
  Constant CreationSets. That is TYPE_CONFL's work, and with Route 4 first
  on every pass it ran only every three or four passes.

  **Route 4 first on the surge pass only** (`PYC_CSFIRST=56,56`, now a pass
  range; `PYC_PROMOTE_FIRST=2,56`; `IFA_PASS_LIMIT=200`): the default
  cascade from pass 57. Violations 15,469 (57) -> 5,891 (66) -> about
  2,200 (78) -> 1,385 (126), with spikes back to 8,198 and 7,604, then
  **1,477-1,485 flat from pass 148 to the cap at 200**, TYPE_CONFL and
  Route 4 alternating at 0-17 contours a pass. RSS stayed under 15 GB; about
  43 minutes. `fail: program does not type` with 457 errors (from 1,503),
  most "expression has no type" in `cpp.py`, `typestr.py`, `infer.py` and
  `graph.py`; among the specific ones an `int`/`float` mix in `utils.py`'s
  progress bar, `unresolved member 'ident' of class 'Class'`, `__add__`
  unresolved, and three `ast_utils.py` computed-name `getattr`s. So the
  surge is affordable when Route 4 acts on it once, before the repair
  rounds, and the plateau that is left is a stall: the two highest stages
  churn and the lower ones (VIOLATION, CONST_DEMAND) never run.

  **The plateau, located** (`PYC_DBG_VIOLCENSUS=150`, `PYC_DBG_ESDELTA=148`):
  the 1,477 are 768 NOTYPE, 551 SEND_ARGUMENT, 127 MEMBER, 19 BOXING, all
  in shedskin's own code: `Class.__init__` reading
  `self.gx.class_def_order` untyped (`python.py:172-173`, its contours
  reached with two `GlobalInfo` CreationSets and four `ModuleVisitor`
  ones), `ModuleVisitor.visit_ClassDef`/`visit_Module` (`graph.py:2379,
  2524, 673`), and the visitor `getattr` whose `node` is `{None, Name}`
  (`ast_utils.py:165-166`). TYPE_CONFL's 1-17 contours a pass in those
  passes are all in builtin library functions (`__eq__`, `__getitem__`,
  `append`, `__setitem__`, `__pyc_rehash__`, `add`, `__hash__`), none in a
  function that holds a violation.

  **Ungating the lower stages makes it worse** (`PYC_VIOLUNGATED=148`, a
  new temporary flag, with `PYC_CONSTUNGATED=148`): VIOLATION splits 0-48
  contours a pass and CONST_DEMAND mostly finds nothing; violations
  1,477 -> 4,435 (pass 151) -> 5,000-5,350 (passes 154-169), and the RSS
  guard stopped it at 16.1 GB at pass 169. So the plateau is not only
  starvation: the lower stages cannot resolve these violations either. Next:
  why the program's one `GlobalInfo` has two CreationSets, on a small
  repro.

  Neither from-pass form is a design; the pass number stands in for "the
  pass on which new code is reached". The question they leave is the one
  2026-12-15 ended on: what keeps unrelated callers of one creation site
  apart before they meet, now with the measurement that the repair rounds,
  not the splits, spend the heap.

- **The code-generator surge was dead code (2026-12-17).** The second
  `GlobalInfo` CreationSet came from `configure`'s second caller,
  `translate`'s restart (`driver.py:247`). `phase1.py` never calls
  `translate()`; it was reached through `driver.py`'s
  `if __name__ == "__main__": main()`, which pyc did not fold in an imported
  module: constant str equality is never folded
  ([ifa/224](../ifa/issues/224-FA-equality-of-two-constant-strings-is-never-folded.md)).
  A frontend workaround (filed in 224, to be removed by it) folds a
  `__name__` comparison with a str literal and, as an `if`/`elif` test,
  emits only the live branch; the fold alone left `main()` reachable.
  (Corrected 2026-12-22: the analysis does prune a constant-false branch,
  but the frontend passed the constant through the shared
  `bool.__pyc_to_bool__`, which lost it. Fixed, and the branch half of the
  workaround is deleted; see ifa/224.)
  `tests/module_name_main_guard.py`.

  With it (`PYC_BOUNDSITE=1 PYC_CONSTSITE=1`, `IFA_NONIMPROVE_LIMIT=200`):
  violations reach 3 at pass 22 and stay there to pass 31. At pass 31 the
  frontend reanalyze reaches 534 functions, the `graph.py` visitors and
  the `python.py` / `infer.py` classes, code `pre_analyze()` runs.
  Violations 3 -> 14,906, then 3,600-12,800 for 25 passes; the RSS guard
  stopped it at pass 56. This is the surge that has to be fixed.

  **Census at pass 32** (`PYC_DBG_WIDEUNION=32`): 3,575 groups. The widest
  are the synthesized `__deepcopy__` of every `pyc_lib/ast.py` node class,
  holding `{int, bool, str, nil, set, tuple, Logger, CNode, ...}`, with
  CreationSets minted at pass 31. `graph.py` deep-copies AST nodes
  (lines 696, 1479, 2262, 2730). The suspect is the value-type fallback
  `__deepcopy__` in `__pyc__/00_runtime.py`, one contour returning a copy
  of its receiver for every type that reaches it, the ifa/222 shape.
  Next: that contour's in-edges at pass 32.

  **The in-edges** (`PYC_DBG_ESEDGES=__deepcopy__@__pyc__,32`; builtin
  functions report their file as `__pyc__.py`). The value-type fallback
  splits by type as it should (int / str+bytes / bool contours). The
  confluence is `list.__deepcopy__` (`__pyc__/04_sequence.py:605`): ONE
  contour (es3634, unsplit, 251 in-edges) serves the list fields of every
  class deep-copied — AST nodes, `driver.Options`, `re`'s classes,
  `python.py`'s, `infer.CNode`. Its receivers are `list#29721` and
  `list#31736`, both with a 272-type element union, and `list#31736` is the
  list that contour itself creates (`r = []`). So the clone list that the
  shared contour mints is fed back in as a receiver when a clone is copied
  again, and every class's `__deepcopy__` is reached through its element
  dispatch (`self[k].__deepcopy__()`, the largest caller of the fallback).
  The ifa/222 shape on a list: a shared contour whose result is built from
  its receiver. Not yet known: whether `list#29721` was already wide before
  pass 31, or is widened by this loop.

  **Per round at pass 31** (`PYC_DBG_ESEDGES=...,31`): `list.__deepcopy__`
  is not reached in the first round. At the end of the second it is, and
  its `r = []` creation point is in **`cs24601`**, the start-merged list
  CreationSet every list in the program joins. Its receivers there are
  already wide: 114 of the in-edges pass `cs24601` with a 215-type element,
  and five other list CreationSets carry the same 215. So the deep copy's
  result list and every list it copies are one contour: copying an element
  appends its copy to the CreationSet the element came from. That is the
  self-feeding `cs24601` of 2026-12-16 again, now with its feeder named.
  Whether `cs24601` was narrow at the end of pass 30 is not yet measured;
  the 3 violations there suggest so.

  **Measured (`PYC_DBG_CSWIDTH=24601,29721`, per flow).** Through passes
  22-30 `cs24601` has 31 creation points in 7 functions and an EMPTY
  element. In the first reanalyze flow of pass 31, before
  `list.__deepcopy__` is reached, 478 creation points join it (509 in 90
  functions; the most are `python.py:266` and `:145` `__init__`s, 25 and
  22) and its element goes 0 -> 156 types in that one flow. The second
  flow, where the deep copy is reached, takes it to 215, and
  `list#29721` (`ast.py:3550`, one creation point) from 33 to 215. So the
  deep copy amplifies; the flood is the new code's list allocations
  joining the start-merged CreationSet, as designed, faster than the
  splits drain it. Pass 0 did the same at smaller scale (251 creation
  points, 109 types, 5,407 violations) and the splits took it to 3 by
  pass 22.

  **Passes 31-45: the union moves, it does not drain**
  (`PYC_DBG_CSWIDTH`, its `CSIRREP` total, `IFA_DBG_CSDEFSPLIT`). Route 4
  empties `cs24601` by pass 32 (509 -> 61 creation points, element 17,
  then 0 most passes). But the CreationSets with an irrepresentable element
  stay at 50-58 holding 320-340 creation points from pass 39 on, and the
  widest grows 272 -> 283 types (`cs25421`, then `cs31951`). At pass 45,
  17 of the 19 demand-added lists carry the same 280-type element: every
  `pyc_lib/ast.py` node class plus `str`, `None` and `int64#30664` (an int
  the value-type `__deepcopy__` fallback creates). Most have ONE creation
  point (in `sorted`, `visit_Module`, `__pyc_getslice__`, `__pyc_tolist__`,
  `__init__`s), so route 4 declines them ("single creation point") and the
  owner backtrack (`[csowner]`) finds no owner or a one-group set. The
  union is copied list to list (slices, `sorted`, `tolist`), not made in
  each. A small deepcopy repro (a `list[str]` field and a `list[Leaf]`
  field, copied twice) compiles and matches CPython, so the shared
  `list.__deepcopy__` contour alone does not merge them. Where `str` and
  `None` first enter a list of AST nodes is the open question.

  **`PYC_DBG_MIXFIRST=31`** (where a union of related classes first takes an
  unrelated type). Pass 31's 40 reports are all the `self` of shared
  `object` methods (`__eq__`, `__str__`, `__bool__`, `__lt__`) gaining
  `Logger`, `Variable`, `For`: dispatch receivers of inherited methods,
  legitimately polymorphic, so noise for this question. Pass 32's (after
  route 4's first partition) are the lead: a list element `{int64, Pass,
  alias}` (`av=152810`, a CreationSet element) flows through
  `list.__getitem__` / `__next__` into `graph.py:660-662` and `721-753`,
  `for child in node.body` and `for n in node.body`, adding `int64` to the
  14-class statement union of `Module.body`. So a list of `int` shares a
  CreationSet with statement and `alias` lists after route 4's pass-31
  partition. Next: which CreationSet that element belongs to, and which
  route-4 group put an int list with them.

  **It is `cs25335`, and route 4 is not at fault.** That list CreationSet
  is older than pass 31: route 4 split it at passes 0-1 and left 5 creation
  points, which it then declined every pass to 30 ("confluence only, no
  demand"; earlier "1 group: every creation point on the same assign
  sets"). Its element `{int64, Pass, alias}` was a latent merge nothing
  read in a way that failed. At pass 31 it takes 7 new creation points
  (12, two groups), the new `graph.py` code iterates it as `Module.body`,
  that is a demand, and at pass 32 route 4 splits it five ways. So this
  lead is the design working: a merge kept until demanded, then split.
  It does not explain why, from pass 39 on, 50-58 single-creation-point
  lists keep a 280-type element.
- **Who writes the stuck lists, at pass 45 (`PYC_DBG_CSWRITERS=45`).**
  The three widest irrepresentable list CreationSets (88 in all, widest
  292 types) are not program lists. They are the STORAGE lists inside sets
  and dicts: `cs36849` is the `_items` list made in `set.__init__`,
  `cs42592` the one made for `self.constraints = set()` at `python.py:297`,
  and `cs38290` (13 creation points) the storage lists of
  `ModuleVisitor.__init__`'s dicts (`graph.py:184-201`). Every write
  into them comes from `list.__setitem__` and `list.append` contours, and
  `cs36849` and `cs42592` have the SAME 34 writer contours. So each writer
  contour's `self` is a union of many storage lists, and each one writes
  what it is given (one `__setitem__` contour per class: `Variable`,
  `Function`, `tuple`; and `append` contours carrying the 289-292-type
  union) into all of them. The confluence is therefore the `self` of the
  list method contours, one level above the lists. The next question is
  which AVar holds the union of storage lists that becomes that `self`:
  the `_items` field of a merged set/dict CreationSet, or a shared helper
  that takes the storage list as a value.
- **It is ifa/222's mechanism (`PYC_DBG_ESEDGES=8944+7629,45`, receiver
  walked back three steps).** The `append` contour es7629 has ONE in-edge,
  from `set.add` (es7312) at `self._items = self._items.append(item)`, and
  its receiver is `self._items`: a set CreationSet's `_items` field that
  already holds BOTH lists (#36849, #42592). That field's writers are the
  `set.add` contours themselves (es6042, es4088, es8372, ...), each
  writing back `append`'s return, which is its receiver. So the union of
  storage lists is the self-supporting cycle of
  [ifa/222](../ifa/issues/222-FA-a-union-sustained-by-a-shared-contour-that-returns-its-receiver.md)
  (there `dict.__setitem__`/`_vals`, here `set.add`/`_items`): once two
  lists meet in one `append` contour, its return writes both back into
  every field it came from, and every later `append` into either list
  writes into both. The `__setitem__` contour es8944 is reached from
  `append` (es8733) and its receiver is `append`'s own `tmp`, so it is the
  same cycle seen from inside. Not yet known: which set CreationSet's
  field it is, and where the second list first enters it. A two-set
  program (two sets with different element classes, both copied through
  `set.copy`) compiles and matches CPython, so the merge needs a path the
  simple case lacks.
- **ifa/222's fix, first shedskin measurement (2026-12-18, to pass 46).**
  `split_self_supported_receiver` (ifa/222) drains the pre-reanalyze
  phase completely: irrepresentable CreationSets reach 0 by pass 20 (3
  violations from pass 23). The pass-31 reanalyze surge now comes at pass
  37, with the same flood (`cs24601` 156 then 215 types). After it,
  violations stay at 7,500-15,000 and 69 irrepresentable lists remain at
  pass 45 (widest 278), no better than without it, and the run took 44
  minutes against 25. That version re-split the same contour once per
  demanded CreationSet within a pass (es2040 and es2041: 289 of 548
  splits), because edges move only on the next pass. It now splits a
  contour at most once per pass; that version passes `make test` and the
  LLVM suite (674 passed). **With the guard (same day, to pass 46, about
  38 minutes)** the repeats are gone (no contour split more than 6 times
  in the run, 345 splits in all), and the result is otherwise the same:
  identical through pass 37, then 142-146 irrepresentable lists at
  passes 41-42 falling to 72 at pass 45 (widest 274), violations
  14,500 falling to 8,500-8,900. So ifa/222's cycle was real here but is
  not what keeps the post-reanalyze state from draining.
- **Run on past pass 46 (2026-12-18, RSS kill at pass 50, about 90
  minutes).** It does not drain. Irrepresentable lists go 88, 51, then
  118 at pass 48, where a second reanalyze brings violations from 1,565
  back to 13,366 (widest 367), then 23 at pass 49 with 3,164 violations
  when the heap reaches 15.7 GB. At pass 45 the three widest are still
  set storage lists (`PYC_DBG_CSWRITERS=45`): `cs37280` is the `_items`
  list made in `set.__init__` (es795); `cs37289` has four creation points,
  all at `python.py:297` (`self.constraints = set()`, four `Function`
  contours); and `cs32216` has two, `cpp_keywords = {line.strip() ...}` at
  `config.py:57` and `resolving = set()` in `os.path.realpath`, both sets
  of `str` only, yet the list holds 274 types. Their writers are again
  `list.append` contours carrying the whole union and one
  `list.__setitem__` contour per class. So unrelated sets still share
  storage-list contours, through a path other than ifa/222's `append`
  return. Candidates: the `set.add` contour, which also returns `self`
  (the same cycle one level up, on the set CreationSets), or
  `set.__init__`'s one contour (es795) minting one `_items` list for every
  set that reaches it.
- **It is the second: one set CreationSet, not a merged receiver
  (`PYC_DBG_ESEDGES=8218+795,45`).** `set.__init__`'s contour es795 has
  ONE in-edge, from the set class's synthesized `__new__` (es791), and its
  `self` is one set, `set#35485`; `cs37280` is that set's `_items`. The
  `append` contour es8218 now has a single receiver, `list#37280` (w=1),
  and one item type (`tuple#40202`); its 274-wide write is
  `merge_in(self, self)`, the list's element flowing into itself. So the
  `append` cycle is gone here, as ifa/222's fix intends, and what is left
  is `set#35485` itself: one set CreationSet whose element (through
  `_items`) receives `Function`, `tuple`, `Variable`, AST nodes and `str`
  from many `set.add` contours, i.e. many program sets created at the one
  creation point in `__new__`'s contour es791 and never separated. That is
  the "ES split as a means" case (split es791 by caller so the creation
  point occurs once per set) on a demand the owner backtrack should carry
  from `list#37280` to `set#35485`; why it does not is the next question.
- **`set#35485` is every `field(default_factory=set)` of three
  dataclasses, and the step that would split it is gated off
  (`PYC_DBG_ESEDGES=791+795,45`, `IFA_DBG_CSOWNER=1`).** es791, the `set`
  class's synthesized `__new__`, has 10 in-edges from the generated
  `__init__`s of `EntityRegistry` (`state/entity_registry.py:14`),
  `GraphBuildingContext` (`state/graph_context.py:14`) and
  `TypeInferenceState` (`state/type_inference.py:15`): `allfuncs`,
  `allclasses`, `allvars`, `inherited`, `called`, `constraints`, ... all
  one set CreationSet, created at the one creation point in es791. The
  owner backtrack from `list#37280` runs every pass from 39 and never
  names `set#35485`: it reports owners with two or more creation points
  (a `set` at depth 1 on passes 41-42, `ModuleVisitor` at depth 4 on 45),
  each with one group. `set#35485` has one creation point, and a
  one-creation-point owner is handled only by the `allow_defs1` branch
  (climb to `es791`, `split_es_by_call_site`), which is also what lets the
  walk continue backward from a member load to that owner's own creation
  point. `allow_defs1` is `higher_stages_idle`, and TYPE_CONFL acts on
  every pass from 36 to 45 (260-740 new contours a pass), so the branch
  never runs. Two small repros (one dataclass with two
  `default_factory=set` fields of different classes; three dataclasses
  with eight set/dict fields) compile and match CPython: there TYPE_CONFL
  goes idle and the branch runs. So the cascade gate is starving the one
  split that would remove the union TYPE_CONFL keeps reacting to.
- **Ungated, it splits es791 and the first surge drains faster
  (`PYC_CSOWNER_DEFS1_UNGATED=1`, a temporary flag, 2026-12-18).** The
  three repros still compile and match CPython. On shedskin the
  pre-reanalyze phase reaches 3 violations at pass 9 (pass 23 gated), and
  the new-code reanalyze comes at pass 31 again. After it,
  `split_es_by_call_site` splits es791 at pass 35 (10 edges, 3 assign
  sets, 4 groups), and irrepresentable lists fall 103, 77, 49, 32 over
  passes 33-36 (gated: 72 at pass 45). Pass 37 is a second reanalyze
  that reaches more code: 189 irrepresentable lists (widest 361) and
  26,223 violations, the most yet, and the RSS guard stopped the run at
  16.1 GB in pass 38 (gated: pass 50). So the gate was starving a split
  that is needed, and the binding constraint after it is the heap at each
  new-code surge. That flag also breaks `tests/collections_more.py` on both
  backends: under it the defs1 climb splits `Counter.__init__` and
  `OrderedDict.__init__` by call site at pass 5, and the run never
  converges. Removing the flag, or making it the default, is part of this
  workaround's removal.
- **With 128 GB (machine `b`, 2026-12-18/19) neither arm converges, and
  the self-support split is what keeps both growing.** Both arms were run
  to pass 76 (gated) and 96 (ungated), 17.5 h, about 30 GB each, then
  stopped by hand. Ungated gets past its local kill: irrepresentable lists
  fall from 166 at pass 38 to 17 at 53 and 2 at 75, and are 0 on every
  pass from 87 on. Gated never drains: it sits at 15-56 irrepresentable
  lists while the widest, `cs32644`, grows 271 (pass 49) → 405 (63) → 567
  (69) → 904 (75). Neither reaches zero violations (gated about 850,
  ungated 1,300-2,000 a pass). In both, ifa/222's
  `split_self_supported_receiver` fires 100-210 times a pass on fresh CS
  ids, each splitting an `append`-like contour of 2-7 edges in two. It
  fires there on *demanded* CSs that are not irrepresentable, so it adds
  about 1,000 CreationSets a pass (ungated: 53,770 at pass 90, 60,375 at
  96) and passes slow to 1-5 h. So the irrepresentable unions are solved
  by ungating defs1; what prevents convergence after that is the
  self-support trigger being wider than its demand.
- **With the trigger narrowed to irrepresentable elements, both arms get
  through the analysis (machine `b`, 2026-12-19).** Same build otherwise
  (the reached-signature rule deleted, `make test` at baseline, the LLVM
  suite 684/0 on `b`). Self-support now fires 1-8 times a pass. Both arms
  stop at pass 103, when no stage acts (the stall guard), and report
  errors (`fail: program does not type`), about 13-14 GB, under 3.5 h:
  - **ungated** (`PYC_CSOWNER_DEFS1_UNGATED=1`): no irrepresentable list
    from pass 95; violations rise from their best, 393 at pass 95, to
    1,593. 903 errors at 76 sites. About 880 are `illegal call argument
    type ... Constant` at the class lines of `pyc_lib/ast.py`
    (`GeneratorExp`, `YieldFrom`, ...), each called from
    `list.__deepcopy__`'s `self[k].__deepcopy__()`: a list of AST nodes
    whose per-class `__deepcopy__` contours receive a Constant. Nine are
    `ast.py:913` (`Constant.value` holding None, bool, int, float, bytes,
    Ellipsis), and ten are `expression has no type` at `python.py:591`
    and `593`.
  - **gated**: 16 irrepresentable lists (widest about 425) and about 900
    violations from pass 80 to the end. 214 errors at 165 sites spread
    over shedskin itself (`infer.py:2284` and `graph.py:1105`: unresolved
    member `_len` of `CNode`), `pyc_lib/re.py:232`, `phase1.py:17`, and
    31 Constant errors.
  - Neither log has issue 226's symptom (`field type mismatch reading a
    union receiver's 'value' field`). The ungated arm's Constant errors are
    a deepcopy dispatch over a node list, not 226's `.value` read.
- **The deepcopy errors reduced to a repro (local, 2026-12-19).**
  shedskin deep-copies AST nodes (`graph.py` 696, 1479, 2262, 2730). Two
  repros, kept in [226](226-a-constants-value-over-the-whole-ast-walk.md):
  `d.py` (`copy.deepcopy` of one parsed `FunctionDef` holding Constants of
  six value types) and `t.py` (`d.py` plus `ast.dump` and `deepcopy` of the
  whole tree). Three findings:
  1. **The copy CreationSet has one creation point, so naming it was a
     dead end.** The synthesized per-class `__deepcopy__` makes its copy
     with `P_prim_copy`, a fresh CreationSet per contour.
     `backtrack_untagged`'s first branch named that CS (`cs5369`) on every
     pass, and csowner could never split it ("NO OWNER reached"), so the
     second branch (split the formal per feeder CS) never ran. A CS now
     counts as named only with two or more creation points. Then
     `Constant.__deepcopy__` (es767, 127 edges) is split per receiver at
     pass 7.
  2. **A per-CS partition did not admit a CS that arrived after it.**
     `split_edges` gives each part an exact CS set as its filter. A copy
     made after the split fits no part, so every edge skips it and the call
     reports `illegal call argument type ... Constant`. This is not the
     match caches: the errors are the same with `IFA_INCMATCH=0`,
     `IFA_PREFILTER=0` and `IFA_STANDING=0`. **Workaround:**
     `route_new_cs_parts` (`fa.cc`, off with `PYC_ROUTENEWCS=0`) widens
     the widest part's filter to take a newcomer of a class some part
     holds. Removal: make the partition admit later CreationSets by
     construction, which is the same question as item 3.
     Results (errors / violations / last pass):

     | repro | before | with routing | routing, `PYC_BOUNDSITE=1` |
     |---|---|---|---|
     | `d.py` | 9 / 15 / - | 4 / 6 / 53 | 0 / 0 / 28, runs |
     | `t.py` | diverges | 25 / 45 / 49 | 16 / 24 / 33 (was 270 errors) |

     `make test` with it (8 workers): the baseline 9 C-backend failures,
     nothing new.
  3. **What is left is an oscillation, and its source is the two-part
     split.** The errors left are `Constant.value` and
     `MatchSingleton.value` unions such as `{None, float64, bytes,
     Ellipsis}` (`ast.py` 913, 924, 1871). Violations spike on the pass
     after each routing pass (34→35, 38→39, 43→44 on `t.py`), and the
     stall guard stops the run. With `IFA_STALL_LIMIT=60
     IFA_NONIMPROVE_LIMIT=60` it runs on to pass 84 without settling (low
     of 19 violations, spikes about 250). The cycle: the `__deepcopy__`
     contour that is the split's "rest" part still receives several
     Constants. So its `dv = self.value.__deepcopy__()` is a union, and the
     copy it makes carries that union. The copy is then wider than every
     member of every part. Routing puts it in the widest part, which merges
     the types again, the next split separates them, and the fresh copy
     that split makes is the next newcomer. Placing a newcomer with a
     type-identical part member instead was measured inert (3 of 58
     newcomers matched on `t.py`, none on `d.py`) and deleted. The next
     step to measure is a full per-CS partition of the receiver in one
     split (closed/224's "split per receiver CreationSet"). That needs a
     justification against ifa/146's two-group rule.
  4. **Measured: both repros compile with two changes together (local and
     machine `b`, 2026-12-19).**
     - **A route 4 fix, on by default.** `split_es_by_call_site` gave a
       part of its own to an edge whose returned container reaches none of
       the demand's assign sets (signature 0). The demand names no part
       for such an edge. On `d.py` that ran a two-pass cycle from pass 11
       to the cap at 103, with zero violations: route 4 split `__deepcopy__`
       edge 8206 out of es1179, and stage 0 regrouped it by type on the
       next pass. A signature-0 edge now stays in the original contour.
       `PYC_CSCALLSITE_SIG0=0` restores the old grouping; delete that flag
       once this is settled.
     - **`PYC_UNTAGGED_PERCS=1` (off by default, an experiment).** The
       untagged backtrack's per-receiver split gives every receiver CS its
       own part in one step (`split_edges_one_step`), not first-vs-rest.

     Errors / last pass:

     | arm | `d.py` | `t.py` |
     |---|---|---|
     | before | 4 / 53 | 28 / 49 |
     | route 4 fix | 0 / 27 | 16 / 33 |
     | one-step split, route 4 fix off | 0 / 103 | 474 / 53 |
     | one-step split + route 4 fix | 0 / 13 | 0 / 37 |
     | the same, `PYC_ROUTENEWCS=0` | 0 / 13 | 0 / 37 |

     `PYC_BOUNDSITE=1` no longer changes these. On `b` (CPython 3.12),
     every binary that builds prints CPython's output, on both backends.
     The newcomer routing (item 2) is not needed once both changes are on,
     so its removal may be simply deleting it. `make test` (8 workers) is
     at the local baseline in both arms: 674 passed, 15 known, the usual 9
     local failures.

     Corpus `check` on machine `b`, back to back on one binary:
     `check__default__0e53eb84+51d52b7d` against
     `check__PYC_UNTAGGED_PERCS_1_PYC_ROUTENEWCS_0__0e53eb84+51d52b7d`.
     Both arms: 0 compile failures, 0 run failures, and only `othello2`'s
     stdout differs (the known int64 overflow). The arms differ on ONE
     program: `softrender`, 13 → 12 warnings and 828 → 827 EntrySets.
     Totals: 36,999 → 36,998 EntrySets, 158,446 CreationSets in both. So
     the one-step split, with the routing off, is inert on the corpus.
     ifa/146's objection to a per-CS fan (the measured `sudoku5` blow-up)
     does not appear on this narrower path. This supports making it the
     default and deleting `route_new_cs_parts`. The route 4 fix is in both
     arms, so this sweep doesn't isolate it.

     **shedskin, gated arm, with both changes (machine `b`, 2026-12-20,
     `percs3`: `PYC_UNTAGGED_PERCS=1 PYC_ROUTENEWCS=0`).** It does not
     type, and it is about where gated2 was. Stall guard at pass 103 after
     2.6 h, 12.9 GB. 947 violations (gated2: 915), 229 errors at 57 sites
     (214 at 50), 32 mentioning Constant (31). The gated arm never had the
     deepcopy dispatch errors these changes fix. Its blockers are upstream:
     - 16 irrepresentable lists that never drain (the widest, `cs32715`,
       grows 441 → 447 over the last passes);
     - `phase1.py:17` holding list, tuple, None, int, str and every AST
       node class;
     - eleven `Constant.value`-style scalar mixes;
     - 23 unresolved `__ne__` calls and 42 `expression has no type`;
     - `CNode._len`;
     - 57 errors in `pyc_lib/re.py`.
     The ungated arm with the same flags (`ungated3`) is what tests the
     deepcopy fix on shedskin.

     **shedskin, ungated arm, with both changes (machine `b`, 2026-12-20,
     `ungated3`: `PYC_CSOWNER_DEFS1_UNGATED=1` plus the same two flags).**
     903 → 44 errors, 64 → 20 sites, 857 → 6 mentioning Constant, 1,593 →
     146 violations; stall guard at pass 95 after 2 h 10 min, 12 GB; 2
     irrepresentable lists left (widest 30). What remains is mostly
     `Constant.value`'s scalar mix (`ast.py:913`, `MatchSingleton` at
     1861) read in shedskin's `python.py:591/593`: issue 226's shape.

5. **Cleanup (2026-12-20).** The one-step per-receiver split is now the
   default and its flag is gone; so is `PYC_CSCALLSITE_SIG0` (the route 4
   fix stays). Deleted as measured dead or finished with:
   `route_new_cs_parts` (`PYC_ROUTENEWCS`, item 2's workaround, not needed
   once the one-step split is on), `PYC_CSFIRST`, `PYC_VIOLUNGATED`,
   `PYC_CONSTUNGATED`, `PYC_CSKEYFEEDBACK`, `PYC_CLOSUREPARENT`, the
   `PYC_PROMOTE_FIRST=M,N` pass range, and the temporary probes
   (`PYC_DBG_` `APPLINE`, `BOUNDAPP`, `CSJOIN`, `CSORIGIN`, `CSPATH`,
   `CSWRITERS`, `ELEMWIDE`, `ESDELTA`, `ESEDGES`, `FIELDSRC`, `MINTCLASS`,
   `MIXFIRST`, `SCALARFIRST`, `SENDTIME`, `STAGET`, `VIOLCENSUS`,
   `WIDEFIRST`, `WIDEORIGIN`, `WIDEUNION`, `ILLEGALARG`, `TOSYM`,
   `VARTYPE`, `NAMEFOLD`, `SLOTLIVE`, `INLCLO`, and `IFA_DBG_MATCHLEAVES`).
   Mentions of them above are records of what they measured. Kept:
   `PYC_BOUNDSITE` (ifa/221), `PYC_CONSTSITE` (ifa/223),
   `PYC_SELFSUPPORT` (ifa/222's off switch), `PYC_CSOWNER_DEFS1_UNGATED`
   (this issue's workaround, now on/off only), and `PYC_DBG_CSWIDTH`.

6. **After issue 226's fix (2026-12-20, `ungated4`).** Stage 0 converged at
   pass 84 for the first time on shedskin (violations 132). The lower
   stages it had been gating then set off a cascade (2,099 violations by
   pass 89), and the run hit the pass cap at 103 with 1,007 errors. The
   measurements are in [226](226-a-constants-value-over-the-whole-ast-walk.md).
   `ungated3`'s 44 errors were a stall, not convergence.
   With the formal-walk fix (2026-12-21, `ungated5`, 534c3685) the cascade
   still fires at pass 89 but drains: 226 violations at the last pass
   against 2,807, 116 error lines against 1,002. Still refused; details in
   226.
   Routing late deepcopy copies (2026-12-21, `each2`) fixes 226's small
   deepcopy repros and changes nothing here: the repair never fires on
   shedskin, and the run is identical to `ungated5`.
   Handing a copy back to its source's CreationSet (2026-12-22, `copysrc2`)
   fixes 226's fed-back copy repros and leaves shedskin's 116 error lines as
   they were; the pass cap ends the run before the repair gets a turn.
   With `IFA_PASS_LIMIT=200` as well (`cap200`) the repair runs and every
   Constant error goes: 101 violations, 23 error lines, 17 of them at
   `python.py:591-593`. Still refused; details in 226.
   The same cap without the hand-back (`cap200old`) ends at 3,439
   violations and 517 error lines, so both are needed.
   The errors at `python.py:591-593` come from a generator over an
   always-empty list; fixed 2026-12-22 (226). On shedskin (`gen200`)
   the generator's violations go (101 to 77 at pass 147), then the run
   aborts at pass 149. The assertion reproduces with two copies of one
   function, fixed the same day; `gen200b` repeats the run.

**Step 5 (optional): no CPython at run time.** pyc's own parser
(`python.g`) emits the same serialization behind a primitive; the reader is
unchanged.

The "Next steps" table in
[the issue index](README.md#next-steps-compiling-shedskin-and-the-library-set-under---strict)
row 5 is this plan.
