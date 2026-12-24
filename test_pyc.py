#!/usr/bin/env python3
import argparse
import glob
import os
import shutil
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

def parse_args():
    parser = argparse.ArgumentParser(description="End-to-end test suite for pyc.")
    parser.add_argument("-v", "--verbose", action="store_true", help="show all test results")
    parser.add_argument("-k", "--keep", action="store_true", help="keep tests/build/ after run")
    parser.add_argument("-b", "--bail", action="store_true", help="stop at first failure")
    parser.add_argument("--no-cpython", action="store_true", help="skip CPython cross-verify")
    # Worker count: see default_jobs. PYC_TEST_JOBS=8 or -j 8 overrides it.
    parser.add_argument("-j", "--jobs", type=int, default=int(os.environ.get("PYC_TEST_JOBS", "0")) or default_jobs(),
                        help="parallel tests (env PYC_TEST_JOBS; default cpu count + 4, less if memory is short)")
    parser.add_argument("-t", "--timeout", type=float, default=float(os.environ.get("TIMEOUT", "60")), help="per-step timeout in seconds")
    parser.add_argument("pattern", nargs="?", default="", help="only run tests whose name matches pattern")
    return parser.parse_args()

_PYC_BUILTIN_LINE = re.compile(r'(?:[^\s:]*/)?__pyc__\.py:\d+')
# The same for a library module (`pyc_lib/ast.py:157`): its directory is the
# checkout's and its lines move with any edit to it (pyc_lib/ast.py is
# generated), so it is compared as `pyc_lib/ast.py:N`.
_PYC_LIB_LINE = re.compile(r'(?:[^\s:]*/)?(pyc_lib/[\w/]+\.py):\d+')


def _normalize_out(text):
    return _PYC_LIB_LINE.sub(r'\1:N', _PYC_BUILTIN_LINE.sub('__pyc__.py:N', text))

def diff_files(file1, file2):
    try:
        # returns (is_diff, stdout)
        # issues/111: `__pyc__.py:<N>` is a line of the builtin module as the
        # library files happen to be concatenated, so any edit to an earlier
        # library file moves it. It is compared as `__pyc__.py:N`; a user
        # program's own line numbers stay exact. Its directory is dropped
        # too: codegen names the builtin module by its absolute path, which
        # is the checkout's. Library modules likewise (_PYC_LIB_LINE).
        with open(file1, errors='replace') as f1, open(file2, errors='replace') as f2:
            if _normalize_out(f1.read()) == _normalize_out(f2.read()):
                return False, ""
        # diff -q is not used because we want the first 20 lines if it fails
        res = subprocess.run(["diff", file1, file2], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if res.returncode != 0:
            lines = res.stdout.splitlines()[:20]
            return True, "\n".join(lines)
        return False, ""
    except Exception as e:
        return True, str(e)

def format_color(text, color):
    if not sys.stdout.isatty():
        return text
    colors = {
        'red': '\033[31m',
        'green': '\033[32m',
        'yellow': '\033[33m',
        'bold': '\033[1m',
        'reset': '\033[0m'
    }
    return f"{colors[color]}{text}{colors['reset']}"

def run_test(g, args, envs):
    """Run a test, then reclassify a failure that a filed issue explains.

    A KNOWN result is a test whose check files describe the CORRECT
    behaviour and which fails because of a bug we have already root-caused
    and written up; the `.known_issue` sidecar names that issue. This is
    deliberately different from XFAIL (`.expect_fail` / `.python.expect_fail`),
    which records an accepted divergence by baking the *current* wrong
    output into the check file. A KNOWN test flips to PASS by itself the
    day its issue is fixed, so the expectation never has to be un-baked --
    and until then the suite prints exactly which issue each one is
    waiting on."""
    res = _run_test(g, args, envs)
    if res and res.get("status") == "FAIL" and os.path.exists(f"{g}.known_issue"):
        with open(f"{g}.known_issue") as f:
            ref = " ".join(f.read().split())
        res = dict(res, status="KNOWN", issue=ref)
    return res


def _run_test(g, args, envs):
    name = os.path.basename(g)
    base = name[:-3] if name.endswith(".py") else name
    
    if args.pattern and args.pattern not in name:
        return None

    if os.path.exists(f"{g}.ignore"):
        return {"name": name, "status": "SKIP", "msg": "ignored"}

    flags = ""
    if os.path.exists(f"{g}.flags"):
        with open(f"{g}.flags") as f:
            flags = f.read().strip()

    # Per-test timeout in seconds, `<test>.py.timeout`, for a test whose
    # compile alone is long: tests/ast_bridge.py compiles all of
    # pyc_lib/ast.py's ~120 node classes and readers (issues/196).
    timeout = args.timeout
    if os.path.exists(f"{g}.timeout"):
        with open(f"{g}.timeout") as f:
            timeout = max(timeout, float(f.read().strip()))

    # Per-test environment, one KEY=VALUE per line in `<test>.py.env`, for
    # both the compile and the run of the binary. Needed for anything the
    # compiler or runtime exposes as an env var rather than a command-line
    # flag (PYC_HASHLIB_BUILTIN, tests/hashlib_builtin.py) -- the splitter-stage probe (PYC_DBG_STAGES) and the
    # off-by-default splitter flags the tests/splitter_*.py set exercises.
    test_env = {}
    if os.path.exists(f"{g}.env"):
        with open(f"{g}.env") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                test_env[k.strip()] = v.strip()

    build_dir = os.path.abspath(envs["BUILD"])
    pyc_abs = os.path.abspath(envs["PYC"])
    tests_dir_abs = os.path.abspath(envs["TESTS_DIR"])

    cmd = []
    if envs["VALGRIND"]:
        cmd.extend(envs["VALGRIND"].split())
    cmd.append(pyc_abs)
    if envs["PYC_FLAGS"]:
        cmd.extend(envs["PYC_FLAGS"].split())
    cmd.extend(["-D", "../.."])
    if flags:
        cmd.extend(flags.split())
    cmd.append(name)

    out_path = os.path.join(build_dir, f"{name}.out")
    
    # Compile
    print(f"CMD: {' '.join(cmd)}")
    try:
        with open(out_path, "w") as outf:
            res = subprocess.run(cmd, cwd=build_dir, stdout=outf, stderr=subprocess.STDOUT, timeout=timeout,
                                 env={**os.environ, **test_env} if test_env else None)
            rc = res.returncode
    except subprocess.TimeoutExpired:
        return {"name": name, "status": "FAIL", "stage": "COMPILE-TIMEOUT", "msg": f"log: {envs['BUILD']}/{name}.out"}

    if rc != 0:
        if os.path.exists(f"{g}.expect_fail"):
            return {"name": name, "status": "XFAIL", "stage": "compile"}
        if os.path.exists(f"{g}.check_fail"):
            # issues/113: a `.check_fail` test whose point is the
            # DIAGNOSTIC must still have its diagnostic checked. Without
            # this, any message at all (or a crash) counted as a pass,
            # so a test asserting an error message asserted nothing.
            # `.check_fail` with no `.check` keeps the old meaning:
            # the failure itself is what matters.
            cf_check = f"{g}.check"
            if os.path.exists(cf_check):
                cf_is_diff, cf_diff = diff_files(out_path, os.path.abspath(cf_check))
                if cf_is_diff:
                    return {"name": name, "status": "FAIL", "stage": "COMPILE-OUT",
                            "msg": f"diff {envs['BUILD']}/{name}.out {cf_check}", "diff": cf_diff}
            return {"name": name, "status": "PASS", "msg": "(compile-fail-ok)"}
        return {"name": name, "status": "FAIL", "stage": "COMPILE", "msg": f"log: {envs['BUILD']}/{name}.out"}

    # Check compile stdout
    check_file = f"{g}.check"
    if not os.path.exists(check_file):
        check_file = os.path.join(envs["TESTS_DIR"], "empty")
    
    # resolve check_file to absolute path
    check_file_abs = os.path.abspath(check_file)
    is_diff, diff_out = diff_files(out_path, check_file_abs)
    if is_diff:
        return {"name": name, "status": "FAIL", "stage": "COMPILE-OUT", "msg": f"diff {envs['BUILD']}/{name}.out {check_file}", "diff": diff_out}

    # Determinism gate (ifa/issues/035): compile a second time and
    # byte-compare the generated code. Heap-layout-dependent
    # iteration order in the compiler once made codegen — and
    # occasionally correctness — vary between identical runs; this
    # keeps that class of bug from returning silently. Opt out
    # globally with SKIP_DET_CHECK=1, or per-test with a
    # `.skip_det_check` sidecar (for a test whose whole point is
    # something other than determinism -- e.g. a vendored program
    # kept verbatim as a regression repro for an unrelated bug,
    # where a pre-existing, separately-tracked nondeterminism in
    # that same file would otherwise mask the test's own result).
    if not os.environ.get("SKIP_DET_CHECK") and not os.path.exists(f"{g}.skip_det_check"):
        det_base = name[:-3] if name.endswith(".py") else name
        # Root-caused 2026-08-04: this used to probe for *either*
        # artifact by existence (`.c` first, then `.ll`) and take
        # whichever was found -- if a build_dir isn't perfectly clean
        # between a C-backend run and an LLVM-backend run for the same
        # test name (--keep across a backend switch, or a partial
        # shutil.rmtree that leaves a few files behind under
        # ignore_errors=True), the CURRENT backend's compile never
        # touches the OTHER backend's stale leftover file, so the
        # probe finds and "recompiles" a file the current run's `cmd`
        # can never regenerate -- an artifact that is genuinely
        # missing after the second compile, misreported as
        # "DET-RECOMPILE: second identical compile had a different
        # outcome" even though nothing about the compiler was
        # nondeterministic. Select the candidate deterministically
        # from the backend actually being invoked instead of probing:
        # a C-backend run only ever considers `.c`, an LLVM-backend
        # run only ever considers `.ll`, so a same-name leftover from
        # the other backend is never mistaken for this run's own
        # artifact.
        # Check the actual assembled `cmd` (covers a per-test `.flags`
        # override too, not just the global PYC_FLAGS env var).
        is_llvm = "-b" in cmd or "--emit-llvm" in cmd
        cand = f"{det_base}.ll" if is_llvm else f"{name}.c"
        p = os.path.join(build_dir, cand)
        art = p if os.path.exists(p) else None
        if art:
            first = art + ".det1"
            shutil.move(art, first)
            try:
                with open(out_path, "w") as outf:
                    res2 = subprocess.run(cmd, cwd=build_dir, stdout=outf, stderr=subprocess.STDOUT,
                                          timeout=timeout,
                                          env={**os.environ, **test_env} if test_env else None)
            except subprocess.TimeoutExpired:
                return {"name": name, "status": "FAIL", "stage": "DET-RECOMPILE-TIMEOUT", "msg": f"log: {envs['BUILD']}/{name}.out"}
            if res2.returncode != rc or not os.path.exists(art):
                return {"name": name, "status": "FAIL", "stage": "DET-RECOMPILE", "msg": "second identical compile had a different outcome"}
            det_diff, _ = diff_files(first, art)
            os.remove(first)
            if det_diff:
                return {"name": name, "status": "FAIL", "stage": "NONDET", "msg": f"generated code differs between identical compiles: {envs['BUILD']}/{os.path.basename(art)}"}

    # Execute
    exec_check = f"{g}.exec.check"
    if not os.path.exists(exec_check):
        return {"name": name, "status": "PASS", "msg": "(compile-only)"}

    exec_out_path = os.path.join(build_dir, f"{name}.exec.out")
    exec_cmd = []
    if envs["VALGRIND"]:
        exec_cmd.extend(envs["VALGRIND"].split())
    exec_cmd.append(f"./{base}")

    try:
        with open(exec_out_path, "w") as outf:
            res = subprocess.run(exec_cmd, cwd=build_dir, stdout=outf, stderr=subprocess.STDOUT, timeout=timeout,
                                 env={**os.environ, **test_env} if test_env else None)
            rc = res.returncode
    except subprocess.TimeoutExpired:
        return {"name": name, "status": "FAIL", "stage": f"EXEC-TIMEOUT", "msg": f"log: {envs['BUILD']}/{name}.exec.out"}

    exec_check_abs = os.path.abspath(exec_check)
    is_diff, diff_out = diff_files(exec_out_path, exec_check_abs)
    if rc != 0 or is_diff:
        # A `.check_fail` test expects the binary to FAIL, but its output
        # must still match `.exec.check` (ifa/issues/184): accepting any
        # failure OR any diff meant tests/none_receiver_raises.py would
        # pass even if it printed the wrong answer and exited 0.
        if os.path.exists(f"{g}.check_fail") and rc != 0 and not is_diff:
            return {"name": name, "status": "PASS", "msg": "(exec-fail-ok)"}
        diff_str = diff_out if is_diff else f"Exit code: {rc}"
        return {"name": name, "status": "FAIL", "stage": "EXEC", "msg": f"diff {envs['BUILD']}/{name}.exec.out {exec_check}", "diff": diff_str}

    # CPython verify
    if not args.no_cpython:
        python_out_path = os.path.join(build_dir, f"{name}.python.out")
        py_env = os.environ.copy()
        py_env["PYTHONPATH"] = "."
        try:
            with open(python_out_path, "w") as outf:
                subprocess.run([envs["PYTHON"], name], cwd=build_dir, env=py_env, stdout=outf, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"name": name, "status": "FAIL", "stage": f"CPYTHON-TIMEOUT", "msg": f"log: {envs['BUILD']}/{name}.python.out"}

        is_diff, diff_out = diff_files(exec_out_path, python_out_path)
        if is_diff:
            if os.path.exists(f"{g}.python.expect_fail"):
                return {"name": name, "status": "XFAIL", "stage": "cpython"}
            # pyc's semantics are TARGET_PYTHON's. A newer or older CPython
            # can answer differently (3.13: array's `w` typecode,
            # dataclasses.replace's TypeError, ast.dump omitting empty
            # fields), so a difference from it is reported, with its diff,
            # but is not a failure.
            if envs["PYTHON_VERSION"] != TARGET_PYTHON:
                return {"name": name, "status": "SKEW", "stage": "CPYTHON " + envs["PYTHON_VERSION"],
                        "diff": diff_out}
            return {"name": name, "status": "FAIL", "stage": "CPYTHON", "msg": f"diff {envs['BUILD']}/{name}.exec.out {envs['BUILD']}/{name}.python.out", "diff": diff_out}

    return {"name": name, "status": "PASS", "msg": ""}

# The CPython whose semantics pyc implements, and whose library behaviour the
# tests' check files record. Stated once here; scripts/gen_ast_module.py is
# run with this version.
TARGET_PYTHON = "3.12"


def default_jobs():
    """cpu count + 4, but no more than memory holds: one per 4.5 GB. The ast_*
    tests peak at 4.3 GB each and run next to each other, so CI's 8 jobs on
    16 GB swapped and timed out (2026-12-23)."""
    jobs = min(32, (os.cpu_count() or 1) + 4)
    try:
        ram = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (ValueError, OSError):
        return jobs
    return max(1, min(jobs, int(ram / 4.5e9)))


def main():
    args = parse_args()

    envs = {
        "PYC": os.environ.get("PYC", "./pyc"),
        # The CPython to compare with: TARGET_PYTHON's when it is installed.
        "PYTHON": os.environ.get("PYTHON") or next((p for p in ["python" + TARGET_PYTHON, "python3"] if shutil.which(p)), "python3"),
        "VALGRIND": os.environ.get("VALGRIND", ""),
        "PYC_FLAGS": os.environ.get("PYC_FLAGS", ""),
        "PYC_STRICT_VERIFY": os.environ.get("PYC_STRICT_VERIFY", "1"),
        "BUILD": "tests/build",
        "TESTS_DIR": "tests",
    }
    os.environ["PYC_STRICT_VERIFY"] = envs["PYC_STRICT_VERIFY"]
    try:
        envs["PYTHON_VERSION"] = subprocess.run(
            [envs["PYTHON"], "-c", "import sys; print('%d.%d' % sys.version_info[:2])"],
            capture_output=True, text=True, timeout=60).stdout.strip() or "unknown"
    except (OSError, subprocess.TimeoutExpired):
        envs["PYTHON_VERSION"] = "unknown"

    if not os.path.isfile(envs["PYC"]) or not os.access(envs["PYC"], os.X_OK):
        print(f"{envs['PYC']}: not found or not executable. Run 'make' first.", file=sys.stderr)
        sys.exit(1)

    if not args.keep:
        shutil.rmtree(envs["BUILD"], ignore_errors=True)
    os.makedirs(envs["BUILD"], exist_ok=True)
    
    try:
        shutil.copy("pyc_compat.py", envs["BUILD"])
    except FileNotFoundError:
        pass

    test_files = sorted(glob.glob(os.path.join(envs["TESTS_DIR"], "*.py")))
    for f in test_files:
        dst = os.path.join(envs["BUILD"], os.path.basename(f))
        if os.path.exists(f + ".crlf"):
            # issues/124: stage a CRLF copy. The source stays LF in the
            # repo, so no line-ending normalization (an editor, dos2unix,
            # a .gitattributes rule) can silently retire the coverage.
            with open(f, "rb") as src:
                data = src.read().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            with open(dst, "wb") as out:
                out.write(data)
        elif not os.path.exists(dst):
            os.symlink(os.path.join("..", os.path.basename(f)), dst)

    # issues/113: stage test subdirectories too. Tests run with cwd =
    # tests/build/, which is also the module search-path root, so a
    # package fixture (tests/pyc_pkg/) is invisible unless it is linked
    # in alongside the .py files -- import_package.py compiled by hand
    # and failed in the harness for exactly that reason.
    for d in sorted(glob.glob(os.path.join(envs["TESTS_DIR"], "*/"))):
        base = os.path.basename(os.path.normpath(d))
        if base in ("build", "__pycache__"):
            continue
        dst = os.path.join(envs["BUILD"], base)
        if not os.path.exists(dst):
            os.symlink(os.path.join("..", base), dst)
            
    # create empty check file if needed
    empty_file = os.path.join(envs["TESTS_DIR"], "empty")
    if not os.path.exists(empty_file):
        with open(empty_file, "w") as f:
            pass

    passed = 0
    failed = 0
    expected_failed = 0
    known = 0
    skipped = 0
    skewed = 0
    failures = []
    known_issues = []
    skews = []

    print_lock = threading.Lock()
    start_time = time.time()

    def print_result(res):
        nonlocal passed, failed, expected_failed, known, skipped, skewed
        if not res:
            return
        
        status = res["status"]
        name = res["name"]
        
        with print_lock:
            if status == "PASS":
                passed += 1
                if args.verbose:
                    print(f"  {format_color('PASS', 'green')} {name} {res['msg']}")
                else:
                    print(format_color('.', 'green'), end='', flush=True)
            elif status == "SKIP":
                skipped += 1
                if args.verbose:
                    print(f"  {format_color('SKIP', 'yellow')} {name} {res['msg']}")
                else:
                    print(format_color('s', 'yellow'), end='', flush=True)
            elif status == "KNOWN":
                known += 1
                known_issues.append(f"{name} ({res.get('stage', '')})  {res.get('issue', '')}")
                if args.verbose:
                    print(f"  {format_color('KNOWN', 'yellow')} {name} ({res.get('stage', '')})  {res.get('issue', '')}")
                else:
                    print(format_color('k', 'yellow'), end='', flush=True)
            elif status == "SKEW":
                skewed += 1
                skews.append(f"{name}")
                if args.verbose:
                    print(f"  {format_color('SKEW', 'yellow')} {name} ({res.get('stage', '')})")
                    if res.get('diff'):
                        print(res['diff'])
                else:
                    print(format_color('v', 'yellow'), end='', flush=True)
            elif status == "XFAIL":
                expected_failed += 1
                if args.verbose:
                    print(f"  {format_color('XFAIL', 'yellow')} {name} ({res.get('stage', '')})")
                else:
                    print(format_color('x', 'yellow'), end='', flush=True)
            elif status == "FAIL":
                failed += 1
                failures.append(f"{name} {res['stage']}  {res['msg']}")
                if not args.verbose:
                    print()
                print(f"  {format_color('FAIL', 'red')} {name} ({res['stage']})", file=sys.stderr)
                if 'diff' in res and res['diff']:
                    print(res['diff'], file=sys.stderr)
            
            if args.bail and failed > 0:
                return True
        return False

    with ThreadPoolExecutor(max_workers=args.jobs) as executor:
        futures = {executor.submit(run_test, g, args, envs): g for g in test_files}
        for future in as_completed(futures):
            res = future.result()
            if print_result(res):
                executor.shutdown(wait=False, cancel_futures=True)
                break

    elapsed = int(time.time() - start_time)
    
    if not args.verbose:
        print()
    print(f"\n{format_color('---- summary ----', 'bold')}")
    print(f"  {format_color('passed', 'green')}          {passed}")
    print(f"  {format_color('expected fails', 'yellow')}  {expected_failed}")
    print(f"  {format_color('known issues', 'yellow')}    {known}")
    print(f"  {format_color('failed', 'red')}          {failed}")
    print(f"  skipped         {skipped}")
    if envs["PYTHON_VERSION"] != TARGET_PYTHON:
        print(f"  version skew    {skewed}   (CPython {envs['PYTHON_VERSION']} answers differently; pyc targets {TARGET_PYTHON})")
    print(f"  time            {elapsed}s")
    
    if known_issues:
        print(f"\n{format_color('known issues (filed, awaiting a fix):', 'yellow')}")
        for k in sorted(known_issues):
            print(f"  {k}")

    if skews:
        print(f"\n{format_color('version skew vs CPython ' + envs['PYTHON_VERSION'] + ' (rerun with -v for the diffs):', 'yellow')}")
        for k in sorted(skews):
            print(f"  {k}")

    if failures:
        print(f"\n{format_color('failures:', 'red')}")
        for f in failures:
            print(f"  {f}")

    if not args.keep:
        shutil.rmtree(envs["BUILD"], ignore_errors=True)
        
    sys.exit(1 if failed > 0 else 0)

if __name__ == '__main__':
    main()
