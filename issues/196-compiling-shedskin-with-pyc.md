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

**Step 1: a port tree, checked with CPython first.** `shedskin_port/` copies
`../shedskin` at the pinned commit and applies `pyc_port.patch`, each edit
tabled under the same policy as `shedskin_examples/PYC_CHANGES.md` (a
verified CPython no-op, its reason in a comment):

- `__init__.py` is replaced by `driver.py`: `getopt` over the `translate`
  flags into a plain `Options` class with one typed field per `options.X`
  read (about 35) and argparse's defaults, plus `__contains__` for
  `"name" in options`. `cmake`, `makefile` and `stats` drop out, with
  `glob`, `shutil`, `zipfile`, `sysconfig`, `sqlite3` and `tokenize`.
  This is option 3 of [206](206-argparse.md) done by hand.
- `config.py:8`'s `import argparse` (an annotation only) moves under
  `TYPE_CHECKING`, which pyc already elides.
- `ast_utils.generic_visit`: `iter_fields` plus an `isinstance` filter
  becomes `iter_child_nodes`, the same for this caller. `iter_fields`
  yields values of mixed types.
- `infer.py:1965`'s `ast.unparse` inside `logger.debug`, evaluated
  eagerly, is guarded with `isEnabledFor`.

The oracle is the patched tree run under CPython on the corpus, diffed
against upstream shedskin's output. Every later step reuses it with the
pyc-built binary swapped in.

**Step 2: the `ast` bridge.** Item 1 is solved by letting CPython parse:

- `ast_dump.py` (run by CPython) writes `ast.parse(file)` in prefix order,
  one node per line: class name, positions, then fields in `_fields`
  order. Scalars are tagged (`i f s b c N T F E`), lists carry a count,
  strings are escaped, and the header carries the Python version.
- `gen_ast_module.py` (run once by CPython) introspects the running `ast`
  module and generates `pyc_lib/ast.py`: the classes with their real bases
  and `_fields`, the deprecated `Index`/`ExtSlice`/`Param` as never-built
  classes, the reader (one branch per class), `dump`, and
  `iter_child_nodes`, `walk`, `get_docstring` and `NodeVisitor` adapted
  from `Lib/ast.py`. Reader and classes come from one source, and the
  reader refuses another Python version's dump.
- `ast.parse(src)` writes a temp file and runs `python3 -I ast_dump.py`
  through `subprocess.check_output` (pyc's has no `input=`). It must run
  at run time: `parse_module` finds modules lazily, including shedskin's
  own `lib/*.py`, and `graph.py:2538` parses code it builds.
- `Constant.value` compiles as written: closed/224 (2026-12-08) made an
  undecidable `isinstance` and an irrepresentable field read demands, and
  fixed `isinstance` against a tuple of classes (`is_num`'s
  `(int, float)`) and against a possibly-None operand.
  `tests/constant_value_isinstance.py` is `ast_utils`' `is_str`/`is_num`/
  `is_none` over mixed nodes. No accessor sub-out is needed.
- Test, independent of shedskin: a pyc-built program parses every corpus
  file and every `lib/*.py` through the bridge and prints `ast.dump`,
  diffed against CPython. It exercises ~100 node classes under one
  `ast.AST` base.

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

**Step 5 (optional): no CPython at run time.** pyc's own parser
(`python.g`) emits the same serialization behind a primitive; the reader is
unchanged.

The "Next steps" table in
[the issue index](README.md#next-steps-compiling-shedskin-and-the-library-set-under---strict)
row 5 is this plan.
