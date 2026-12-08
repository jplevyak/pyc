#!/bin/bash
# The shedskin port oracle (issues/196): translate every shedskin_examples
# program with upstream shedskin and with the port, both under CPython, and
# diff the generated .cpp/.hpp. Every later step reuses it with the
# pyc-built port in place of the second arm.
#
#   bash shedskin_port/oracle.sh [PROGRAM...]       (default: all of them)
#
# PORT_CMD overrides the port arm's command (default: CPython on build/port);
# it is run in the program's directory as `$PORT_CMD translate -o OUT NAME.py`.
# Results go to shedskin_port/build/oracle/{up,port}/NAME/ and a summary to
# stdout, one verdict per program:
#   SAME             byte-identical
#   PERMUTED         the same lines in another order
#   UPSTREAM-VARIES  differs, but so do two runs of upstream itself
#   DIFF             differs where upstream is stable: a port defect
#   UP-FAIL, PORT-FAIL, BOTH-FAIL(rc,rc)
#
# Upstream shedskin is not deterministic even with PYTHONHASHSEED=0:
# #include order and lambda numbering follow object identity (sieve and
# mastermind2 differ between two seeded upstream runs). Hence PERMUTED and
# UPSTREAM-VARIES.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
B=$HERE/build
[ -d "$B/port/shedskin" ] || bash "$HERE/export.sh"
O=$B/oracle
JOBS=${JOBS:-$(nproc)}
TIMEOUT=${TIMEOUT:-600}
# shedskin's output depends on set iteration order, and so on str hashing:
# three unseeded runs of upstream on chess give three different chess.cpp.
export PYTHONHASHSEED=0
export B O ROOT TIMEOUT
export PORT_CMD=${PORT_CMD:-"env PYTHONPATH=$B/port python3 -m shedskin"}

if [ $# -gt 0 ]; then
  progs=("$@")
else
  progs=()
  for d in "$ROOT"/shedskin_examples/*/; do
    n=$(basename "$d")
    [ -f "$d$n.py" ] && progs+=("$n")
  done
fi

# Every file of $1 has the same lines as its namesake in $2, in any order.
same_lines() {
  local f
  [ "$(cd "$1" && find . -type f | sort)" = "$(cd "$2" && find . -type f | sort)" ] || return 1
  for f in $(cd "$1" && find . -type f); do
    cmp -s <(sort "$1/$f") <(sort "$2/$f") || return 1
  done
}
export -f same_lines

one() {
  n=$1
  d=$ROOT/shedskin_examples/$n
  rm -rf "$O/up/$n" "$O/port/$n"
  mkdir -p "$O/up/$n" "$O/port/$n"
  (cd "$d" && PYTHONPATH=$B/upstream timeout "$TIMEOUT" python3 -m shedskin translate --nomakefile \
     -o "$O/up/$n" "$n.py") > "$O/up/$n.log" 2>&1
  ru=$?
  (cd "$d" && timeout "$TIMEOUT" $PORT_CMD translate -o "$O/port/$n" "$n.py") > "$O/port/$n.log" 2>&1
  rp=$?
  if [ $ru -ne 0 ] && [ $rp -ne 0 ]; then v="BOTH-FAIL($ru,$rp)"
  elif [ $ru -ne 0 ]; then v="UP-FAIL($ru)"
  elif [ $rp -ne 0 ]; then v="PORT-FAIL($rp)"
  elif diff -r "$O/up/$n" "$O/port/$n" > "$O/$n.diff"; then v=SAME; rm -f "$O/$n.diff"
  elif same_lines "$O/up/$n" "$O/port/$n"; then v=PERMUTED
  else
    # Does upstream differ from itself the same way? A second upstream run;
    # if it, too, is not a permutation of the first, the diff is upstream's.
    rm -rf "$O/up2/$n"; mkdir -p "$O/up2/$n"
    (cd "$d" && PYTHONPATH=$B/upstream timeout "$TIMEOUT" python3 -m shedskin translate --nomakefile \
       -o "$O/up2/$n" "$n.py") > "$O/up2/$n.log" 2>&1
    if same_lines "$O/up/$n" "$O/up2/$n"; then v=DIFF; else v=UPSTREAM-VARIES; fi
  fi
  printf "%-20s %s\n" "$n" "$v"
}
export -f one
printf "%s\n" "${progs[@]}" | xargs -P "$JOBS" -I{} bash -c 'one {}' | sort
