// Status of every module in pyc_lib/. Keep in step with the files; each
// `covers` line is taken from the module's own header and definitions.

export type Status = 'ok' | 'partial';

export interface LibModule {
  name: string;
  status: Status;
  covers: string;
  note?: string;
  /** The file under pyc_lib/, when it is not `<name>.py` (a package). */
  path?: string;
  /** Not in the current release (RELEASE in site.ts): only in a build of main. Clear at a release. */
  unreleased?: true;
}

export const MODULES: LibModule[] = [
  { name: 'math', status: 'ok', covers: 'pi, e, tau, inf, nan; sqrt, exp/exp2/expm1, log/log1p/log2/log10, pow, trig, hyperbolic and their inverses, floor, ceil, trunc, fabs, fmod, remainder, copysign, frexp, ldexp, modf, nextafter, ulp, isnan/isinf/isfinite, isclose, gcd, lcm, factorial, comb, perm, isqrt, prod, hypot, dist, fsum, sumprod, erf/erfc, gamma/lgamma, cbrt', note: "Raises CPython's ValueError and OverflowError where CPython does (sqrt(-1), exp(1000)). fsum and gamma are CPython's own algorithms. Integer results wrap past 64 bits, as all pyc int arithmetic does." },
  { name: 'random', status: 'ok', covers: 'seed, random, getrandbits, randbytes, uniform, randrange (with step), randint, choice, choices (weights, cum_weights), shuffle, sample, triangular, gauss, normalvariate, expovariate, lognormvariate', note: 'True MT19937 with CPython’s seeding, so seeded programs match CPython draw for draw.' },
  { name: 'collections', status: 'partial', covers: 'deque (maxlen, rotate, extendleft, insert, remove, index, reverse), defaultdict, Counter (arithmetic, most_common, total, elements), OrderedDict (move_to_end, popitem(last=)), ChainMap, namedtuple', note: 'namedtuple is supported at module level with constant field names; _replace, _asdict and _make are refused (issues/220). Counter and OrderedDict are not dict subclasses, so isinstance(c, dict) is False.' },
  { name: 'itertools', status: 'ok', covers: 'count, cycle, repeat, accumulate, chain (and from_iterable), islice, tee, compress, dropwhile, takewhile, filterfalse, starmap, groupby, zip_longest, pairwise, batched, product, permutations, combinations, combinations_with_replacement', note: 'Each consumes its input exactly as CPython’s documented equivalent does.' },
  { name: 'functools', status: 'partial', covers: 'reduce, lru_cache (with cache_info and cache_clear), cache, wraps, update_wrapper, cmp_to_key, partial, total_ordering', note: 'partial takes positional arguments; one with keyword arguments is refused at compile time (issues/189). total_ordering decorates a module-level class.' },
  { name: 'bisect', status: 'ok', covers: 'bisect_left, bisect_right, insort_left, insort_right, with key=', note: "CPython's algorithms." },
  { name: 'operator', status: 'ok', covers: 'the comparison, arithmetic, bitwise, sequence and in-place operator functions; itemgetter, attrgetter, methodcaller', note: 'attrgetter and methodcaller take constant names, since pyc resolves attributes at compile time; each call site becomes a class of its own, with CPython’s repr (issues/216).' },
  { name: 'heapq', status: 'ok', covers: 'heappush, heappop, heapreplace, heappushpop, heapify, merge, nlargest, nsmallest', note: "Mirrors CPython's heapq.py." },
  { name: 'copy', status: 'ok', covers: 'copy, deepcopy' },
  { name: 're', status: 'partial', covers: 'compile, search, match, fullmatch, findall, finditer, sub, subn, split, escape; Pattern and Match with their methods and attributes; named groups, backreferences, lookahead and fixed-width lookbehind, inline and scoped flags; IGNORECASE, MULTILINE, DOTALL, VERBOSE, ASCII; re.error with CPython\u2019s messages', note: 'A backtracking engine written in Python, matching CPython\u2019s results including its empty-match rules. findall with two or more groups is refused at run time (use finditer), case folding and \\w \\d \\s are ASCII, and possessive quantifiers, atomic groups and conditionals raise re.error (issues/210).' },
  { name: 'string', status: 'ok', covers: 'ascii_* constants, digits, hexdigits, octdigits, punctuation, whitespace, printable, capwords, Template (substitute, safe_substitute, get_identifiers, is_valid)' },
  { name: 'textwrap', status: 'ok', covers: 'TextWrapper, wrap, fill, shorten, dedent, indent', note: "A port of CPython 3.12's textwrap." },
  { name: 'fnmatch', status: 'ok', covers: 'fnmatch, fnmatchcase, filter', note: "CPython's fnmatch." },
  { name: 'struct', status: 'partial', covers: 'pack, unpack, unpack_from, calcsize, error; every format code (x c b B ? h H i I l L q Q n N P e f d s p), byte order and native alignment', note: "With a constant format each field keeps its own type, so ints, floats and bytes mix in one record; CPython's struct.error and OverflowError messages. A format built at run time takes the integer codes only. Struct, pack_into and iter_unpack are not provided (issues/214)." },
  { name: 'array', status: 'partial', covers: 'array for the integer typecodes and f, d: append, extend, indexing, slicing, del, in, len, iteration, tolist, fromlist, tobytes/frombytes, tofile/fromfile, itemsize, repr', note: "A float typecode must be a constant string, which picks the float representation; 'f' rounds to binary32 as CPython does (issues/214)." },
  { name: 'hashlib', status: 'ok', covers: 'every algorithm in algorithms_guaranteed (md5, sha1, sha224/256/384/512, sha3_*, shake_128/256, blake2b/s with key, salt and person), new, pbkdf2_hmac, file_digest', note: 'Uses OpenSSL’s libcrypto when the system has it (loaded at run time, so its hardware-accelerated code, as CPython does), and built-in C otherwise. scrypt and the OpenSSL-only names (sha512_256, ripemd160) are not provided; file_digest takes an algorithm name.' },
  { name: 'colorsys', status: 'ok', covers: 'rgb/yiq/hls/hsv conversions', note: "Ported from CPython's colorsys.py." },
  { name: 'getopt', status: 'ok', covers: 'getopt, gnu_getopt, GetoptError', note: "Ported from CPython's getopt.py." },
  { name: 'logging', status: 'partial', covers: 'levels, getLogger and the logger hierarchy, LogRecord, Formatter (% style), Filter, StreamHandler, FileHandler, NullHandler, basicConfig, the module-level functions', note: "A port of the core of CPython's logging; output matches byte for byte. What is not ported is refused at compile time." },
  { name: 'io', status: 'partial', covers: 'StringIO and BytesIO, with seeking, overwriting, line reading and newline handling', note: 'Positions count UTF-8 bytes of a str. getbuffer, read1, detach and the abstract base classes are not provided.' },
  { name: 'sys', status: 'partial', covers: 'argv, exit, maxsize, stdin/stdout/stderr, version, platform, setrecursionlimit, getdefaultencoding' },
  { name: 'os', status: 'partial', path: 'os/__init__.py', covers: 'getcwd, chdir, listdir, walk, mkdir, makedirs, rmdir, removedirs, remove, rename, replace, symlink, readlink, stat, lstat, access, environ, getenv, system, getpid, cpu_count; open, read, write, close, pipe, openpty, isatty, ttyname, get_blocking, set_blocking and the O_* flags; os.path (CPython’s posixpath)', note: "POSIX only. Failures raise CPython's OSError subclass and message." },
  { name: 'pathlib', status: 'ok', covers: 'PurePath and Path: parsing, parts, suffixes, joinpath, relative_to, match, stat, exists/is_dir/is_file, read/write text and bytes, iterdir, walk, glob, rglob, resolve, mkdir, touch, unlink, rename', note: "A port of CPython 3.12's pathlib for its POSIX flavour." },
  { name: 'subprocess', status: 'partial', unreleased: true, covers: 'run (args, shell, cwd, check), check_output (args, shell, cwd, encoding), CompletedProcess, CalledProcessError, SubprocessError', note: "POSIX only. A program that cannot be run raises CPython's OSError subclass and message. Popen, capture_output, stdin/stdout/stderr redirection, input, env and timeout are not provided. A handler that reads e.output after both check_output with and without an encoding is refused at compile time (issues/172)." },
  { name: 'platform', status: 'partial', unreleased: true, covers: 'system, node, release, version, machine', note: 'The uname(2) fields, as CPython reads them on POSIX.' },
  { name: 'importlib', status: 'partial', unreleased: true, path: 'importlib/util.py', covers: 'importlib.util.decode_source', note: 'Imports are resolved at compile time, so there is no import_module. decode_source handles UTF-8, ASCII and Latin-1 sources.' },
  { name: 'time', status: 'partial', covers: 'time, time_ns, sleep, perf_counter, monotonic, process_time and their _ns forms, struct_time, gmtime, localtime, mktime, strftime, strptime, asctime, ctime' },
  { name: 'dataclasses', status: 'partial', covers: '@dataclass and field(...); fields, astuple, asdict, replace', note: 'The frontend generates the class CPython’s decorator builds, and each function as a method of it. asdict needs field values of one representable type; replace takes keyword arguments, not **dict; Field has no type or default. is_dataclass and make_dataclass are not provided (issues/216).' },
  { name: 'typing', status: 'ok', covers: 'The names programs import: Any, Optional, Union, Callable, List, Dict, Tuple, Iterable, TypeVar, cast, overload, ...', note: 'Annotations are accepted and ignored; inference supplies the types.' },
  { name: 'enum', status: 'partial', covers: 'Enum, auto, unique; members by name, by value and by iteration (Color(1), Color["RED"], for m in Color, len, in), aliases, _missing_, __init__ on member values', note: 'IntEnum and StrEnum (an int or str subclass carrying attributes), Flag/IntFlag and the functional API are refused (issues/208).' },
  { name: 'ctypes', status: 'partial', path: 'ctypes/__init__.py', covers: 'CDLL, argtypes, restype, the c_* types, Structure, POINTER, byref, pointer, sizeof', note: 'Lowered at compile time to direct C calls. A use outside the subset is refused with its line.' },
  { name: 'socket', status: 'partial', covers: 'socket (bind, listen, accept, recv, send, setsockopt), gethostname' },
  { name: 'select', status: 'partial', covers: 'select', note: "CPython's results, timeouts and errors, over poll(2). poll, epoll and kqueue are not provided." },
  { name: 'termios', status: 'partial', covers: 'tcgetattr, tcsetattr, tcsendbreak, tcdrain, tcflush, tcflow, tcgetwinsize, tcsetwinsize, and the constants Linux and macOS share', note: 'tcgetattr returns its cc list as ints, where CPython mixes 1-byte bytes and ints: a permissive accommodation (PYC_TERMIOS_CC_INT) that warns at each call and is refused under --strict.' },
  { name: 'fcntl', status: 'partial', covers: 'fcntl, ioctl (integer and buffer forms), flock, F_* and LOCK_* constants', note: 'A mutable-buffer (bytearray) argument raises NotImplementedError; lockf is not provided.' },
  { name: 'serial', status: 'partial', path: 'serial/__init__.py', covers: 'A port of pyserial 3.5 for POSIX: Serial with its settings, read/write with timeouts, readline/readlines/read_until/iteration, modem lines, break, flush, cancel_read/cancel_write, exclusive access', note: 'Output matches pyserial’s over a pseudo-terminal. A port whose timeout changes between None and a number is refused at compile time. serial_for_url, serial.tools and rs485 are not provided.' },
  { name: 'statistics', status: 'partial', unreleased: true, covers: 'mean, fmean, geometric_mean, median and its variants, mode, multimode, quantiles, variance, stdev and the population forms, covariance, correlation, linear_regression', note: 'Bit for bit CPython’s results. mean, median and variance of ints are an int or a float by value in CPython; pyc widens them to float with a warning, and --strict refuses them. harmonic_mean and NormalDist are not provided.' },
  { name: 'fractions', status: 'partial', unreleased: true, covers: 'Fraction: arithmetic with ints and floats, exact comparison, parsing, rounding, limit_denominator, hashing, and the f and % formats', note: 'The numerator and denominator are 64-bit; a result that does not fit raises OverflowError. sum() needs Fraction(0) as its start. The e and g formats and Decimal operands are not provided.' },
  { name: 'datetime', status: 'partial', unreleased: true, covers: 'timedelta, date, time, datetime, tzinfo and timezone, with strftime, strptime and the ISO formats', note: 'CPython’s arithmetic and error messages. Storing an attribute, which CPython refuses, is not detected, and there is no pickling.' },
  { name: 'calendar', status: 'partial', unreleased: true, covers: 'Calendar, TextCalendar, HTMLCalendar and the module functions', note: 'Weekdays and months are plain ints, since there is no IntEnum. weekday() and monthrange() say so with a warning and are refused under --strict (PYC_CALENDAR_INT_DAY). The locale classes are not provided.' },
  { name: 'csv', status: 'partial', unreleased: true, covers: 'reader, writer, DictReader, DictWriter, dialects and every quoting mode for writing', note: 'Write a row that mixes types from a tuple. Sniffer and a QUOTE_NONNUMERIC reader are not provided.' },
  { name: 'pprint', status: 'partial', unreleased: true, covers: 'pprint, pp, pformat, saferepr, isreadable, isrecursive and PrettyPrinter, with every option', note: 'Mixed tuples, dataclasses and the collections types are laid out as CPython does. Sorting keys that have no < raises TypeError; sort_dicts=False prints them.' },
  { name: 'contextlib', status: 'partial', unreleased: true, covers: 'contextmanager, closing, suppress, nullcontext, redirect_stdout, redirect_stderr, chdir, AbstractContextManager', note: 'contextmanager works as a decorator only. ExitStack, ContextDecorator and the async managers are not provided.' },
  { name: 'queue', status: 'partial', unreleased: true, covers: 'Queue, LifoQueue, PriorityQueue, SimpleQueue, Empty, Full', note: 'pyc has no threads, so a get() or put() that would wait for ever raises RuntimeError; one with a timeout waits, then raises Empty or Full.' },
  { name: 'glob', status: 'partial', unreleased: true, covers: 'glob, iglob, escape, has_magic, with recursive patterns', note: 'dir_fd and bytes patterns are not provided.' },
  { name: 'shutil', status: 'partial', unreleased: true, covers: 'copy, copy2, copyfile, copyfileobj, copymode, copystat, copytree, ignore_patterns, rmtree, move, which, get_terminal_size', note: 'POSIX only. The archive functions, disk_usage, chown and rmtree’s error callbacks are not provided.' },
  { name: 'tempfile', status: 'partial', unreleased: true, covers: 'NamedTemporaryFile, TemporaryFile, TemporaryDirectory, mkstemp, mkdtemp, mktemp, gettempdir', note: 'A file nobody closed is deleted when the program ends, not when the object is collected. SpooledTemporaryFile is not provided.' },
  { name: 'base64', status: 'partial', unreleased: true, covers: 'base64, base32, base16 and base85, with the URL-safe and extended-hex alphabets', note: 'a85encode, a85decode and the file-based encode and decode are not provided.' },
  { name: 'binascii', status: 'partial', unreleased: true, covers: 'base64, hex and crc32', note: 'CPython’s behaviour on malformed input. Uuencoding, quoted-printable and crc_hqx are not provided.' },
  { name: 'shlex', status: 'partial', unreleased: true, covers: 'split, quote, join', note: 'The shlex lexer class is not provided.' },
  { name: 'errno', status: 'ok', unreleased: true, covers: 'the names Linux and macOS both define, and errorcode', note: 'The platform’s own values. A name only one of the two defines is a compile error.' },
  { name: 'stat', status: 'ok', unreleased: true, covers: 'the S_* mode bits and tests, the ST_* indices, filemode' },
  { name: 'abc', status: 'partial', unreleased: true, covers: 'ABC, ABCMeta as a metaclass, abstractmethod', note: 'Instantiating a class with an abstract method raises CPython’s TypeError. register() and any other use of ABCMeta are not provided.' },
  { name: 'ast', status: 'partial', unreleased: true, covers: 'parse, dump, unparse, walk, NodeVisitor and the node classes of CPython 3.12', note: 'parse() runs an installed python3 (3.12 or newer) and reads back its tree. literal_eval and _fields are not provided.' },
];

export interface Wanted {
  name: string;
  why: string;
}

// The next modules to write, ordered roughly by how often real programs import them.
export const WANTED: Wanted[] = [
  { name: 'enum (complete)', why: 'IntEnum, StrEnum and Flag.' },
  { name: 'functools.partial keywords', why: 'partial(f, key=value), which needs ** into named parameters.' },
  { name: 'json', why: 'Serialization of typed records, and parsing into a declared shape.' },
  { name: 'asyncio', why: 'A CPython-compatible front end for the event loop async/await already compiles to.' },
  { name: 'decimal', why: 'Exact decimal arithmetic, beside fractions and statistics.' },
  { name: 'unittest', why: 'Test the compiled program with the same tests that run under CPython.' },
];
