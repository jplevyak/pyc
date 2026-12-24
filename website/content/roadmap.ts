export type State = 'done' | 'active' | 'planned';

export interface Milestone {
  title: string;
  state: State;
  when?: string;
  items: string[];
}

export interface Track {
  id: string;
  title: string;
  summary: string;
  milestones: Milestone[];
}

export const TRACKS: Track[] = [
  {
    id: 'foundation',
    title: 'Foundation',
    summary: 'What is already in place: a Python 3 compiler that matches CPython on a real benchmark corpus.',
    milestones: [
      {
        title: 'Python 3, on its own parser',
        state: 'done',
        items: [
          'Python 2.7 → 3 migration of grammar, AST and builtin library',
          'DParser grammar replaces the dependency on CPython’s parser',
        ],
      },
      {
        title: 'The modern language',
        state: 'done',
        items: [
          'Exceptions with CPython’s built-in hierarchy',
          'Generators, yield from, send(); async/await',
          'match/case, every PEP 634 pattern kind',
          'Packages and relative imports',
        ],
      },
      {
        title: 'Two backends and a corpus',
        state: 'done',
        items: [
          'LLVM backend with JIT and REPL alongside the C backend',
          '77 of 77 shedskin programs compile and run; every comparable one but one matches CPython',
          'Demand-driven contour splitting, from minimum contours',
          'pyc -x: #! scripts with a content-hashed compile cache',
        ],
      },
    ],
  },
  {
    id: 'language',
    title: 'Language completeness',
    summary: 'Close the remaining gaps in the Python 3 subset that can be typed statically.',
    milestones: [
      {
        title: 'Calls and properties',
        state: 'active',
        items: [
          '**kwargs and keyword-only parameters (issues/182)',
          'Property setters and deleters (issues/007)',
          'Attribute access through cls in @classmethod (issues/184)',
        ],
      },
      {
        title: 'Numbers',
        state: 'planned',
        items: [
          'complex',
          'Integer overflow handled explicitly: trapped, or widened where the program demands it',
        ],
      },
      {
        title: 'The whole corpus, statically resolved',
        state: 'planned',
        items: [
          'Zero run-time dispatch: every call resolved statically',
        ],
      },
    ],
  },
  {
    id: 'libraries',
    title: 'Libraries',
    summary: 'Grow pyc_lib toward the part of the standard library real programs use.',
    milestones: [
      {
        title: 'The core library',
        state: 'done',
        items: [
          'itertools: the full set, from chain and islice to groupby and batched',
          'functools: lru_cache, cache, wraps, cmp_to_key, partial, total_ordering',
          'collections: Counter, OrderedDict, the rest of deque and defaultdict',
          'math with CPython’s errors; bisect, operator; time, random and string additions',
          'os and os.path, pathlib, textwrap, logging',
          're: findall, finditer, sub, split, named groups, flags, lookaround',
          'struct: every format code, with typed fields; array: the float typecodes',
          'operator: attrgetter and methodcaller with constant names',
          'collections.namedtuple and typing.NamedTuple',
          'Files: glob, shutil, tempfile, stat, errno, csv, base64, shlex',
          'datetime and calendar; statistics and fractions; queue',
          'contextlib, with contextmanager; abc',
        ],
      },
      {
        title: 'Finish the modules that exist',
        state: 'active',
        items: [
          'functools.partial with keyword arguments (issues/189)',
        ],
      },
      {
        title: 'The modern idioms',
        state: 'active',
        items: [
          'enum: Enum, auto and unique landed; IntEnum, StrEnum and Flag next',
          'dataclasses: fields, astuple, asdict and replace landed; is_dataclass and Field.type next',
          'typing checked under --strict',
        ],
      },
      {
        title: 'Applications',
        state: 'planned',
        items: [
          'json',
          'asyncio front end over pyc’s event loop',
          'decimal, pprint',
          'unittest, so the same tests run compiled and under CPython',
        ],
      },
    ],
  },
  {
    id: 'strict',
    title: 'Strict dialect',
    summary: 'Turn --strict from a compiler mode into a specified, stable language.',
    milestones: [
      {
        title: 'The guarantee',
        state: 'done',
        items: [
          'CPython semantics or a compile error',
          'Every accommodation flagged, warned and off under --strict (issues/171)',
          'Strict suite and strict corpus sweep checked against CPython',
        ],
      },
      {
        title: 'The definition',
        state: 'active',
        items: [
          'A written specification of representable types and refusal rules',
          'Diagnostics that point at the confluence and suggest the fix',
          'The test suite and corpus published as a conformance suite',
        ],
      },
      {
        title: 'The language',
        state: 'planned',
        items: [
          'Checked annotations',
          'The whole standard library compiling under --strict',
          'A stability promise: accepted once, accepted with the same output after',
        ],
      },
    ],
  },
  {
    id: 'tooling',
    title: 'Tooling and distribution',
    summary: 'Make pyc easy to get, and use what it knows about your program in your editor.',
    milestones: [
      {
        title: 'Releases',
        state: 'done',
        items: [
          'Versioned releases, built and smoke-tested by CI on every tag',
          'Self-contained downloads for Linux (x86-64, arm64) and macOS (Apple silicon, Intel)',
        ],
      },
      {
        title: 'Getting pyc, more ways',
        state: 'planned',
        items: [
          'pipx install pyc-lang, and a Homebrew tap',
          'Linux downloads for distributions older than glibc 2.39',
          'A container image',
        ],
      },
      {
        title: 'Working with pyc',
        state: 'planned',
        items: [
          'A language server: inferred types on hover, refusals as live diagnostics',
          'An online playground on pyc-lang.org',
        ],
      },
    ],
  },
];
