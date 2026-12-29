# Corpus sweep results

Written by `corpus_sweep.sh`. One row per sweep; the file named in each row
has the per-program detail. `tree` is HEAD's short hash, plus a digest of the
uncommitted diff when the sweep ran on a dirty tree.

Check this file before starting a sweep — see CLAUDE.md, "Corpus sweeps".

**Two rows below need a caveat read with them.**

`check__default__e1ba7f10+bb6a70c3` (2026-09-21) was committed as the
evidence for `983ac5a4` (2026-09-24) and **does not describe that tree**.
It was measured three days earlier, against a binary that still had the
comprehension accumulator move `983ac5a4` removed. Two rows are inverted
against the commit it shipped with: it records `plcfrs compile_rc=1` where
that tree compiles it, and `sudoku2 compile_rc=0 stdout=NO` where that
tree fails to compile it. Both match a move-restored build exactly. The
sweep-measures-the-BINARY trap, in the form CLAUDE.md warns about.

**Every `stdout_differs` before `check__default__6c54e1fd` (2026-09-25)
is inflated**, `check__default__a09df260` and `check__default__4c77050e`
among them. issues/163's variance filter learned which lines a program
varies on by diffing TWO CPython runs, and two samples of a continuous
quantity can land on the same string — the filter then learns nothing and
a timing line is scored as a real difference. `confirm_stdout` now takes
a THIRD sample for exactly the programs a `NO` would be reported for.

Measured across the two runs that bracket the fix, on an otherwise
identical tree: **`stdout_differs` 10 → 6, `unverifiable` 3 → 5**, i.e.
**4 of 10 `NO` verdicts were sampling artifacts.**

| program | was | is | why |
| --- | --- | --- | --- |
| `sudoku2` | NO | **yes** | one `TIME %.2f` line; the other 5200 are byte-identical |
| `sieve` | NO | **yes** | `time:` lines only — `nprimes` was always correct |
| `pystone` | NO | **none** | all 11 lines are `benchmarks at N pystones/second` |
| `tictactoe` | NO | **none** | its entire output is one `TIME` line (the `sudoku5` case) |

`plcfrs` stays `NO` and is the control: its difference is
`usage: ./plcfrs` vs `usage: plcfrs.py`, i.e. `sys.argv[0]`, which is
deterministic and no amount of sampling excuses.

*(An earlier version of this note blamed the CPython cache for serving
the second run. It does not — the cache stores and restores both runs, so
a hit still carries two independent samples. The defect was the sample
COUNT. It also put the corrected figure at 8; the measurement found 6.)*

| key | date | result |
|---|---|---|
| `check__default__5afb1aa6+a9cc2eb2` | 2026-12-28 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2997/883=3.39 pratio=2.06 n=77 |
| `check__default__5b6cc010+dc7c3a8b` | 2026-12-27 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2997/883=3.39 pratio=2.06 n=77 |
| `check__default__0be1c2be+6c1ae1f4` | 2026-12-27 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2997/883=3.39 pratio=2.06 n=77 |
| `check__default__9cfa0e3d+c6950682` | 2026-12-27 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2997/883=3.39 pratio=2.06 n=77 |
| `check__default__238ed937+2becb4b5` | 2026-12-27 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2997/883=3.39 pratio=2.06 n=77 |
| `check__default__349a69eb+0c22d9e7` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2997/883=3.39 pratio=2.06 n=77 |
| `check__default__349a69eb+58f9ab59` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2997/883=3.39 pratio=2.06 n=77 |
| `check__default__3c1a949d+0c380459` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2997/883=3.39 pratio=2.06 n=77 |
| `check__default__7f6d15e7+f09d94d8` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2997/883=3.39 pratio=2.06 n=77 |
| `check__default__80abfa0c+d370492d` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2990/883=3.39 pratio=2.06 n=77 |
| `check__default__8683c4c0+1fc25d60` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2990/883=3.39 pratio=2.06 n=77 |
| `check__default__aaf9a28b+cfc13f01` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2990/883=3.39 pratio=2.06 n=77 |
| `check__default__cf4b27d1+5909090b` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2990/883=3.39 pratio=2.06 n=77 |
| `check__default__1cddc87f+752ad823` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__f80b0e0b+7daaacbe` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__517ba1d9+3f77c4d3` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__f54277f0+d656602e` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__147476e6+7a7a1480` | 2026-12-26 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__88570acd+31dd46a6` | 2026-12-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__35d5582f+0e94d4c9` | 2026-12-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__f091d1ee+68eb71ae` | 2026-12-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__6bb68c7f+aec02946` | 2026-12-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__0661eb47+6b2d8f28` | 2026-12-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__2e8856f0+62d65f91` | 2026-12-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__80e4adac+3bd5d5e2` | 2026-12-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__7b197910+ae23cd9f` | 2026-12-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__4d50adc6+52c940d4` | 2026-12-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__a9049ee5+405031f0` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__8dcd3ee6+06e5eb8a` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3087/891=3.46 pratio=2.11 n=77 |
| `check__default__8dcd3ee6+2a9d5c2e` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=22 cs/shapes=3098/892=3.47 pratio=2.12 n=77 |
| `check__default__419a6f87+a65eef12` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3085/892=3.46 pratio=2.12 n=77 |
| `check__default__89b84670+ea251963` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3085/892=3.46 pratio=2.12 n=77 |
| `check__default__381dd53b+a8f9c743` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3085/892=3.46 pratio=2.12 n=77 |
| `check__default__2faa39a0+6bca4855` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3085/892=3.46 pratio=2.12 n=77 |
| `check__default__2faa39a0+725f2d5d` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3085/892=3.46 pratio=2.12 n=77 |
| `check__default__2faa39a0+024cfd56` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3106/892=3.48 pratio=2.13 n=77 |
| `check__default__d32b2241+4726fca1` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__d32b2241+f1c0875e` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3079/892=3.45 pratio=2.11 n=77 |
| `check__default__97acc254+b13b0054` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__cf07251b+1984748c` | 2026-12-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__1352cfe7+619eda8a` | 2026-12-23 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__ff3e860e+eb20b86c` | 2026-12-23 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__66045480+212cf549` | 2026-12-23 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__fbda5163+44aa345c` | 2026-12-23 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3081/892=3.45 pratio=2.11 n=77 |
| `check__default__4e573f8a+34c03f4b` | 2026-12-23 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__4e573f8a+5f6750da` | 2026-12-23 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__83149cd6+78fa3b56` | 2026-12-23 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__a9e2b8db+a5596157` | 2026-12-23 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__fdf27b91+81129c80` | 2026-12-23 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__d22051b3+54c2bdf0` | 2026-12-22 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3078/892=3.45 pratio=2.11 n=77 |
| `check__default__b277615b+84b94fe7` | 2026-12-22 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3080/893=3.45 pratio=2.11 n=77 |
| `check__default__190bd743+19ab30bd` | 2026-12-22 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3077/893=3.45 pratio=2.11 n=77 |
| `check__default__30f23048+2f729c9a` | 2026-12-22 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3062/881=3.48 pratio=2.12 n=77 |
| `check__default__c9de1650+4961c91a` | 2026-12-22 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3062/881=3.48 pratio=2.12 n=77 |
| `check__default__d6a1895b+e5f76047` | 2026-12-22 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3062/881=3.48 pratio=2.12 n=77 |
| `check__IFA_PASS_LIMIT_200__e7fa3662+069bea86` | 2026-12-22 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3062/881=3.48 pratio=2.12 n=77 |
| `check__default__e7fa3662+5024f187` | 2026-12-22 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3062/881=3.48 pratio=2.12 n=77 |
| `check__default__e7fa3662+1d532daa` | 2026-12-21 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3062/881=3.48 pratio=2.12 n=77 |
| `check__default__efbd7b83+351dc657` | 2026-12-21 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=3062/881=3.48 pratio=2.12 n=77 |
| `check__default__5854641d+482711c5` | 2026-12-21 | programs=77 compile_fail=2 run_fail=0 stdout_differs=1 unverifiable=1 with_warnings=21 cs/shapes=2785/840=3.32 pratio=2.02 n=75 -- issues/226 (the formal walk stops at CreationSet content): othello3 and plcfrs were rc=137, the memory reaper during the -j16 compile; re-taken alone both compile (122 s / 5.3 GB, 18 s / 4.1 GB) and match CPython (only argv[0] and moves/sec differ). chaos `unverifiable` is its CPython timing. Otherwise identical to `check__default__479348ad+7b6a756e`. |
| `check__default__479348ad+7b6a756e` | 2026-12-20 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3062/881=3.48 pratio=2.12 n=77 -- issues/226 (the by-CreationSet partition, isinstance-tuple narrowing): identical per program to check__default__0e53eb84+719f70a7. |
| `check__default__0e53eb84+719f70a7` | 2026-12-20 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3062/881=3.48 pratio=2.12 n=77 -- after the issues/196 cleanup (temporary flags and probes deleted; the one-step per-receiver split default): identical per program to check__PYC_UNTAGGED_PERCS_1_PYC_ROUTENEWCS_0__0e53eb84+51d52b7d. |
| `check__PYC_UNTAGGED_PERCS_1_PYC_ROUTENEWCS_0__0e53eb84+51d52b7d` | 2026-12-19 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3062/881=3.48 pratio=2.12 n=77 |
| `check__default__0e53eb84+51d52b7d` | 2026-12-19 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3062/881=3.48 pratio=2.12 n=77 |
| `check__PYC_LLVM_1__1337ed7f+a65589cb` | 2026-12-14 | programs=77 compile_fail=2 run_fail=4 stdout_differs=1 unverifiable=0 with_warnings=19 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__1337ed7f+a65589cb` | 2026-12-14 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__6a0f901a+7d418bbe` | 2026-12-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=19 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__6a0f901a+7d418bbe` | 2026-12-13 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__75c4380d+0c9ae78e` | 2026-12-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=19 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__75c4380d+0c9ae78e` | 2026-12-13 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__082a486d+b3a4b1ea` | 2026-12-12 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=19 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__082a486d+b3a4b1ea` | 2026-12-12 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__082a486d+40e26111` | 2026-12-11 | programs=77 compile_fail=2 run_fail=1 stdout_differs=1 unverifiable=0 with_warnings=19 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__082a486d+40e26111` | 2026-12-11 | programs=77 compile_fail=0 run_fail=2 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__e2ed8409+9710c283` | 2026-12-10 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=19 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__e2ed8409+8d7d6638` | 2026-12-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__e2ed8409+d83e6e10` | 2026-12-10 | programs=77 compile_fail=1 run_fail=1 stdout_differs=1 unverifiable=0 with_warnings=19 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__e2ed8409+24656f68` | 2026-12-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__ca21c354+cb15af94` | 2026-12-10 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=19 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__ca21c354+cb15af94` | 2026-12-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__2a46080a+4151886d` | 2026-12-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__2a46080a+4151886d` | 2026-12-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__a79c6d12+1ecb1213` | 2026-12-10 | programs=77 compile_fail=3 run_fail=2 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__a79c6d12+3de96a8c` | 2026-12-10 | programs=77 compile_fail=0 run_fail=1 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__ea497129+6f536d5f` | 2026-12-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__ea497129+d26170a9` | 2026-12-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__f61ac695+f5b6317c` | 2026-12-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__f61ac695+f5b6317c` | 2026-12-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__PYC_LLVM_1__f61ac695+47813aa2` | 2026-12-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__f61ac695+47813aa2` | 2026-12-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__362ab246+22b850ed` | 2026-12-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__362ab246+2431d58f` | 2026-12-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3102/881=3.52 pratio=2.14 n=77 |
| `check__default__3e8ab9f0+aff69568` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3104/882=3.52 pratio=2.14 n=77 |
| `check__default__3e8ab9f0+09ca07be` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3181/956=3.33 pratio=2.09 n=77 |
| `check__default__d5e9d6e6+01d3955e` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__d5e9d6e6+3ef63049` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__0486d155+3106fd6a` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__0486d155+9902e2f4` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__PYC_HOISTCONF_1__8c95a691+1b2d205c` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__8c95a691+1b2d205c` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__PYC_HOISTCONF_1__a066b073+1fabdd08` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__a066b073+1fabdd08` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__PYC_HOISTCONF_1__274590eb+b57a868e` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__274590eb+b57a868e` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__PYC_HOISTCONF_1__a168e814+6d24f780` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__a168e814+6d24f780` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__PYC_HOISTCONF_1__1683507a+1da0290e` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__1683507a+1da0290e` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__PYC_HOISTCONF_1__9492e22b+216c5764` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__9492e22b+216c5764` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__PYC_HOISTCONF_1__6123aa08+40d9b435` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__6123aa08+40d9b435` | 2026-12-09 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__PYC_HOISTCONF_1__508e9f8b` | 2026-12-08 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__ad050d8f+2e7abf4f` | 2026-12-08 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__ad050d8f+153df6d7` | 2026-12-08 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3072/883=3.48 pratio=2.15 n=77 |
| `check__default__ad050d8f+f8634daf` | 2026-12-08 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=23 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__9e5ebb01+60f0f3fc` | 2026-12-08 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__cc7fbb55+0c52ed05` | 2026-12-08 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__31f2a76e+28e7544d` | 2026-12-08 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__90178e10+60cba375` | 2026-12-08 | programs=77 compile_fail=0 run_fail=1 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__90178e10+897e62f0` | 2026-12-08 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3077/882=3.49 pratio=2.15 n=77 |
| `check__default__1cab988b` | 2026-12-06 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__PYC_UNTAGGED2_1__0455b8b5+75f20baa` | 2026-12-06 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__PYC_UNTAGGED2_0__0455b8b5+75f20baa` | 2026-12-06 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__fe901312+cc0b2014` | 2026-12-06 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__b14a36f1+123b1ab0` | 2026-12-06 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3069/882=3.48 pratio=2.15 n=77 |
| `check__default__884d1ad5+9b4afeed` | 2026-12-06 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3069/882=3.48 pratio=2.15 n=77 |
| `check__default__f5386706+514be868` | 2026-12-06 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3070/882=3.48 pratio=2.15 n=77 |
| `check__default__49812041+51ea72c3` | 2026-12-05 | programs=77 compile_fail=0 run_fail=3 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3070/882=3.48 pratio=2.15 n=77 |
| `check__default__fb2877c4+08f1e325` | 2026-12-05 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3070/882=3.48 pratio=2.15 n=77 |
| `check__default__de6d444a+b13038f7` | 2026-12-05 | programs=77 compile_fail=0 run_fail=3 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3070/882=3.48 pratio=2.15 n=77 |
| `check__PYC_UNSET_0__f4f91139+0d39eac9` | 2026-12-05 | programs=77 compile_fail=0 run_fail=3 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__f4f91139+0d39eac9` | 2026-12-05 | programs=77 compile_fail=0 run_fail=4 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3070/882=3.48 pratio=2.15 n=77 |
| `check__default__4e74d0ea+64b8d1c3` | 2026-12-04 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__6c1bfc55+73431b23` | 2026-12-04 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__bb49a829+613ab9b6` | 2026-12-04 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__f3c5e32d+5e995080` | 2026-12-04 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__f3c5e32d+df43bd23` | 2026-12-04 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__11b8ce6b+58ecd7a9` | 2026-12-04 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3071/882=3.48 pratio=2.15 n=77 |
| `check__default__723d448d+75451d94` | 2026-12-04 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3082/882=3.49 pratio=2.16 n=77 |
| `check__default__00ab22da+59c27c79` | 2026-12-03 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3072/881=3.49 pratio=2.15 n=77 |
| `compile__default__52efa4e0+f5c5d136` | 2026-12-03 | programs=77 compile_fail=0 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=22 cs/shapes=3080/881=3.50 pratio=2.16 n=77 |
| `check__default__52efa4e0+251c7f9d` | 2026-12-03 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3157/926=3.41 pratio=2.10 n=77 |
| `check__default__32acb9c9` | 2026-11-29 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3080/881=3.50 pratio=2.16 n=77 |
| `check__default__90c4aa50+33d66f50` | 2026-11-27 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3086/881=3.50 pratio=2.16 n=77 |
| `check__default__90c4aa50` | 2026-11-27 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3098/880=3.52 pratio=2.16 n=77 |
| `check__PYC_SOSTARGETS_2__799183aa+7174753f` | 2026-11-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=9 with_warnings=22 cs/shapes=3072/882=3.48 pratio=2.15 n=77 (stdout column re-derived after the macOS vary_script fix, ifa/196) |
| `check__default__799183aa+7174753f` | 2026-11-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=9 with_warnings=22 cs/shapes=3112/882=3.53 pratio=2.17 n=77 (stdout column re-derived after the macOS vary_script fix, ifa/196) |
| `check__default__f2b1544d+8c6f33fe` | 2026-11-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3112/882=3.53 pratio=2.17 n=77 |
| `check__default__5499f7f7+7e701eac` | 2026-11-25 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3112/882=3.53 pratio=2.17 n=77 |
| `check__default__6b970e6b+c656d7e3` | 2026-11-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3120/883=3.53 pratio=2.17 n=77 |
| `check__default__bbce7f9f+b11efc73` | 2026-11-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3120/883=3.53 pratio=2.17 n=77 |
| `check__default__bbce7f9f+e1bf1974` | 2026-11-24 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3102/874=3.55 pratio=2.17 n=76 |
| `check__default__c58b051a+a90a2485` | 2026-11-24 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3114/883=3.53 pratio=2.17 n=77 |
| `check__default__b77498e0` | 2026-11-23 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3082/878=3.51 pratio=2.16 n=77 |
| `check__default__b4218032+d403b5ac` | 2026-11-22 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3082/878=3.51 pratio=2.16 n=77 |
| `check__default__a3d11f7f+a50dc85c` | 2026-11-22 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=22 cs/shapes=3082/878=3.51 pratio=2.16 n=77 |
| `check__default__6a670db2+0f4a6d83` | 2026-11-22 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3021/872=3.46 pratio=2.14 n=77 |
| `check__default__93724ae1` | 2026-11-21 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3025/872=3.47 pratio=2.14 n=77 |
| `check__default__f430bd66+8a134d9c` | 2026-11-21 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3025/872=3.47 pratio=2.14 n=77 |
| `check__default__020ede00+4ce3adec` | 2026-11-20 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2791/812=3.44 pratio=2.34 n=77 |
| `check__default__5ad2dc46+f9726c92` | 2026-11-20 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2791/812=3.44 pratio=2.34 n=77 |
| `check__default__5ad2dc46+03b2a253` | 2026-11-20 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2791/812=3.44 pratio=2.34 n=77 |
| `check__default__ce537989+8714296f` | 2026-11-19 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__default__d3c93d16+35a20895` | 2026-11-19 | programs=77 compile_fail=0 run_fail=1 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__default__9b95fc1a+c933c9ae` | 2026-11-19 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__default__d7cffe7d+786ca7ab` | 2026-11-19 | programs=77 compile_fail=0 run_fail=3 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__PYC_LLVM_1__b8f19ce6+64aba741` | 2026-11-18 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__default__b8f19ce6+49905899` | 2026-11-18 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__PYC_LLVM_1__ad72ad31+2a323769` | 2026-11-18 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__default__ad72ad31+54ab4ec7` | 2026-11-18 | programs=77 compile_fail=0 run_fail=1 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__default__77ec9889+ca9a81bc` | 2026-11-18 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__default__4c3220b7+ce9d4a40` | 2026-11-18 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__PYC_LLVM_1__19a71648+e06aaf32` | 2026-11-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__default__c7badb43+dc450f88` | 2026-11-14 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__default__a3134327+c2ee613f` | 2026-11-14 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__default__328f0b12+ccf15f37` | 2026-11-14 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__PYC_LLVM_1__328f0b12+ccf15f37` | 2026-11-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `check__default__328f0b12+d7246212` | 2026-11-13 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 |
| `compile__IFA_STANDING_2__a5860b47+69628639` | 2026-11-11 | programs=77 compile_fail=0 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 -- ifa/207 standing dispatch check mode with the unused-send cutoff: 65 682 predictions, 0 mismatches |
| `compile__IFA_ARGINVERT_2__a5860b47+69628639` | 2026-11-11 | programs=77 compile_fail=0 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 -- ifa/208 item 2 check mode: 280 597 inverted calls, 243 184 388 members compared with the walk, 0 mismatches |
| `compile__IFA_ARGINVERT_0_IFA_STANDING_0__a5860b47+69628639` | 2026-11-11 | programs=77 compile_fail=0 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 -- ifa/208 item 2, both off on the same binary: generated C byte-identical to the default on all 77 programs |
| `check__default__a5860b47+69628639` | 2026-11-11 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 -- ifa/208 item 2: argument inversion (IFA_ARGINVERT) and standing dispatch (IFA_STANDING) on by default, stale sym_match_cache entry fixed: every column equals check__default__a5860b47+13c0efd6 on all 77; compile phase 182 s to 149 s, othello3 176 s to 143 s at -j32 |
| `check__default__a5860b47+13c0efd6` | 2026-11-11 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 -- ifa/208 item 1, controlling_ifs answered from its one backward walk (ac_encode 54.7 s to 4.2 s, doom 26.5 s to 9.2 s); also the first sweep with the ctypes subset (issues/188): every column equals check__default__6209a4c6+5b838f16 on all 77 |
| `check__default__6209a4c6+5b838f16` | 2026-11-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 -- ifa/186 inside FA (std::sort for qsort_by_id, hashed call index, type_diff_all against one member set): every column equals check__default__61d11baa+62bfc8eb on all 77; othello3 compile 180 s -> 170 s, sweep 405 s -> 390 s |
| `check__default__61d11baa+62bfc8eb` | 2026-11-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 -- ifa/186 after-FA stages (inlining's CFG check, blind-cast note, forward_live): every column equals check__default__0b55bb75+ae4581cf on all 77; othello3 compile 352 s -> 180 s, sweep 593 s -> 405 s |
| `check__default__0b55bb75+ae4581cf` | 2026-11-10 | programs=77 compile_fail=0 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 -- ifa/207 verdict-key collapse in find_best_matches: every column equals check__default__56c21a33+56b2ee1a on 76 programs; othello3 compiles (352 s), runs and matches CPython for the first time |
| `compile__IFA_VKCOLLAPSE_2__0b55bb75+ae4581cf` | 2026-11-10 | programs=77 compile_fail=1 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 -- ifa/207: collapse check mode, 776 467 full matches compared with the old key, 0 mismatches (othello3 reaches the cap in this mode) |
| `check__default__56c21a33+56b2ee1a` | 2026-11-10 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 -- ifa/207 landed (hashed match cache, unchanged-dispatch memo, witness rule): every column equals check__default__5fa6edcc+a866b08f on 76 programs; othello3 now finishes FA and prints counts (n=77) but still hits the cap at -j32 |
| `compile__IFA_DISPMEMO_2__56c21a33+56b2ee1a` | 2026-11-10 | programs=77 compile_fail=1 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=21 cs/shapes=2789/811=3.44 pratio=2.34 n=77 -- ifa/207: witness check mode, 1 253 818 answers checked against the matcher, 0 mismatches |
| `compile__GC_INITIAL_HEAP_SIZE_262144__5fa6edcc+a866b08f` | 2026-11-10 | programs=77 compile_fail=1 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=21 cs/shapes=2664/798=3.34 pratio=2.27 n=76 |
| `check__default__5fa6edcc+a866b08f` | 2026-11-10 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2664/798=3.34 pratio=2.27 n=76 |
| `check__IFA_FA_INLINE_0__d57c13bb+fcb3e59c` | 2026-11-08 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2664/798=3.34 pratio=2.27 n=76 -- ifa/203: mid-FA inlining off; verdicts and ess/css totals identical to check__default__0b9265ba+0048dc1a (it makes 0 decisions) |
| `check__PYC_LLVM_1__0b9265ba+7dffc5df` | 2026-11-08 | programs=77 compile_fail=2 run_fail=3 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=2664/798=3.34 pratio=2.27 n=76 -- ifa/196 landed: verdicts identical to check__PYC_LLVM_1__4ab937b3+0205962a |
| `check__default__0b9265ba+0048dc1a` | 2026-11-08 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2664/798=3.34 pratio=2.27 n=76 -- ifa/196 landed (demand-free SETTER splits declined, callee dispatch clause): identical to check__PYC_SETTERDEMAND_1__0b9265ba+361322cd in every column |
| `check__default__0b9265ba+8bb88384` | 2026-11-08 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/196 same-binary baseline for the mode-6 A/B |
| `check__PYC_SETTERDEMAND_6__0b9265ba+8bb88384` | 2026-11-08 | programs=77 compile_fail=5 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2638/798=3.31 pratio=2.25 n=76 -- ifa/196 experiment, mode 6 (one-contour members not counted, None dispatch not counted, content walk skips the split CS): go fixed, but dijkstra2 plcfrs pylife sunfish fail; not landed |
| `check__default__0b9265ba+361322cd` | 2026-11-07 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/196 same-binary baseline for the SETTERDEMAND A/B |
| `check__PYC_SETTERDEMAND_1__0b9265ba+361322cd` | 2026-11-07 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2664/798=3.34 pratio=2.27 n=76 -- ifa/196 experiment, demand-free SETTER splits declined: every verdict identical to check__default__0b9265ba+361322cd, ess/css down in 11 programs, up in none |
| `check__PYC_NOSETTER_1__0b9265ba+c9077403` | 2026-11-07 | programs=77 compile_fail=12 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=16 cs/shapes=2406/755=3.19 pratio=2.18 n=74 -- ifa/196 probe: the SETTER stage off; 11 more compile failures (bh dijkstra2 doom mastermind2 plcfrs pygasus pylife quameon sudoku2 sudoku4 sunfish), go not among them |
| `check__PYC_LLVM_1__4ab937b3+0205962a` | 2026-11-07 | programs=77 compile_fail=2 run_fail=3 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/102 steps 3+5 (None-only getter raises; dispatch coverage check): identical to check__PYC_LLVM_1__90c9b3d0+d892b4c2 per program in every column |
| `check__default__4ab937b3+0205962a` | 2026-11-07 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/102 steps 3+5 (None-only getter raises; dispatch coverage check): identical to check__default__90c9b3d0+f3d1ce25 per program in every column |
| `check__PYC_LLVM_1__90c9b3d0+d892b4c2` | 2026-11-07 | programs=77 compile_fail=2 run_fail=3 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/102 step 6 (convert_NOTYPE_to_void deleted): identical to check__PYC_LLVM_1__04baeca8+f4c07c87 per program in every column |
| `check__default__90c9b3d0+f3d1ce25` | 2026-11-07 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/102 step 6 (convert_NOTYPE_to_void deleted): identical to check__default__87924498+01c0f4aa per program in every column |
| `check__PYC_LLVM_1__04baeca8+f4c07c87` | 2026-11-07 | programs=77 compile_fail=2 run_fail=3 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/102 step 4 (LLVM stops emitting FA-dead regions): identical to check__PYC_LLVM_1__87924498+01c0f4aa per program in every column |
| `check__PYC_LLVM_1__87924498+01c0f4aa` | 2026-11-07 | programs=77 compile_fail=2 run_fail=3 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/102 steps 1-2 (nine traps refused, C unresolved-if guard on live IFs): identical to check__PYC_LLVM_1__966472ad+e55772bf per program in every column but bh, rc=124 -> 0 (contention near the cap, as recorded there) |
| `check__default__87924498+01c0f4aa` | 2026-11-07 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/102 steps 1-2: identical to check__default__10c5f2f6+d9550405 per program in every column |
| `check__PYC_LLVM_1__966472ad+e55772bf` | 2026-11-07 | programs=77 compile_fail=2 run_fail=4 stdout_differs=1 unverifiable=0 with_warnings=18 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/200 A6: first -b check sweep; compile columns = compile__PYC_LLVM_1__10c5f2f6+fcd91a5f; the 4 run-fails are rc=124 near the cap under contention (alone: bh 69s, chaos 110s, path_tracing 107s, rubik2 104s; HEAD -b bh 76s, chaos 114s) |
| `compile__PYC_LLVM_1__10c5f2f6+fcd91a5f` | 2026-11-07 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=18 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/206 step 2 (concrete tags, tag-tested union reads): identical to eb635d2a+4653f5e1 per program; softrender compiles again |
| `check__default__10c5f2f6+d9550405` | 2026-11-07 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76 -- ifa/206 step 2: identical to eb635d2a+23d143af per program in every column (softrender back to compiles-and-matches; othello2 NO and othello3 refusal pre-existing) |
| `compile__PYC_LLVM_1__10c5f2f6+3024dcfb` | 2026-11-07 | programs=77 compile_fail=3 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=17 cs/shapes=2670/798=3.35 pratio=2.27 n=76 |
| `check__default__10c5f2f6+3024dcfb` | 2026-11-07 | programs=77 compile_fail=2 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=20 cs/shapes=2670/798=3.35 pratio=2.27 n=76 |
| `compile__PYC_LLVM_1__eb635d2a+4653f5e1` | 2026-11-06 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=18 cs/shapes=2670/798=3.35 pratio=2.27 n=76 |
| `check__default__eb635d2a+23d143af` | 2026-11-06 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76 |
| `check__default__dffcdab6+83753197` | 2026-10-18 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76  -- the LLVM-backend LTO, nsw/noundef and `_CG_hash_mix` commits (ba13dddc, dffcdab6). -R. Versus `check__default__4d1e5d39+4c13869d`: every compile, warning, run and stdout verdict identical; contours move by 1-5 ess / 0-1 css on 8 programs (adatron, dijkstra, mastermind2, rubik2, softrender, sudoku1, sudoku5, tictactoe), from the hash helper replacing inline arithmetic in list/tuple `__hash__`. |
| `check__default__4d1e5d39+4c13869d` | 2026-10-17 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76  -- ifa/124: a primitive type clone takes its builtin's C name (`_CG_list`/`_CG_tuple`, was `_CG_any`). -R. Versus `check__default__d84aea97+38ad5631`: identical in all 77 rows and every column. |
| `check__PYC_OVERWRITE_0__d84aea97+38ad5631` | 2026-10-17 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76  -- ifa/191 direction 2 OFF (same binary as the row below). -R. |
| `check__default__d84aea97+38ad5631` | 2026-10-17 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76  -- ifa/191 direction 2 (a None store never read before its overwrite does not flow into the field). -R. Versus the PYC_OVERWRITE=0 row above and `check__default__cfce7227+5071387a`: identical in all 77 rows and every column, as the census predicted (no corpus program has a qualifying store). |
| `compile__default__e05f62b5+e5287435` | 2026-10-16 | programs=77 compile_fail=1 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76  -- ifa/147 oracle: HEAD plus 40 dead getenv-gated helpers in fa.cc, built and swept in a scratch worktree. Versus `compile__default__e05f62b5+83753197`: identical in all 77 rows and every column. |
| `compile__default__e05f62b5+83753197` | 2026-10-16 | programs=77 compile_fail=1 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76  -- ifa/147: the main binary for the dead-code oracle above. |
| `check__default__cfce7227+5071387a` | 2026-10-16 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76  -- issues/183 with the pisang edit (an unreachable fall-off after `unfixed`'s loop raises). -R. Versus `check__default__82ca40fa+813b1a1e`: only pisang differs, 375/1096 -> 352/1083 ess/css, still compiles and runs; CPython times out on it, so stdout was compared by hand and matches. |
| `check__default__cfce7227+7a628085` | 2026-10-16 | programs=77 compile_fail=2 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2673/799=3.35 pratio=2.27 n=76  -- issues/183 check only (a {None, scalar} operator operand is a BOXING demand), no corpus edit. Versus `check__default__82ca40fa+813b1a1e`: only pisang differs, now refused (compile_rc 1; its None is unreachable but genuine). |
| `check__default__82ca40fa+813b1a1e` | 2026-10-16 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2673/799=3.35 pratio=2.27 n=76  -- issues/181 (every decorated generator gets its return/send cell and generator-object wrapper). -R. Versus `check__default__7d425388+c45e758b`: identical in every column, ess and css included; no corpus program has a decorated generator. |
| `check__default__7d425388+c45e758b` | 2026-10-16 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2673/799=3.35 pratio=2.27 n=76  -- issues/178 (dict(x) / d.update(x) dispatch on x: a mapping copies its items, anything else is pairs). -R. Versus `check__default__0e65aa3e+59ad4f41`: every compile, warning and stdout verdict identical; -1 ess / +244 css, a +3 css floor on 65 programs from the new library code, rdb +20. |
| `check__default__0e65aa3e+59ad4f41` | 2026-10-16 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76  -- issues/172 #1 (a generator's send value typed per generator through a cell; the prime-then-send(int) idiom keeps a flagged permissive zero; provably_constant_isinstance no longer folds on a partial edge set). -R. Versus `check__default__bdefc172+0dfb3ecc`: every compile, warning and stdout verdict identical; +20 ess / +10 css; that sweep's three load timeouts (chaos, rubik2, tonyjpegdecoder) run clean here. |
| `check__default__bdefc172+0dfb3ecc` | 2026-10-15 | programs=77 compile_fail=1 run_fail=3 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76  -- issues/168 (a computed format converts its arguments through __str__ by dispatch; an analysis-constant format renders a number at %s). Versus `check__default__bf54cb21+bebed088`: every compile verdict, warning count and stdout verdict identical; +2 ess / +47 css (the new library methods). chaos, rubik2 and tonyjpegdecoder hit the 120 s run cap under outside load (load average 14-17, headless Chrome): alone, chaos 87 s and rubik2 97 s pass; tonyjpegdecoder's generated C is identical to HEAD's apart from numbering, so its timeout is load, not the change. |
| `check__default__bf54cb21+bebed088` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- issues/173 #1 (an isinstance no run-time tag can answer is refused, not folded to False). Versus `check__default__d617c349+ae55c761`: every verdict, warning count, ess and css identical; chaos's earlier load timeout is gone (rc 0). No corpus program reaches the new refusal. |
| `check__default__d617c349+ae55c761` | 2026-10-15 | programs=77 compile_fail=1 run_fail=1 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- issues/041 (time.sleep, socket.gethostname real) and 043 (slice augmented assignment). -R. Versus `check__default__6ac83790+4ec9875b` (a different build): verdicts and warnings identical except chaos, a run timeout under load (78 s alone, cap 120); 7 programs importing time +4-5 ess / +13-16 css. |
| `check__default__6ac83790+4ec9875b` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- issues/176 (int/float of a string validate and raise) and 125 (object.__contains__). -R. Versus `check__default__ea9a60bc+23598ae4` (a different build): every verdict and warning identical; +463 ess / +981 css (a +5 css floor per program from the new library code); compile 2414 -> 2411 s. |
| `check__PYC_CSBACKTRACK_0__e92568f3+2afef579` | 2026-10-15 | programs=77 compile_fail=2 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2664/798=3.34 pratio=2.27 n=76 -- ifa/129 (152 coverage): same binary as `check__default__ea9a60bc+23598ae4`. plcfrs fails to compile without backtracking; the other 76 unchanged. Still load-bearing. |
| `check__default__ea9a60bc+23598ae4` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/134: content-to-writers step default, flag deleted. -R. Versus `check__PYC_CONSTCS_1__ea9a60bc+4d3e2e96`: every column identical on all 77. |
| `check__PYC_CONSTCS_1__ea9a60bc+4d3e2e96` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/134: refined (pure int/float violations excluded), same binary as `check__default__ea9a60bc+4d3e2e96`. Every column identical on all 77; fixes tests/record_member_shared_constructor.py. Made default. |
| `check__default__ea9a60bc+4d3e2e96` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/134 baseline for the refined PYC_CONSTCS. Identical to `a2da5f5f`. |
| `check__PYC_CONSTCS_1__ea9a60bc+1db79c33` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/134: CONST_DEMAND follows content to its writers, first form, same binary as `a2da5f5f`. No verdict or warning change; +323 ess / +397 css on 12 programs, all from int/float violations. Refined. |
| `check__default__ea9a60bc+a2da5f5f` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/134 baseline for PYC_CONSTCS (first form). Identical to `check__default__e5e16b23+c2f1f67e`. |
| `check__default__e5e16b23+c2f1f67e` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/146: PYC_RETDEMAND deleted; off-by-default inventory empty. -R. Versus `check__default__93084d1d+5b174598`: every column identical on all 77. |
| `check__PYC_RETDEMAND_1__e5e16b23+83753197` | 2026-10-15 | programs=77 compile_fail=1 run_fail=1 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2676/799=3.35 pratio=2.26 n=76 -- ifa/157 (3): same binary as `check__default__93084d1d+5b174598`. No verdict gained; plcfrs +227 ess / +506 css; chaos run timeout is load (77 s vs 78 s alone). |
| `check__default__93084d1d+5b174598` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- PYC_TYPEMOVE deleted (kept as IFA_DBG_TYPEMOVE probe). -R. Versus `check__default__93084d1d+7369cc63`: every column identical on all 77. |
| `check__PYC_TYPEMOVE_2__93084d1d+db3ef0c6` | 2026-10-15 | programs=77 compile_fail=1 run_fail=1 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/157 (4): same binary as `check__default__93084d1d+7369cc63`. Contours and warnings identical on all 76; tonyjpegdecoder run timeout is load (C byte-identical, 96 s alone). +6.7% compile time; deleted. |
| `check__PYC_TYPEMOVE_1__93084d1d+db3ef0c6` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/157 (4): same binary as `check__default__93084d1d+7369cc63`. Every column identical; deleted. |
| `check__default__93084d1d+7369cc63` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- PYC_SLOTARITY deleted, TYPEMOVE modes 1/2 built. -R. Versus `check__default__e254f017+34ca222e`: every column identical on all 77. |
| `check__PYC_SLOTARITY_1__93084d1d+83753197` | 2026-10-15 | programs=77 compile_fail=2 run_fail=0 stdout_differs=2 unverifiable=0 with_warnings=21 cs/shapes=2672/799=3.34 pratio=2.23 n=76 -- ifa/132/146: PYC_SLOTARITY, same binary as `check__default__e254f017+34ca222e`. Lost chull (compile) and loop (garbage output), gained nothing; deleted. |
| `check__default__e254f017+34ca222e` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/146 MEASURE batch deleted (nine levers). -R. Versus `check__default__e254f017+3d4e01a4`: every column identical on all 77. |
| `check__PYC_CONFNIL_1__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_SIZEOF_VIOL_2__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=49 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=11 cs/shapes=1258/445=2.83 pratio=2.03 n=51 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_SIZEOF_VIOL_1__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=7 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=20 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_ESDEFS1_1__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_CONFDEMAND_3__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=76 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=0 cs/shapes=1350/479=2.82 pratio=2.05 n=48 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_CONFDEMAND_2__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=76 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=0 cs/shapes=1324/466=2.84 pratio=2.03 n=47 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_CONFDEMAND_1__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=76 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=0 cs/shapes=1472/470=3.13 pratio=2.25 n=46 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_CSSLOTDEMAND_1__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=2 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2706/771=3.51 pratio=2.39 n=75 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_ELEMSETTER_1__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_CSMEMBER_2__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3113/799=3.90 pratio=2.63 n=76 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_CSMEMBER_1__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=3113/799=3.90 pratio=2.63 n=76 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_VIOLCS_3__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2783/799=3.48 pratio=2.36 n=76 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_VIOLCS_2__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_VIOLCS_1__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_ESRECV_2__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=2 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=20 cs/shapes=2675/799=3.35 pratio=2.26 n=76 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__PYC_ESRECV_1__e254f017+dcb2b1b0` | 2026-10-15 | programs=77 compile_fail=2 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=20 cs/shapes=2675/799=3.35 pratio=2.26 n=76 -- ifa/146 MEASURE arm, same binary as `check__default__e254f017+3d4e01a4`; no program gained, so the lever was deleted. |
| `check__default__e254f017+3d4e01a4` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/146 DELETE batch (the inventory's DELETE rows, ~1,400 lines). -R. Versus `check__default__4f0de62f+913fcfe1`: every column identical on all 77. |
| `check__default__4f0de62f+913fcfe1` | 2026-10-15 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 |
| `check__default__5fbbab3f+50288b47` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/130 A1: inherited attributes resolve by the C3 MRO (prototype copy, data shadows a method in selector dispatch, MRO tie-break in subsumes_arg). -R. Versus `check__default__3e5d6ac1+3e52bf31`: every column identical on all 77. |
| `check__default__3e5d6ac1+3e52bf31` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/130 A3: class tags per class family (`cg_tag_name`), not per name. -R. Versus `check__default__d80ebc9e+ae99302a`: every column identical on all 77. |
| `check__default__d80ebc9e+ae99302a` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- issues/169: local classes closure-converted in the frontend; if1_fixup_nesting runs outermost first. -R. Versus `check__default__ee17b89c+e62d82bd`: every column identical on all 77. |
| `check__default__ee17b89c+e62d82bd` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- issues/103 closed: undefined names in a call's first argument are reported (`build_syms` arglist case), unknown keywords in CPython's words. -R. Versus `check__default__45e73015+faad267c`: every column identical on all 77. |
| `check__default__45e73015+faad267c` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/121: dispatch-arm plans (a class-tag arm calls the site's clone unless its slot provably holds it; argument-chosen clones warned). -R. Versus `check__default__45e73015+6a18af72`: every verdict identical; warns fysphun 5 -> 6, softrender 7 -> 11. |
| `check__default__45e73015+6a18af72` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/121: inlining clears a converted send's call entry (exact liveness before codegen); clone equivalence computed before codegen, required by every candidate collapse. -R. Versus `check__default__b908709e+a279682e`: every column identical on all 77. |
| `check__default__b908709e+a279682e` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/120: value unions interned (`intern_sum`), plus the `IFA_DBG_SUMAUDIT` and `IFA_DBG_DISPATCHORIGIN` probes (debug only). -R. Versus `check__default__b908709e+a70a805b`: every column identical on all 77. Corpus-wide direct calls 37,245 -> 37,154 (measured separately; dynamic and null-tested unchanged). |
| `check__default__b908709e+a70a805b` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/102: `{list, tuple}` layout dispatch (`_CG_TUPLE_DYNAMIC` header bit, `poly_dispatch_layout_plan`). -R. Versus `check__default__68c8b0c3+c646815d`: every column identical on all 77 (no corpus program had a `{list, tuple}` send). |
| `check__default__b908709e+5e71fe64` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- intermediate arm of the layout dispatch, before it declined sends with one non-None candidate (genetic2 and mwmatching took a needless header test; columns identical). |
| `check__default__68c8b0c3+c646815d` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/102: `len` of a str/bytes constant folds; `bytearray(n)` types its elements; an unresolvable send is refused in every mode (`codegen_unresolved_send`). -R. Versus `check__default__4e218622+37947902`: every verdict and warning count identical on all 77, and NO program refused by the new rule; `matching function not found` stubs in the generated C 4 -> 0 (softrender); ess +1 doom, -1 softrender; css +1 doom, softrender, sokoban. |
| `check__default__4e218622+37947902` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- issues/177 (int literals past int64 warned / refused) and the stdout triage: `NAME.vary` ignore lists for circle, hq2x, mastermind2, sieve, and `circle_check.py`. -R. Versus `check__default__c3ea9eb3+3c8fdc66`: circle, hq2x, mastermind2 stdout NO -> yes; othello2 warns 0 -> 4 (its four 64-bit mask literals); every other column identical on all 77. othello2 is the one remaining stdout difference. |
| `check__default__4e218622+f43f719a` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=2 unverifiable=0 with_warnings=20 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- intermediate arm of the stdout triage, before `sieve.vary` and before the literal warning used the counted `: warning:` form. sieve read NO here only because its `time:` lines differed, which is why it got a `.vary` too. |
| `check__default__c3ea9eb3+3c8fdc66` | 2026-10-14 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/190: `Exception` derives from `BaseException` (`__pyc__/08_exception.py`). -R. Versus `check__default__4697b7c4+a77008dd`: every verdict and warning count identical on all 77; css -3 on every program (-228), ess -1 on the 7 with the unhandled-exception printer. |
| `check__default__4697b7c4+a77008dd` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/190: nil-receiver dispatch fix (codegen only). -R. Versus `+3981dab9`: verdicts, warnings and contours identical on all 77. |
| `check__default__185a9936+3981dab9` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2669/799=3.34 pratio=2.27 n=76 -- ifa/146: SETTER_OF_SETTER on demand, with the unresolved-dispatch clause (landed). -R. Versus `+aac86e9b` default: verdicts and warnings identical on all 77; ess 28,921 -> 28,893, css 112,538 -> 112,518. |
| `check__PYC_SOSDEMAND_3__185a9936+aac86e9b` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2649/799=3.32 pratio=2.25 n=76 -- same binary as the default row below: demand-backtracked without the dispatch clause. -R. Verdicts identical; ess 28,921 -> 28,542; fails tests/splitter_setter_of_setter (dynamic=2). |
| `check__default__185a9936+aac86e9b` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2671/799=3.34 pratio=2.27 n=76 |
| `check__PYC_SOSDEMAND_2__185a9936+927e6d63` | 2026-10-13 | programs=77 compile_fail=5 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2633/799=3.30 pratio=2.24 n=76 -- member irrepresentable only: loses dijkstra2, plcfrs, pylife, sunfish. |
| `check__PYC_SOSDEMAND_1__185a9936+927e6d63` | 2026-10-13 | programs=77 compile_fail=5 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2635/799=3.30 pratio=2.24 n=76 -- member is a union (a fact): loses the same four. |
| `check__default__185a9936+927e6d63` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2671/799=3.34 pratio=2.27 n=76 |
| `check__PYC_SPLITEDGESFAN_1__9f6150ae+aa1a63cd` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2671/799=3.34 pratio=2.27 n=76 -- same binary as the row above, old fan restored by a temporary switch (since deleted). -R. |
| `check__default__9f6150ae+aa1a63cd` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2671/799=3.34 pratio=2.27 n=76 -- ifa/146: bound plus futile-only attempt count (landed). -R. Versus the fan row below, same binary: verdicts and warnings identical on all 77; ess 28,919 -> 28,921, css 112,539 -> 112,538. |
| `check__PYC_VIOLATTEMPTS_0__9f6150ae+82b7d577` | 2026-10-13 | programs=77 compile_fail=2 run_fail=2 stdout_differs=4 unverifiable=0 with_warnings=19 cs/shapes=2671/800=3.34 pratio=2.26 n=76 -- same binary, bound with NO attempt cap: richards fixed, softrender's genuine int/float rows run to the pass limit and are refused. Hence the futile-only count. |
| `check__PYC_SPLITEDGESFAN_1__9f6150ae+82b7d577` | 2026-10-13 | programs=77 compile_fail=1 run_fail=2 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2671/799=3.34 pratio=2.27 n=76 -- same binary, old per-CreationSet fan. Its chaos/chess rc=124 are near-cap run timeouts (no -R). |
| `check__default__9f6150ae+82b7d577` | 2026-10-13 | programs=77 compile_fail=2 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=19 cs/shapes=2671/799=3.34 pratio=2.27 n=76 -- ifa/146 split_edges two-group bound, raw attempt cap of 2: richards refused (`h.workInAdd` sees IdleTaskRec). |
| `check__PYC_NOMARKSETTER_1__7b644df7+6900e5ef` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2671/799=3.34 pratio=2.27 n=76 -- ifa/146 D: MARK_SETTER off. Same binary as the row above (tree key differs only by an issue-doc edit between arms): verdicts and warnings identical on all 77; ess 31,094 -> 28,921 (-7.0%), css 120,841 -> 112,539 (-6.9%), compile wall 2,590 -> 2,279 s. Stage and mark scaffolding deleted. |
| `check__default__7b644df7+0f0a43ce` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2735/799=3.42 pratio=2.31 n=76 -- ifa/146 D A/B baseline: route 4 demand-only, MARK_SETTER on. |
| `check__PYC_CSDEMANDONLY_1__7b644df7+14447c89` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2735/799=3.42 pratio=2.31 n=76 -- ifa/146: route 4 partitions only a demanded candidate. Same binary as the row above: verdicts and warnings identical on all 77; ess 31,081 -> 31,094, css 120,849 -> 120,841. Landed as the only behaviour (flag deleted). |
| `check__default__7b644df7+14447c89` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- ifa/146 A/B baseline (CreationSet merge code in, off) for route 4 demand-only. |
| `check__default__d79eb50b+0e1cb904` | 2026-10-13 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- ifa/188: BOXING for a numeric scalar beside an object (`scalar_with_pointer`). Every verdict, warning count and contour count identical to `3eb03ec8+d0c8ef56`; that sweep's two rc=124 runs (outside load) pass here. |
| `check__default__3eb03ec8+d0c8ef56` | 2026-10-13 | programs=77 compile_fail=1 run_fail=2 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- ifa/189: one numeric-coercion warning per origin. Coercion warnings 546 -> 54 (doom 271 -> 12, ac_encode 102 -> 6); ess, css and every other verdict identical to `82e9b98f+d1d82217`. The two run_fail are rc=124 under outside load (another project's cargo test, then headless Chromium): rubik2 passes alone in 105 s, and tonyjpegdecoder finishes in 102 s with output matching CPython (TIME line aside). Measured the binary from before a comment-only edit to fa.cc. |
| `check__default__82e9b98f+d1d82217` | 2026-10-12 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- ifa/170 step 1: EntrySet merge on by default (PYC_ESMERGE=1), on top of the ifa/177 guard reuse (bd3f41ec). Byte-identical to check__PYC_ESMERGE_1__82e9b98f+880362ce on all 77 programs. vs check__default__82e9b98f+ad98a906: verdicts and warnings identical; ESS 31,960 -> 31,081 (-2.7%); compile wall 2,747 -> 2,548 s (pygmy 231 -> 164, sunfish 249 -> 184). |
| `check__PYC_ESMERGE_1__82e9b98f+880362ce` | 2026-10-12 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- ifa/170 merge with the coercion and setter-class gates. Verdicts and warnings identical to check__default__82e9b98f+ad98a906; ESS -2.7%, compile wall -7%. |
| `check__PYC_ESMERGE_1__82e9b98f+4ce4f406` | 2026-10-12 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- SUPERSEDED: first ifa/170 merge. ESS -3.6%, but neural2 and sudoku2 each +1 warning (it merged coerced contours), and minilight oscillated to the pass cap (merge vs the setter stage; compile 54 -> 83 s). |
| `check__default__82e9b98f+ad98a906` | 2026-10-12 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2734/799=3.42 pratio=2.31 n=76 -- ifa/177: a guard's load of a module variable is reused in its true branch (PYC_GUARDREUSE). vs check a941b8ba+84ddb2b5: byte-identical on every column for all 77 programs. |
| `check__default__a941b8ba+84ddb2b5` | 2026-10-12 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2734/799=3.42 pratio=2.31 n=76 -- object-sensitive heap steps in the numeric walk (heap_pts) plus a numeric key on the multi-def partition (ifa/156, the enumerate shape). vs check fab67ca1+3bb8922d: verdicts identical on all 77; the only change is softrender ESS/CSS +1/+1. The shape it fixes (two functions' lists in one list contour, walked with enumerate) does not occur in the corpus; tests/numeric_member_split_enumerate.py covers it. |
| `check__default__fab67ca1+3bb8922d` | 2026-10-12 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2733/799=3.42 pratio=2.31 n=76 -- numeric-mix rung (ifa/156: pure int/float writer demand on a single-creation-point contour, flow graph over the mixed channels, call- and receiver-matched walk, receiver-union backtrack; quiescent passes only), on top of the call-matched owner walk. vs check fab67ca1+e1f1f856: no compile/run/stdout regression. **tictactoe stdout NO -> yes**, warnings 46 -> 8 (50 at d3499fb2+8fe3c3d2). kmeanspp warnings 40 -> 8, back to the committed baseline, now by demand. softrender -1 warning. ESS/CSS: plcfrs +22/+7, sunfish +4/+122, ant +23/+17, linalg -25/-36, msp_ss -2/-63, go -20/-23. |
| `check__default__fab67ca1+b0d9c0ba` | 2026-10-12 | programs=77 compile_fail=2 run_fail=0 stdout_differs=4 unverifiable=0 with_warnings=19 cs/shapes=2743/799=3.43 pratio=2.31 n=76 -- SUPERSEDED: first numeric-mix rung (ifa/156). tictactoe matches and kmeanspp is at 8 warnings, but go fails to compile and plcfrs ESS is 1739. Both come from an impure "mix" at pass 0, which is now gated (pure int/float writers only, quiescent passes only). |
| `check__default__fab67ca1+e1f1f856` | 2026-10-12 | programs=77 compile_fail=1 run_fail=0 stdout_differs=5 unverifiable=0 with_warnings=20 cs/shapes=2733/799=3.42 pratio=2.31 n=76 -- call-matched owner walk (`PYC_CALLMATCH=1`, ifa/156), uncommitted. vs check d3499fb2+8fe3c3d2: no compile/run/stdout regression (run_fail 3 -> 0 and hq2x's NO, which is only its TIME line, are load). tictactoe warnings 50 -> 46, ESS -19 / CSS -39; plcfrs CSS -39, dijkstra2 -22; sudoku3 ESS +18 / CSS +287 (still matches); softrender +1 warning. **kmeanspp warnings 8 -> 40**: mode 0's Point separation came from a setter split that followed an owner reach along paths no execution takes. The demand route (a member int/float on a single-creation-point contour) does not exist yet; see ifa/156. |
| `check__default__d3499fb2+8fe3c3d2` | 2026-10-12 | programs=77 compile_fail=1 run_fail=3 stdout_differs=4 unverifiable=0 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- check drivers for the nine programs without deterministic stdout, plus two frontend fixes they needed: `m.G = v` stores the module global (it aborted in if1_move), and a temporary `open(...).read()/.write()` is closed at once as CPython's refcount does (minpng's PNG was 2,727 bytes short). vs check 6dd9bfa2+e2ba1c00: unverifiable 9 -> 0; dijkstra, mandelbrot2, minpng, pystone, sudoku3, sudoku5, voronoi2 match; tictactoe NO (`2.0` for `2`, ifa/156 CreationSet side) and othello2 NO (int64 bitboards, 220,250 vs 222,922 nodes). minilight cpy_rc 124 -> 0 and hq2x 0 -> 124 are CPython load (19 CPython timeouts re-taken). ESS/CSS +1/+2 where a temporary file is now closed (brainfuck, doom, minpng, rdb, sha, tonyjpegdecoder). doom warnings +1 (`doom.py:186`, Vec2.dot int/float), which has come and gone across earlier sweeps (present at 6dd9bfa2+1f299478, absent at e2ba1c00); stdout still matches. |
| `check__default__6dd9bfa2+e2ba1c00` | 2026-10-10 | programs=77 compile_fail=1 run_fail=3 stdout_differs=2 unverifiable=9 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- file objects print as CPython's (`<_io.BufferedReader name='x'>`, `<_io.TextIOWrapper name='x' mode='r' encoding='UTF-8'>`), with `name`/`mode`/`encoding`; the locale query and mode normalization run in open(), not __init__. vs check 6dd9bfa2+1f299478: tonyjpegdecoder stdout matches (by hand: its `rc=124` here, and chaos's and rubik2's, are load: alone 93-100 s, rc 0, and old vs new file code alternating 92.8/92.9/93.6/94.4 s). CSS +5..+39 (median +16); msp_ss +146 CSS / +18 ESS, from route 4 partitioning `__pyc_binfile__`'s creation points by assign set now that `name` differs between `sys.stdin.buffer` and opened files. Warnings -1 in doom, softrender, sudoku2. |
| `check__default__6dd9bfa2+698f07c0` | 2026-10-10 | programs=77 compile_fail=1 run_fail=0 stdout_differs=2 unverifiable=9 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- SUPERSEDED by 6dd9bfa2+e2ba1c00: first version of the file repr fix, which computed the locale encoding and binary mode in every file's __init__ (+33 CS on nbody, which opens no file). |
| `check__default__6dd9bfa2+1f299478` | 2026-10-10 | programs=77 compile_fail=1 run_fail=0 stdout_differs=3 unverifiable=9 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- `sum()` of floats is Neumaier-compensated, as CPython 3.12's builtin_sum_impl (float path in a separate `__pyc_sum_floats__`, so int and list sums carry no float state). vs check c2fc74e1+6a89259c: ant stdout NO -> yes; no verdict lost; CSS +1 in every program (the helper's contour); ESS/CSS moved where `sum` is used (ant +13/+15, neural1 +14/+19, mastermind2 -8/-9 and one warning fewer). |
| `check__default__c2fc74e1+6a89259c` | 2026-10-10 | programs=77 compile_fail=1 run_fail=0 stdout_differs=4 unverifiable=9 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- check drivers for rsync (+ upstream testdata) and rdb (synthetic iPod); the fixed webserver harness; `try_stmt` column guard in python.g (an outer `else` was parsed as a nested try's). CPython re-run cold, 6451 s. vs check d9eca284+611b9286: rdb 1/1 -> 0/0 and matches, rsync 1/1 -> 0/0 and matches, webserver none -> yes; run_fail 0 corpus-wide. Every other verdict, warning count, ESS and CSS identical: the parser fix changes no other program. sieve NO -> yes is its timing line (third CPython sample). |
| `check__default__d9eca284+611b9286` | 2026-10-09 | programs=77 compile_fail=1 run_fail=2 stdout_differs=5 unverifiable=10 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- check DRIVERS for pygasus and webserver; webserver type-error edit; pyc socket recv/send use bytes (and send no longer prints debug lines). CPython re-run cold (corpus .py changed), 6198 s. vs check 047b6a38+4d71b5db: pygasus 124/124 -> 0/0 and stdout matches; webserver 124/124 -> 0/0 but `none`, because THIS harness version let CPython's back-to-back second sample fail to bind (TIME_WAIT) and raced the probe's close. Harness fixed after (bind retry, wait for each close, one sendall per request): 3 CPython + 3 pyc runs alternating are byte-identical, so webserver matches; not re-swept. chaos, rubik2, tonyjpegdecoder 124 -> 0 (the previous sweep's load). |
| `check__default__047b6a38+4d71b5db` | 2026-10-09 | programs=77 compile_fail=1 run_fail=7 stdout_differs=4 unverifiable=9 with_warnings=20 cs/shapes=2732/799=3.42 pratio=2.31 n=76 -- issues/174: `fmt % x` via `__pyc_fmtargs__` dispatch; LLVM union-receiver copy by run-time size. vs check 5efd657e+c61b48a4: genetic2 139 -> 0 and matches CPython. Contours up in most programs (typ. +3 ES / +8 CS). The run timeouts (chaos, rubik2, tonyjpegdecoder) and compile wall +68% are MACHINE LOAD (sweep 787 s vs 662 s): alone, old vs new, compile +2..11%, run times and outputs unchanged, all rc 0. |
| `check__default__5efd657e+c61b48a4` | 2026-10-09 | programs=77 compile_fail=1 run_fail=5 stdout_differs=5 unverifiable=9 with_warnings=20 cs/shapes=2510/741=3.39 pratio=2.29 n=76 -- issues/175 slice subscripts: exception check after slice sends, slice subscripts count as can-raise, `except` and slice stores arm the gate; non-finite float constants emitted as `__builtin_inf()`. vs check 2adb3817+f853f7b5: every verdict identical; CSS +2 in msp_ss only; compile wall -0.5% total, run wall flat. See 5efd657e+d7c38667 for the item-subscript arm that was narrowed away. |
| `check__default__5efd657e+d7c38667` | 2026-10-09 | programs=77 compile_fail=2 run_fail=5 stdout_differs=5 unverifiable=9 with_warnings=20 cs/shapes=2511/741=3.39 pratio=2.29 n=76 -- REJECTED arm of issues/175: exception checks after ITEM subscripts too (every `a[i]` load/store/del, and every function with one counted can-raise). minilight failed to compile (`inf.0`, since fixed); compile wall +72% total, hq2x 27 s -> 125 s alone. Superseded by 5efd657e+c61b48a4 (slices only). |
| `check__default__2adb3817+f853f7b5` | 2026-10-09 | programs=77 compile_fail=1 run_fail=5 stdout_differs=5 unverifiable=9 with_warnings=20 cs/shapes=2510/741=3.39 pratio=2.29 n=76 -- ifa/187: method slots registered on the CreationSet's concrete type. vs check 282fd45f+2b457a52: identical in every verdict, warning count, ESS and CSS over 77 programs (the sweep is C-backend; the fix is for -b, where softrender now runs and matches). |
| `check__default__282fd45f+2b457a52` | 2026-10-09 | programs=77 compile_fail=1 run_fail=5 stdout_differs=5 unverifiable=9 with_warnings=20 cs/shapes=2510/741=3.39 pratio=2.29 n=76 -- softrender fixed (bytearray slicing, `[x] * 0` is a real list, `bool(x)` is truthiness). vs check c5f9d7f6+47b658d3: softrender compile 1 -> 0, runs rc 0, stdout matches; no other verdict changes. CSS +4..+6 in every program is the new bytearray methods' own contours (nbody 708 -> 714 with only `06_bytearray.py` swapped); ESS -1 in go, loop, minpng. |
| `check__default__c5f9d7f6+47b658d3` | 2026-10-09 | programs=77 compile_fail=2 run_fail=5 stdout_differs=5 unverifiable=9 with_warnings=19 cs/shapes=2508/741=3.38 pratio=2.29 n=76 -- ifa/186 post-FA: one slot call for a classtag chain whose arms are all the same call, linear cs_member_merge_enlarges, no unconditional -g in Makefile.cg. vs check 95f22d8d+5b37a30a: every verdict, warning count, ESS and CSS identical over 77 programs; othello3 still 124 at the 400 s cap (994 s alone, was 1,500 s; matches CPython). |
| `check__default__95f22d8d+5b37a30a` | 2026-10-09 | programs=77 compile_fail=2 run_fail=5 stdout_differs=5 unverifiable=9 with_warnings=19 cs/shapes=2508/741=3.38 pratio=2.29 n=76 -- ifa/186 prototype: deferred flow worklist, subset fast path in type_union, one-pass type_diff_all, per-index get_all_args, deduplicated layout obligations. vs check 7176ad62+6c65e828: no verdict changes except othello3 1 -> 124 (compiles in 1,554 s alone, matches CPython, but only with the stall guard off); ESS +0.22%, CSS +0.24%. |
| `check__default__7176ad62+6c65e828` | 2026-10-08 | programs=77 compile_fail=2 run_fail=5 stdout_differs=5 unverifiable=9 with_warnings=19 cs/shapes=2506/741=3.38 pratio=2.29 n=76 -- ifa/185 complete (tuple methods dispatch on arity; runtime arity switch with a fixed-arity header bit) plus the doom fix (a None-check-only read of a dead field loads nothing). vs check 520739fe+66a0b1e8: sunfish compiles and matches CPython (537 s -> ~170 s in the sweep), dijkstra2 runs and matches (was a run timeout), othello3 fails by the ifa/057 stall guard instead of the compile timeout; ESS -3.6%, CSS -3.5% over 75 programs. |
| `check__default__7176ad62+83753197` | 2026-10-08 | programs=77 compile_fail=2 run_fail=6 stdout_differs=5 unverifiable=9 with_warnings=19 cs/shapes=2506/741=3.38 pratio=2.29 n=76 -- SUPERSEDED by 7176ad62+6c65e828: before the doom fix, where doom aborted at run time (`getter not resolved`, bisected to ifa/185 step 2). |
| `check__default__520739fe+66a0b1e8` | 2026-10-07 | programs=77 compile_fail=3 run_fail=6 stdout_differs=5 unverifiable=9 with_warnings=19 cs/shapes=2396/718=3.34 pratio=2.26 n=75 -- sunfish (dict.clear; `t[a, b]` builds its tuple index; capturing nested generators get a wrapper; LLVM constant-index record fields use struct GEPs) and life (defaultdict ==/!=, KeyError with no factory). vs check 3a610600+597ec124: rubik compiles and matches CPython (the subscript fix), life runs and matches (ifa/183 closed), sunfish compiles and matches by hand but takes 534 s, over the 400 s compile cap (ifa/185: FA converges in 47 passes, but a merged tuple receiver keeps the 64-step tuple-method unroll live). mastermind2 16 -> 15 warnings: a widening reshuffle. n=75 (sunfish excluded), hence the cs/shapes shift. |
| `check__default__520739fe+3fca671e` | 2026-10-07 | programs=77 compile_fail=3 run_fail=7 stdout_differs=5 unverifiable=9 with_warnings=19 cs/shapes=2396/718=3.34 pratio=2.26 n=75 -- SUPERSEDED by 520739fe+66a0b1e8: the sunfish tree before the defaultdict fix, where life ran into an endless loop (rc 124) once its tuple keys worked. |
| `check__default__3a610600+597ec124` | 2026-10-07 | programs=77 compile_fail=4 run_fail=7 stdout_differs=5 unverifiable=9 with_warnings=19 cs/shapes=2363/744=3.18 pratio=2.14 n=76 -- rsync: real hashlib.md5, bytes() of deque and range, file.closed. vs check 6f429396+92d1fa5d: rsync compiles (run rc 1 = CPython's: no testdata/ in the corpus; on generated data its patched file is byte-identical to CPython's); no other status or stdout change. |
| `check__default__6f429396+92d1fa5d` | 2026-10-07 | programs=77 compile_fail=5 run_fail=6 stdout_differs=5 unverifiable=9 with_warnings=19 cs/shapes=2349/743=3.16 pratio=2.14 n=76 -- tarsalzp: a text file's `.buffer` (a binfile over the same stream). vs check a208ca8d+fd9a8c4c: tarsalzp compiles and matches CPython (its help output; a 229 KB encode is byte-identical to CPython's, checked by hand); no other status or stdout change. ac_encode 101 -> 102 and sudoku2 4 -> 5 warnings: the same int/float widening reported at one more location. |
| `check__default__a208ca8d+fd9a8c4c` | 2026-10-07 | programs=77 compile_fail=6 run_fail=6 stdout_differs=5 unverifiable=9 with_warnings=19 cs/shapes=2349/743=3.16 pratio=2.14 n=76 -- sudoku4 (ifa/086): list/dict/set .copy(), and copy.copy of dict/set no longer aliases the original's storage. vs check 4179d8cb+0f64aa0f: sudoku4 compiles and matches CPython; no other status or stdout change. |
| `check__default__4179d8cb+0f64aa0f` | 2026-10-07 | programs=77 compile_fail=7 run_fail=6 stdout_differs=5 unverifiable=9 with_warnings=19 cs/shapes=2345/743=3.16 pratio=2.14 n=76 -- othello2: int.bit_count, 0b/0o literals (were silently 0), `_` separators in numeric literals. vs check cba7d9e1+92c592eb: othello2 compiles and runs (its stdout carries timings, so `none`; its node counts differ from CPython by int64 overflow, issues/025); no other status or stdout change. |
| `check__default__cba7d9e1+92c592eb` | 2026-10-07 | programs=77 compile_fail=8 run_fail=6 stdout_differs=5 unverifiable=8 with_warnings=19 cs/shapes=2345/743=3.16 pratio=2.14 n=76 -- sokoban: filter(None, it), bytearray(x) dispatch and bytes(bytearray), backslash-newline and three-digit octal escapes in string literals, O(1) deque.popleft. vs check ab036096+a7d7bcac: sokoban compiles and matches CPython; no other status or stdout changes (the escape fix touches every literal and changed no corpus output). doom 271 -> 270 warnings: a widening warning reshuffling. |
| `check__default__ab036096+a7d7bcac` | 2026-10-07 | programs=77 compile_fail=9 run_fail=6 stdout_differs=5 unverifiable=8 with_warnings=19 cs/shapes=2335/738=3.16 pratio=2.14 n=76 -- sorted(iterable, key=None, reverse=False) via list.sort. vs check 9ef6d5b1+f400843f: neural1 compiles and matches CPython; no other status changes. Run walls moving ~4 s (ac_encode, chaos up; pisang, score4 down) are in programs that never call sorted: parallel-run noise. |
| `check__default__9ef6d5b1+f400843f` | 2026-10-07 | programs=77 compile_fail=10 run_fail=6 stdout_differs=5 unverifiable=8 with_warnings=18 cs/shapes=2321/735=3.16 pratio=2.14 n=76 -- minilight: re.search, bytes % over a mixed tuple (per-position unroll) with %s/%b, random seeded from OS entropy on first use, and LLVM globals keyed by Sym rather than name. vs check 6051356c+7cf6ee22: minilight compiles and runs (rc 0; CPython hit the 120 s cap under load, so no stdout verdict; seeded and standalone its image is byte-identical to CPython's on both backends); no other status changes. circle's NO is its sys.version line only. Warnings: mastermind2 14 -> 16 (its existing int/float union now also reported at random.sample's `result.append(population[j])`), sudoku2 5 -> 4, tictactoe 49 -> 50: the same widening warnings reshuffling. |
| `check__default__6051356c+7cf6ee22` | 2026-10-06 | programs=77 compile_fail=11 run_fail=6 stdout_differs=5 unverifiable=8 with_warnings=18 cs/shapes=2304/725=3.18 pratio=2.15 n=76 -- a file is its own iterator (one line of look-ahead, drained by every read; iter(f) is f) and next() past exhaustion raises StopIteration. vs check bb950ad3+70b8fb2a: mwmatching compiles (stdout yes); no other status changes. Contours fall by ~2 ess / ~9 css nearly everywhere (__file_iter__/__binfile_iter__ removed); minilight 189 -> 468 ess and mwmatching 92 -> 563 as the analysis now gets further into each. mastermind2 16 -> 14 and tictactoe 51 -> 49 warnings: the same int/float widening warnings reshuffling between locations, stdout verdicts unchanged. |
| `check__default__bb950ad3+70b8fb2a` | 2026-10-06 | programs=77 compile_fail=12 run_fail=6 stdout_differs=5 unverifiable=8 with_warnings=18 cs/shapes=2241/711=3.15 pratio=2.15 n=76 -- ifa/049 (the exceptional exit produces no value; a raise-only call completes exceptionally) plus msp_ss: pyc_lib/serial.py models pyserial 3.5 and raises on open, bytes strip/lstrip, `b'%c' % value`, int(bytes, base), and two msp_ss corpus edits. vs check 7ef9bdfe+ea3bf1ef: msp_ss and voronoi2 compile (msp_ss stdout yes; voronoi2 run rc 0, output nondeterministic); sieve NO is its time: lines only; doom +1 warning is 96879844; no other status changes. Contours: mandelbrot2 ess 259 -> 267, msp_ss 879 -> 560, rubik 681 -> 629, others within a few. |
| `check__default__bb950ad3+8597ff6d` | 2026-10-06 | programs=77 compile_fail=12 run_fail=7 stdout_differs=5 unverifiable=8 with_warnings=18 cs/shapes=2241/711=3.15 pratio=2.15 n=76 -- SUPERSEDED by bb950ad3+70b8fb2a: an intermediate ifa/049 tree whose Fun::calls filter (callee contour must survive the pass) dropped live calls, so pygmy aborted with `matching function not found` (run rc 134). Fixed before commit. |
| `run__default__6db520ba+2b94c76a` | 2026-10-06 | programs=77 compile_fail=14 run_fail=6 stdout_differs=0 unverifiable=0 with_warnings=18 cs/shapes=2259/711=3.18 pratio=2.15 n=76 -- ifa/184: the None check moves to the attribute read (period) itself, emitted before the constant-fold early-out, and DCE treats such a read as live. vs run eb4f98c5+8e26e37a: every compile rc, run rc, warning count and demand column identical; the corpus binaries carry 409 checks (chull 64, quameon 53, pylife 52); chull with vs without them, pinned, 5 alternating runs: 29.2 vs 28.5 s mean, inside the 23-34 s spread. |
| `run__default__eb4f98c5+8e26e37a` | 2026-10-06 | programs=77 compile_fail=14 run_fail=6 stdout_differs=0 unverifiable=0 with_warnings=18 cs/shapes=2259/711=3.18 pratio=2.15 n=76 -- ifa/184: DCE keeps a {None, T} method receiver live through the bound-method closure (nil_receiver_var), and codegen fails instead of skipping a check with no receiver. vs run 7ef9bdfe+8082598e: every compile rc, run rc, warning count and demand column identical. |
| `run__default__7ef9bdfe+8082598e` | 2026-10-06 | programs=77 compile_fail=14 run_fail=6 stdout_differs=0 unverifiable=0 with_warnings=18 cs/shapes=2259/711=3.18 pratio=2.15 n=76 -- numeric-coercion warning names the members actually widened ({bool, int} was reported as int/float) and assignment MOVEs carry the target's source location. vs check 7ef9bdfe+ea3bf1ef: every compile rc, run rc and demand column identical; doom 270 -> 271 warnings, all moves corrections: currentLowerCeil/currentUpperFloor from 632 (the loop body's first statement) to their assignments at 639/642, middleTextureY 688 -> 687, and the 688 continuation-line expression no longer hidden behind the mislocated named entry. |
| `check__default__7ef9bdfe+ea3bf1ef` | 2026-10-06 | programs=77 compile_fail=14 run_fail=6 stdout_differs=4 unverifiable=7 with_warnings=18 cs/shapes=2259/711=3.18 pratio=2.15 n=76 -- minpng: struct.pack reads its `*args` record through tuple.__pyc_toints__ (constant-index unroll) instead of `args[ai]`, and inject_tuple_methods' unroll count now pre-scans every imported module (it saw only the main file, so pyc_lib/struct.py's `*args` and any tuple built in an imported module were missed). vs check 3acad6ce+f5f0631b: minpng compiles with no warnings and runs (stdout is a timing only; minpng.png byte-identical to CPython's); sieve NO -> yes is its timing false positive; no other status changes. ess identical except minpng/msp_ss/quameon/sha/sudoku5; css up on programs whose unroll grew (msp_ss 3057 -> 3456, unroll 5 -> 14), because once any scanned module defines `*args`, every call counts, including 14-argument `__pyc_c_call__` intrinsics in __pyc__. CPython cache missed (new tests/*.py are in its key): 6383 s. |
| `check__default__3acad6ce+f5f0631b` | 2026-10-06 | programs=77 compile_fail=15 run_fail=6 stdout_differs=5 unverifiable=6 with_warnings=18 cs/shapes=2257/711=3.17 pratio=2.15 n=76 -- rdb: str.split(sep, maxsplit), bytes.split/find, bool &= and the value-type in-place fallback, file seek/tell, array tolist/fromlist/frombytes/fromfile/slicing/del, and the rdb.py fromstring -> frombytes corpus edit (which invalidated the CPython cache: 6388 s). vs check 3acad6ce+ed60bde8: rdb now compiles (run rc 1 = CPython's, no iPod directory); sieve's stdout NO is a timing-normalization false positive (every non-`time:` line matches; two CPython samples agreed on `time: 0.40`, so it was not masked); no other status changes. |
| `check__default__3acad6ce+ed60bde8` | 2026-10-05 | programs=77 compile_fail=16 run_fail=5 stdout_differs=4 unverifiable=6 with_warnings=18 cs/shapes=2249/712=3.16 pratio=2.14 n=76 -- in-place operators mutate (list `+=`/`*=`, set `|=`/`&=`/`-=`/`^=`), and bool/str/bytes/tuple get the `x = x op y` fallback: vs the same binary on 3acad6ce (row below), every program's compile rc, run rc and stdout verdict identical. CreationSets +11 on nearly every program (the 11 new value-type methods), larger on sat (+35), tictactoe (+49; its existing int/float widening warnings reshuffle, 47 -> 51) and tonyjpegdecoder (+41). |
| `check__default__3acad6ce+c8bd7696` | 2026-10-05 | programs=77 compile_fail=16 run_fail=5 stdout_differs=4 unverifiable=6 with_warnings=18 cs/shapes=2236/712=3.14 pratio=2.13 n=76 -- baseline arm for the in-place operator A/B (row above): 3acad6ce with only untracked files added. run_fail pygasus is its endless loop hitting the run cap. |
| `compile__default__1709fab1+83753197` | 2026-10-05 | programs=77 compile_fail=19 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=18 cs/shapes=2220/710=3.13 pratio=2.12 n=76 -- A/B against 5eb61058 run back to back: every status identical except life (compiles now). Compile wall 1588 -> 1874 s, but othello3 is 169 -> 400 s only because the wall-clock stall guard trips at different times under load (standalone: 411 s vs 409 s, same single pass). Without othello3: 1419 -> 1474 s (+3.9%), incl. life now compiling and othello2 (8 -> 12 passes, two late TYPE_CONFL single mints). Serial spot checks: go +3%, pylife -1%, tictactoe 0%. |
| `check__default__5eb61058+c61232b1` | 2026-10-05 | programs=77 compile_fail=19 run_fail=4 stdout_differs=4 unverifiable=6 with_warnings=18 cs/shapes=2220/710=3.13 pratio=2.12 n=76 -- tuple.count/index, cross-type `==`, and the FA convergence fixes (post-inline reset, can_raise at convergence, generator-return widening as a flow, make_seq re-run, call gates at quiescence): vs check 26deed74+b16ba512, genetic2 and life now compile (genetic2 -> issues/174, life -> ifa/183, both pre-existing), no other status changes; compile time +20% total, othello3 166 s -> 400 s cap (fails either way). CORRECTED 2026-10-05: the +20% is almost all othello3, whose 166 s was the wall-clock stall guard (ifa/057) tripping early under sweep load; standalone both binaries fail it at ~410 s. See the compile A/B row for 1709fab1. |
| `compile__default__2502f39e+8292fe20` | 2026-10-05 | programs=77 compile_fail=20 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=18 cs/shapes=2233/709=3.15 pratio=2.14 n=76 -- member violations asked of the converged receiver, not the transient `gates_flow`: vs check 26deed74+b16ba512 every compile status and contour count identical except genetic2, which compiles now from its corpus edit (2502f39e) |
| `check__default__26deed74+b16ba512` | 2026-10-05 | programs=77 compile_fail=21 run_fail=2 stdout_differs=4 unverifiable=6 with_warnings=18 cs/shapes=2233/709=3.15 pratio=2.14 n=76 -- `None.__pyc_getslice__` stub (returned `[]`) deleted: vs 2863ac26+21344585 (same binary) all 77 programs identical in every status column; contour counts move on five, genetic2 CS 473 -> 405 |
| `check__default__2863ac26+21344585` | 2026-10-04 | programs=77 compile_fail=21 run_fail=2 stdout_differs=4 unverifiable=6 with_warnings=18 cs/shapes=2240/709=3.16 pratio=2.15 n=76 -- dispatch/type allocation cuts: vs 33994291+908cb39b all 77 programs identical in every column |
| `check__default__33994291+908cb39b` | 2026-10-04 | programs=77 compile_fail=21 run_fail=2 stdout_differs=4 unverifiable=6 with_warnings=18 cs/shapes=2240/709=3.16 pratio=2.15 n=76 -- pyc built -O3 -march=native by default: vs e4c4dd1c+f5f802d0 (same analysis code, -O0) all 77 programs identical in every column; sweep 554 -> 404 s |
| `check__default__e4c4dd1c+f5f802d0` | 2026-10-04 | programs=77 compile_fail=21 run_fail=2 stdout_differs=4 unverifiable=6 with_warnings=18 cs/shapes=2240/709=3.16 pratio=2.15 n=76 -- dispatch class key drops the type at untyped formals: vs d2c2a42d+5bd13f8c all 77 programs identical in every column; plcfrs FA 168.9 -> 156.0 s serial |
| `check__default__d2c2a42d+5bd13f8c` | 2026-10-03 | programs=77 compile_fail=21 run_fail=2 stdout_differs=4 unverifiable=6 with_warnings=18 cs/shapes=2240/709=3.16 pratio=2.15 n=76 -- issues/123 fix (object.__str__ -> __repr__): vs +83753197 only go flips (stdout matches CPython); every program +1 function |
| `check__default__d2c2a42d+83753197` | 2026-10-03 | programs=77 compile_fail=21 run_fail=2 stdout_differs=5 unverifiable=6 with_warnings=18 cs/shapes=2235/708=3.16 pratio=2.14 n=76 -- issues/123 A/B baseline: d2c2a42d with HEAD's 00_runtime.py |
| `compile__PYC_LLVM_1__f7f51e05+80a05d11` | 2026-10-03 | programs=77 compile_fail=23 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=14 cs/shapes=2235/708=3.16 pratio=2.14 n=76 -- same tree: ac_encode compiles on LLVM again |
| `check__default__f7f51e05+80a05d11` | 2026-10-03 | programs=77 compile_fail=22 run_fail=2 stdout_differs=4 unverifiable=6 with_warnings=17 cs/shapes=2235/708=3.16 pratio=2.14 n=76 -- ifa/156 fa_split_numeric_confluences + open() raises: vs 27b04a0c no verdict regressed; ac_encode warnings 206 -> 101; doom matches CPython; corpus coercion warnings 678 -> 572, ess +2.5% |
| `compile__PYC_LLVM_1__f7f51e05+ca5fa06a` | 2026-10-03 | programs=77 compile_fail=24 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=13 cs/shapes=2235/708=3.16 pratio=2.14 n=76 -- INTERMEDIATE: same tree; ac_encode fails on LLVM too |
| `check__default__f7f51e05+ca5fa06a` | 2026-10-03 | programs=77 compile_fail=23 run_fail=2 stdout_differs=4 unverifiable=6 with_warnings=16 cs/shapes=2235/708=3.16 pratio=2.14 n=76 -- INTERMEDIATE: open() raises (CPython OSError family): ac_encode REGRESSED to a compile failure (ifa/156 fragility; fixed in the next row); doom runs and matches (first sweep with the WAD, -C) |
| `compile__PYC_LLVM_1__27b04a0c+8ff82258` | 2026-10-03 | programs=77 compile_fail=23 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=14 cs/shapes=2236/708=3.16 pratio=2.15 n=76 -- same tree: no LLVM verdict changed; doom still fails to compile on LLVM |
| `check__default__27b04a0c+6e554662` | 2026-10-03 | programs=77 compile_fail=22 run_fail=3 stdout_differs=5 unverifiable=6 with_warnings=17 cs/shapes=2236/708=3.16 pratio=2.15 n=76 -- typed struct.unpack lowering + bytes rstrip/upper/startswith/__contains__/replace: doom COMPILES (160 errors -> 0); its run here is rc=139 without the WAD (CPython: FileNotFoundError, rc=1); nothing else changed |
| `compile__PYC_LLVM_1__a9804c06+a734aca2` | 2026-10-03 | programs=77 compile_fail=23 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=14 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- matcher prune_uncoverable: every column identical to 7bc6e0ad+53f8b5e0 |
| `check__default__a9804c06+a734aca2` | 2026-10-03 | programs=77 compile_fail=23 run_fail=2 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- matcher prune_uncoverable: every column identical to 7bc6e0ad+53f8b5e0 (verdicts AND contour counts); doom compiles in 2.9s instead of 346s |
| `compile__PYC_LLVM_1__7bc6e0ad+53f8b5e0` | 2026-10-03 | programs=77 compile_fail=23 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=14 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- ifa/182: no LLVM compile verdict changed (23) |
| `check__default__7bc6e0ad+53f8b5e0` | 2026-10-03 | programs=77 compile_fail=23 run_fail=2 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- ifa/182: pisang runs on the C backend (matches CPython by hand: CPython exceeds the 120s cap); no other verdict changed |
| `compile__PYC_LLVM_1__7bc6e0ad+dd73e4e0` | 2026-10-03 | programs=77 compile_fail=25 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=13 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- INTERMEDIATE ifa/182: same chess/quameon compiler crash; fixed in the next row |
| `check__default__7bc6e0ad+0711d702` | 2026-10-03 | programs=77 compile_fail=25 run_fail=2 stdout_differs=5 unverifiable=6 with_warnings=15 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- INTERMEDIATE ifa/182: chess and quameon segfaulted the compiler (null `has` member reached via element types); fixed in the next row |
| `compile__PYC_LLVM_1__df1ce862+9d28c272` | 2026-10-02 | programs=77 compile_fail=23 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=14 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- LLVM None|T -> T representation: pisang compiles (24 -> 23 failures, now the same set as the C backend) |
| `check__default__df1ce862+9d28c272` | 2026-10-02 | programs=77 compile_fail=23 run_fail=3 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- C function identity (token for bodiless functions): no verdict changed |
| `compile__PYC_LLVM_1__c479bd6d+3cacacf8` | 2026-10-02 | programs=77 compile_fail=24 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=14 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- LLVM backend compile sweep for ifa/181: no program refused by the new error; 24 = the C 23 + pisang (pre-existing unary-minus codegen_fail) |
| `check__default__c479bd6d+fe432547` | 2026-10-02 | programs=77 compile_fail=23 run_fail=3 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- ifa/181 (unhandled prim is a compile error; LLVM handles its drops on purpose): no verdict changed |
| `check__default__b56adc1a+67598681` | 2026-10-02 | programs=77 compile_fail=23 run_fail=3 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- `**` on both backends (LLVM emitter, exact int pow): no verdict changed vs 628940dc+51566de8 |
| `check__default__628940dc+51566de8` | 2026-10-02 | programs=77 compile_fail=23 run_fail=3 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- C backend defaults to -O2 (zero-init temporaries, -fno-strict-aliasing, -fno-builtin-pow, GC-allocated coroutine frames): run_fail 13->3, loop and solitaire now match CPython, 8 former timeouts run; no regressions |
| `check__default__628940dc+1f07480a` | 2026-10-02 | programs=77 compile_fail=23 run_fail=4 stdout_differs=6 unverifiable=5 with_warnings=16 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- INTERMEDIATE C -O2 default (zero-init + -fno-strict-aliasing only): run_fail 13->4, but nbody (pow builtin) and sudoku5 (GC-unscanned coroutine frames) regressed; both fixed in the next row |
| `check__default__cd183d2b+c80e4372` | 2026-10-02 | programs=77 compile_fail=23 run_fail=13 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- one-char string cache: brainfuck runs (116s -> 103s at C -O0, 24.8s -> 12.8s LLVM) and matches CPython; tonyjpegdecoder back to its known NO. No other verdict changed |
| `check__default__92ac5912+65417f57` | 2026-10-02 | programs=77 compile_fail=23 run_fail=15 stdout_differs=4 unverifiable=6 with_warnings=16 cs/shapes=2182/692=3.15 pratio=2.15 n=76 -- list.index start/stop: amaze compiles and matches CPython. run_fail 13->15 is brainfuck and tonyjpegdecoder rc=124 from parallel contention; alone they run in 114s and 93s, rc=0 |
| `check__default__2845e67c+d13b1e24` | 2026-10-02 | programs=77 compile_fail=24 run_fail=13 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2181/692=3.15 pratio=2.15 n=76 |
| `check__default__5ca26ec4+36c6dfe7` | 2026-10-02 | programs=77 compile_fail=24 run_fail=14 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2181/692=3.15 pratio=2.15 n=76 |
| `check__PYC_KEEPNIL_1__220794a9+eced1824` | 2026-10-02 | programs=77 compile_fail=24 run_fail=13 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2181/692=3.15 pratio=2.15 n=76 |
| `check__default__220794a9+eced1824` | 2026-10-02 | programs=77 compile_fail=24 run_fail=13 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2162/664=3.26 pratio=2.16 n=76 |
| `check__PYC_KEEPNIL_1__220794a9+4ac9b1b8` | 2026-10-02 | programs=77 compile_fail=24 run_fail=14 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2181/692=3.15 pratio=2.15 n=76 |
| `check__default__220794a9+4ac9b1b8` | 2026-10-02 | programs=77 compile_fail=24 run_fail=14 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2162/664=3.26 pratio=2.16 n=76 |
| `check__PYC_KEEPNIL_1__220794a9+c2afdd06` | 2026-10-01 | programs=77 compile_fail=24 run_fail=13 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2193/692=3.17 pratio=2.15 n=76 |
| `check__default__220794a9+c2afdd06` | 2026-10-01 | programs=77 compile_fail=24 run_fail=13 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2173/664=3.27 pratio=2.16 n=76 |
| `check__PYC_KEEPNIL_1_PYC_NORETURN_1__220794a9+c2afdd06` | 2026-10-01 | programs=77 compile_fail=26 run_fail=12 stdout_differs=5 unverifiable=6 with_warnings=13 cs/shapes=2021/670=3.02 pratio=2.08 n=76 |
| `check__default__164bad43` | 2026-10-01 | programs=77 compile_fail=24 run_fail=13 stdout_differs=4 unverifiable=6 with_warnings=16 cs/shapes=2173/664=3.27 pratio=2.16 n=76 |
| `check__PYC_KEEPNIL_1__e21cc929+d4673d70` | 2026-10-01 | programs=77 compile_fail=26 run_fail=14 stdout_differs=5 unverifiable=6 with_warnings=15 cs/shapes=2196/692=3.17 pratio=2.16 n=76 |
| `check__default__e21cc929+d4673d70` | 2026-10-01 | programs=77 compile_fail=25 run_fail=16 stdout_differs=4 unverifiable=6 with_warnings=16 cs/shapes=2176/664=3.28 pratio=2.16 n=76 |
| `check__default__5b7270b7+fd2e0016` | 2026-09-30 | programs=77 compile_fail=25 run_fail=13 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2176/664=3.28 pratio=2.16 n=76 |
| `check__default__888c8502+ee4a19cc` | 2026-09-30 | programs=77 compile_fail=25 run_fail=16 stdout_differs=4 unverifiable=6 with_warnings=16 cs/shapes=2176/664=3.28 pratio=2.16 n=76 |
| `check__default__888c8502+a3ef2bed` | 2026-09-30 | programs=77 compile_fail=25 run_fail=15 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2177/664=3.28 pratio=2.16 n=76 |
| `check__default__11a77416+2772a145` | 2026-09-30 | programs=77 compile_fail=25 run_fail=15 stdout_differs=4 unverifiable=6 with_warnings=16 cs/shapes=2176/664=3.28 pratio=2.16 n=76 |
| `check__default__11a77416+294873b1` | 2026-09-30 | programs=77 compile_fail=26 run_fail=15 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2176/664=3.28 pratio=2.16 n=76 |
| `check__default__a072e7ab+79351ffb` | 2026-09-30 | programs=77 compile_fail=25 run_fail=15 stdout_differs=4 unverifiable=6 with_warnings=16 cs/shapes=2176/664=3.28 pratio=2.16 n=76 |
| `check__default__16a380f5` | 2026-09-29 | programs=77 compile_fail=24 run_fail=15 stdout_differs=5 unverifiable=6 with_warnings=2 cs/shapes=2155/665=3.24 pratio=2.14 n=76 |
| `check__PYC_STRICT_1__16a380f5+ea69f9b1` | 2026-09-29 | programs=77 compile_fail=41 run_fail=7 stdout_differs=2 unverifiable=4 with_warnings=2 cs/shapes=2084/648=3.22 pratio=2.12 n=74 |
| `check__default__16a380f5+396039f2` | 2026-09-29 | programs=77 compile_fail=25 run_fail=14 stdout_differs=4 unverifiable=6 with_warnings=16 cs/shapes=2156/664=3.25 pratio=2.14 n=76 |
| `check__PYC_STRICT_1__16a380f5+d8d93f70` | 2026-09-29 | programs=77 compile_fail=41 run_fail=8 stdout_differs=2 unverifiable=4 with_warnings=2 cs/shapes=2084/648=3.22 pratio=2.12 n=74 |
| `check__default__16a380f5+ebaed990` | 2026-09-29 | programs=77 compile_fail=25 run_fail=14 stdout_differs=5 unverifiable=6 with_warnings=16 cs/shapes=2156/664=3.25 pratio=2.14 n=76 |
| `check__default__5025025e+811ac4fe` | 2026-09-29 | programs=77 compile_fail=24 run_fail=16 stdout_differs=6 unverifiable=5 with_warnings=2 cs/shapes=2155/665=3.24 pratio=2.14 n=76 |
| `check__default__5025025e+fe09ee15` | 2026-09-28 | programs=77 compile_fail=25 run_fail=14 stdout_differs=5 unverifiable=6 with_warnings=2 cs/shapes=2122/666=3.19 pratio=2.13 n=76 |
| `check__default__4b61e721+d7af0afe` | 2026-09-28 | programs=77 compile_fail=24 run_fail=15 stdout_differs=5 unverifiable=6 with_warnings=2 cs/shapes=2122/666=3.19 pratio=2.13 n=76 |
| `check__default__4ab070d7+a0ef1f9f` | 2026-09-28 | programs=77 compile_fail=24 run_fail=16 stdout_differs=4 unverifiable=6 with_warnings=2 cs/shapes=2096/666=3.15 pratio=2.11 n=76 |
| `check__default__73f273b7+d585e8c2` | 2026-09-28 | programs=77 compile_fail=25 run_fail=16 stdout_differs=5 unverifiable=6 with_warnings=2 cs/shapes=2090/667=3.13 pratio=2.10 n=76 |
| `check__PYC_CSOWNER_1__cf0961f3+678941ba` | 2026-09-28 | programs=77 compile_fail=25 run_fail=16 stdout_differs=5 unverifiable=6 with_warnings=2 cs/shapes=2090/667=3.13 pratio=2.10 n=76 |
| `check__default__cf0961f3+678941ba` | 2026-09-28 | programs=77 compile_fail=26 run_fail=16 stdout_differs=4 unverifiable=6 with_warnings=2 cs/shapes=2060/666=3.09 pratio=2.09 n=76 |
| `check__PYC_CSOWNER_1__0536d85c` | 2026-09-27 | programs=77 compile_fail=25 run_fail=16 stdout_differs=5 unverifiable=6 with_warnings=2 cs/shapes=2082/667=3.12 pratio=2.11 n=76 |
| `check__default__e72775e5+91e709cf` | 2026-09-27 | programs=77 compile_fail=26 run_fail=16 stdout_differs=5 unverifiable=6 with_warnings=2 cs/shapes=2090/667=3.13 pratio=2.10 n=76 |
| `check__default__9dfbf0fc+4690daca` | 2026-09-27 | programs=77 compile_fail=26 run_fail=16 stdout_differs=4 unverifiable=6 with_warnings=2 cs/shapes=1931/639=3.02 pratio=2.05 n=75 |
| `check__default__9dfbf0fc+71fbd58a` | 2026-09-27 | programs=77 compile_fail=28 run_fail=16 stdout_differs=5 unverifiable=5 with_warnings=2 cs/shapes=2020/653=3.09 pratio=2.08 n=75 |
| `check__PYC_CSDEFREUSE_0__9dfbf0fc+71fbd58a` | 2026-09-27 | programs=77 compile_fail=26 run_fail=16 stdout_differs=6 unverifiable=6 with_warnings=2 cs/shapes=1952/645=3.03 pratio=2.06 n=75 |
| `check__PYC_CSPARENTFIRST_0_PYC_CSDEFREUSE_0__9dfbf0fc+71fbd58a` | 2026-09-27 | programs=77 compile_fail=27 run_fail=15 stdout_differs=6 unverifiable=6 with_warnings=2 cs/shapes=2675/669=4.00 pratio=2.66 n=76 |
| `check__default__3b8eb295+4beb38f7` | 2026-09-27 | programs=77 compile_fail=27 run_fail=15 stdout_differs=6 unverifiable=6 with_warnings=2 cs/shapes=2675/669=4.00 pratio=2.66 n=76 |
| `check__default__1c07e76e+630c4ce5` | 2026-09-27 | programs=77 compile_fail=28 run_fail=14 stdout_differs=6 unverifiable=6 with_warnings=2 cs/shapes=2445/669=3.65 pratio=2.44 n=76 |
| `check__default__1c07e76e+e644d637` | 2026-09-27 | programs=77 compile_fail=29 run_fail=15 stdout_differs=5 unverifiable=6 with_warnings=2 cs/shapes=2453/670=3.66 pratio=2.44 n=76 |
| `check__default__7df53702+eb920e2c` | 2026-09-27 | programs=77 compile_fail=28 run_fail=14 stdout_differs=7 unverifiable=6 with_warnings=2 cs/shapes=2430/667=3.64 pratio=2.43 n=76 |
| `check__default__7df53702+15fee959` | 2026-09-27 | programs=77 compile_fail=29 run_fail=14 stdout_differs=6 unverifiable=6 with_warnings=2 cs/shapes=2430/667=3.64 pratio=2.43 n=76 |
| `check__default__fd35a71d+d9edbf6a` | 2026-09-26 | programs=77 compile_fail=28 run_fail=15 stdout_differs=6 unverifiable=6 with_warnings=2 cs/shapes=2425/667=3.64 pratio=2.43 n=76 |
| `check__default__fd35a71d+bbba17b7` | 2026-09-26 | programs=77 compile_fail=28 run_fail=14 stdout_differs=7 unverifiable=6 with_warnings=2 cs/shapes=2425/667=3.64 pratio=2.43 n=76 |
| `check__default__cdff0749+2f333ed4` | 2026-09-26 | programs=77 compile_fail=30 run_fail=14 stdout_differs=6 unverifiable=6 with_warnings=1 cs/shapes=2389/660=3.62 pratio=2.44 n=75 |
| `check__default__752544ed+6e3a0c3d` | 2026-09-26 | programs=77 compile_fail=30 run_fail=15 stdout_differs=6 unverifiable=6 with_warnings=1 cs/shapes=2425/667=3.64 pratio=2.43 n=76 |
| `check__default__752544ed+fc874656` | 2026-09-26 | programs=77 compile_fail=30 run_fail=15 stdout_differs=6 unverifiable=6 with_warnings=1 cs/shapes=2421/663=3.65 pratio=2.43 n=76 |
| `check__default__752544ed+352cc259` | 2026-09-26 | programs=77 compile_fail=31 run_fail=14 stdout_differs=6 unverifiable=6 with_warnings=1 cs/shapes=2420/663=3.65 pratio=2.43 n=76 |
| `check__default__3f1d6f2a+be00839a` | 2026-09-26 | programs=77 compile_fail=31 run_fail=15 stdout_differs=6 unverifiable=6 with_warnings=1 cs/shapes=2359/658=3.59 pratio=2.39 n=76 |
| `check__default__5c7bdd94+a790d1bb` | 2026-09-26 | programs=77 compile_fail=32 run_fail=14 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2271/639=3.55 pratio=2.38 n=75 |
| `check__default__5c7bdd94+de0dc2e9` | 2026-09-26 | programs=77 compile_fail=32 run_fail=15 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2422/639=3.79 pratio=2.53 n=75 |
| `check__default__5c7bdd94+16ac439d` | 2026-09-26 | programs=77 compile_fail=33 run_fail=16 stdout_differs=5 unverifiable=4 with_warnings=1 cs/shapes=2484/654=3.80 pratio=2.49 n=75 |
| `check__default__233b9ee4+e9dc9c65` | 2026-09-26 | programs=77 compile_fail=32 run_fail=13 stdout_differs=7 unverifiable=5 with_warnings=1 cs/shapes=2271/639=3.55 pratio=2.38 n=75 |
| `check__default__233b9ee4+376e6830` | 2026-09-26 | programs=77 compile_fail=34 run_fail=15 stdout_differs=5 unverifiable=5 with_warnings=1 cs/shapes=2192/592=3.70 pratio=2.49 n=72 |
| `check__default__233b9ee4+09cf278f` | 2026-09-26 | programs=77 compile_fail=37 run_fail=13 stdout_differs=5 unverifiable=5 with_warnings=1 cs/shapes=2221/588=3.78 pratio=2.54 n=71 |
| `check__default__e70bcffa+eb5931f5` | 2026-09-26 | programs=77 compile_fail=31 run_fail=14 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2231/641=3.48 pratio=2.34 n=75 |
| `check__default__e70bcffa+dfa959d2` | 2026-09-26 | programs=77 compile_fail=31 run_fail=14 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2192/627=3.50 pratio=2.34 n=74 |
| `check__default__e70bcffa+a5130efd` | 2026-09-26 | programs=77 compile_fail=31 run_fail=14 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2228/639=3.49 pratio=2.34 n=75 |
| `check__PYC_ESBLOCK_0__e70bcffa+29542945` | 2026-09-26 | programs=77 compile_fail=33 run_fail=13 stdout_differs=5 unverifiable=5 with_warnings=1 cs/shapes=2196/642=3.42 pratio=2.30 n=75 |
| `check__default__e70bcffa+29542945` | 2026-09-25 | programs=77 compile_fail=32 run_fail=13 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2228/640=3.48 pratio=2.33 n=75 |
| `check__default__e70bcffa+44a71e1e` | 2026-09-25 | programs=77 compile_fail=35 run_fail=12 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2219/637=3.48 pratio=2.34 n=74 |
| `check__PYC_XP_STRIPC_1__63888fd6+7e402769` | 2026-09-25 | programs=77 compile_fail=33 run_fail=13 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2210/637=3.47 pratio=2.33 n=74 |
| `check__default__63888fd6+7e402769` | 2026-09-25 | programs=77 compile_fail=32 run_fail=13 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2287/642=3.56 pratio=2.37 n=75 |
| `check__PYC_RECOVERLAP_1__63888fd6+25996bae` | 2026-09-25 | programs=77 compile_fail=32 run_fail=12 stdout_differs=7 unverifiable=5 with_warnings=1 cs/shapes=2208/642=3.44 pratio=2.30 n=75 |
| `check__default__63888fd6+25996bae` | 2026-09-25 | programs=77 compile_fail=32 run_fail=13 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2287/642=3.56 pratio=2.37 n=75 |
| `check__default__89a52795+df0e1c35` | 2026-09-25 | programs=77 compile_fail=32 run_fail=13 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2287/642=3.56 pratio=2.37 n=75 |
| `check__default__5caf8dc2` | 2026-09-25 | programs=77 compile_fail=32 run_fail=13 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2287/642=3.56 pratio=2.37 n=75 |
| `check__default__6c54e1fd` | 2026-09-25 | programs=77 compile_fail=32 run_fail=13 stdout_differs=6 unverifiable=5 with_warnings=1 cs/shapes=2287/642=3.56 pratio=2.37 n=75 |
| `check__default__4c77050e` | 2026-09-25 | programs=77 compile_fail=32 run_fail=13 stdout_differs=10 unverifiable=3 with_warnings=1 cs/shapes=2287/642=3.56 pratio=2.37 n=75 |
| `check__default__a09df260` | 2026-09-25 | programs=77 compile_fail=32 run_fail=13 stdout_differs=10 unverifiable=3 with_warnings=1 cs/shapes=2268/642=3.53 pratio=2.37 n=75 |
| `check__default__e1ba7f10+bb6a70c3` | 2026-09-21 | programs=77 compile_fail=33 run_fail=14 stdout_differs=9 unverifiable=3 with_warnings=1 cs/shapes=2104/625=3.37 pratio=2.26 n=76 |
| `check__default__2038b5c7+14838f72` | 2026-09-18 | programs=77 compile_fail=34 run_fail=13 stdout_differs=8 unverifiable=3 with_warnings=1 cs/shapes=2118/625=3.39 pratio=2.27 n=76 |
| `check__default__503b90db+36847e75` | 2026-09-18 | programs=77 compile_fail=34 run_fail=13 stdout_differs=8 unverifiable=3 with_warnings=1 cs/shapes=2118/625=3.39 pratio=2.27 n=76 |
| `check__default__506fc825+87753005` | 2026-09-17 | programs=77 compile_fail=34 run_fail=13 stdout_differs=8 unverifiable=3 with_warnings=1 cs/shapes=2118/625=3.39 pratio=2.27 n=76 |
| `check__default__73f44aa4+9c9c6ccb` | 2026-09-17 | programs=77 compile_fail=35 run_fail=12 stdout_differs=8 unverifiable=3 with_warnings=1 cs/shapes=2118/625=3.39 pratio=2.27 n=76 |
| `check__default__73f44aa4+5c9b1d25` | 2026-09-17 | programs=77 compile_fail=35 run_fail=12 stdout_differs=20 unverifiable=0 with_warnings=1 cs/shapes=2118/625=3.39 pratio=2.27 n=76 |
| `check__default__73f44aa4+b2b7978d` | 2026-09-17 | programs=77 compile_fail=35 run_fail=12 stdout_differs=19 unverifiable=0 with_warnings=1 cs/shapes=2118/625=3.39 pratio=2.27 n=76 |
| `check__default__dc5e44b7+e38f52ae` | 2026-09-17 | programs=77 compile_fail=35 run_fail=12 stdout_differs=19 with_warnings=1 cs/shapes=2054/616=3.33 pratio=2.26 n=76 |
| `check__default__6d60b767+a37a811a` | 2026-09-17 | programs=77 compile_fail=36 run_fail=11 stdout_differs=19 with_warnings=1 cs/shapes=2054/616=3.33 pratio=2.26 n=76 |
| `check__default__728acdb7+c6fc888f` | 2026-09-17 | programs=77 compile_fail=37 run_fail=11 stdout_differs=18 with_warnings=1 cs/shapes=2051/614=3.34 pratio=2.26 n=76 |
| `check__PYC_SETTERGATE_2__f13e1b2e+c47476ae` | 2026-09-16 | programs=77 compile_fail=3 run_fail=36 stdout_differs=24 with_warnings=35 cs/shapes=2694/616=4.37 pratio=2.93 n=76 |
| `check__PYC_SETTERGATE_1__f13e1b2e` | 2026-09-16 | programs=77 compile_fail=2 run_fail=36 stdout_differs=25 with_warnings=37 cs/shapes=2110/617=3.42 pratio=2.32 n=76 |
| `check__default__f13e1b2e` | 2026-09-16 | programs=77 compile_fail=3 run_fail=35 stdout_differs=25 with_warnings=35 cs/shapes=2051/614=3.34 pratio=2.26 n=76 |
| `check__PYC_CSPEEL2_1__77907a01+11b82c01` | 2026-09-15 | programs=77 compile_fail=4 run_fail=33 stdout_differs=26 with_warnings=35 cs/shapes=2245/618=3.63 pratio=2.45 n=76 |
| `check__default__71364627` | 2026-09-15 | programs=77 compile_fail=3 run_fail=36 stdout_differs=24 with_warnings=35 cs/shapes=2051/614=3.34 pratio=2.26 n=76 |
| `check__PYC_ESBLOCK_1__87cc8d60` | 2026-09-15 | programs=77 compile_fail=3 run_fail=35 stdout_differs=25 with_warnings=34 cs/shapes=2073/613=3.38 pratio=2.29 n=76 |
| `check__default__6256be72+4737e9ab` | 2026-09-15 | programs=77 compile_fail=3 run_fail=35 stdout_differs=25 with_warnings=35 cs/shapes=2051/614=3.34 pratio=2.26 n=76 |
| `check__PYC_CSBACKTRACK_1_PYC_CSCONTENT_1__9bc91dba+db09442c` | 2026-09-15 | programs=77 compile_fail=3 run_fail=35 stdout_differs=25 with_warnings=35 cs/shapes=2051/614=3.34 pratio=2.26 n=76 |
| `check__default__9bc91dba+db09442c` | 2026-09-15 | programs=77 compile_fail=8 run_fail=32 stdout_differs=24 with_warnings=32 cs/shapes=2138/629=3.40 pratio=2.31 n=76 |
| `check__PYC_CSCONTENT_1__9bc91dba+db09442c` | 2026-09-15 | programs=77 compile_fail=5 run_fail=35 stdout_differs=24 with_warnings=35 cs/shapes=1987/613=3.24 pratio=2.20 n=76 |
| `check__default__a4b00f2c+f291f78c` | 2026-09-15 | programs=77 compile_fail=8 run_fail=32 stdout_differs=24 with_warnings=32 cs/shapes=2138/629=3.40 pratio=2.31 n=76 |
| `check__PYC_CSBACKTRACK_1__a4b00f2c+62e20b2f` | 2026-09-15 | programs=77 compile_fail=6 run_fail=35 stdout_differs=23 with_warnings=33 cs/shapes=2196/624=3.52 pratio=2.39 n=76 |
| `check__default__a4b00f2c+1cc44e8a` | 2026-09-15 | programs=77 compile_fail=8 run_fail=32 stdout_differs=24 with_warnings=32 cs/shapes=2138/629=3.40 pratio=2.31 n=76 |
| `check__default__eae659d0+abdf2b26` | 2026-09-14 | programs=77 compile_fail=7 run_fail=33 stdout_differs=24 with_warnings=33 cs/shapes=2138/629=3.40 pratio=2.31 n=76 |
| `check__PYC_CSBACKTRACK_1__53719b06+76b5905a` | 2026-09-14 | programs=77 compile_fail=5 run_fail=36 stdout_differs=23 with_warnings=34 cs/shapes=2196/624=3.52 pratio=2.39 n=76 |
| `check__default__53719b06+76b5905a` | 2026-09-14 | programs=77 compile_fail=7 run_fail=33 stdout_differs=24 with_warnings=33 cs/shapes=2138/629=3.40 pratio=2.31 n=76 |
| `check__PYC_CSBACKTRACK_1__53719b06+eef5407d` | 2026-09-14 | programs=77 compile_fail=7 run_fail=34 stdout_differs=23 with_warnings=33 cs/shapes=2130/626=3.40 pratio=2.31 n=76 |
| `check__default__53719b06+f20ea8ee` | 2026-09-14 | programs=77 compile_fail=7 run_fail=33 stdout_differs=24 with_warnings=33 cs/shapes=2138/629=3.40 pratio=2.31 n=76 |
| `compile__PYC_CSKEYSETS_1__04a17bf0+df693813` | 2026-09-14 | programs=77 compile_fail=7 run_fail=0 stdout_differs=0 with_warnings=33 cs/shapes=2267/617=3.67 pratio=2.52 n=76 |
| `compile__IFA_DBG_RECVCARD_1__30713208+77498125` | 2026-09-14 | programs=77 compile_fail=7 run_fail=0 stdout_differs=0 with_warnings=33 cs/shapes=2138/629=3.40 pratio=2.31 n=76 |
| `compile__IFA_DBG_ELEMCONF_1__bac03605+2221ce95` | 2026-09-14 | programs=77 compile_fail=7 run_fail=0 stdout_differs=0 with_warnings=33 cs/shapes=2138/629=3.40 pratio=2.31 n=76 |
| `compile__IFA_DBG_ELEMCONF_1__bac03605+a2a6cafe` | 2026-09-14 | programs=77 compile_fail=7 run_fail=0 stdout_differs=0 with_warnings=33 cs/shapes=2138/629=3.40 pratio=2.31 n=76 |
| `compile__PYC_PROMOTELATE_1__5dbfb6f2+3488e405` | 2026-09-14 | programs=77 compile_fail=8 run_fail=0 stdout_differs=0 with_warnings=29 cs/shapes=2169/640=3.39 pratio=2.33 n=75 |
| `check__default__e9c75656+824cf606` | 2026-09-12 | programs=77 compile_fail=7 run_fail=33 stdout_differs=24 with_warnings=33 cs/shapes=2138/629=3.40 pratio=2.31 n=76 |
| `check__default__de1f14dc+1f4254e8` | 2026-09-12 | programs=77 compile_fail=2 run_fail=34 stdout_differs=27 with_warnings=36 cs/shapes=2768/627=4.41 pratio=2.98 n=76 |
| `compile__default__de1f14dc+1f4254e8` | 2026-09-12 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=36 cs/shapes=2768/627=4.41 pratio=2.98 n=76 |
| `compile__PYC_CSDCPA1_2__576b4b75` | 2026-09-12 | programs=77 compile_fail=7 run_fail=0 stdout_differs=0 with_warnings=33 cs/shapes=2138/629=3.40 pratio=2.31 n=76 |
| `check__default__b0ee5bb9+0fa284f7` | 2026-09-12 | programs=77 compile_fail=2 run_fail=34 stdout_differs=27 with_warnings=36 cs/shapes=2768/627=4.41 pratio=2.98 n=76 |
| `compile__default__b0ee5bb9+0fa284f7` | 2026-09-12 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=36 cs/shapes=2768/627=4.41 pratio=2.98 n=76 |
| `check__default__4509936e+12802374` | 2026-09-12 | programs=77 compile_fail=2 run_fail=34 stdout_differs=27 with_warnings=36 cs/shapes=2765/626=4.42 pratio=2.98 n=76 |
| `compile__default__4509936e+12802374` | 2026-09-12 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=36 cs/shapes=2765/626=4.42 pratio=2.98 n=76 |
| `check__default__2c1a8e8f+e7b8451f` | 2026-09-12 | programs=77 compile_fail=2 run_fail=36 stdout_differs=26 with_warnings=38 cs/shapes=2753/625=4.40 pratio=2.97 n=76 |
| `compile__default__2c1a8e8f+71bec4dd` | 2026-09-12 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=38 cs/shapes=2753/625=4.40 pratio=2.97 n=76 |
| `check__default__ae80a6ed+240f6fe9` | 2026-09-12 | programs=77 compile_fail=2 run_fail=38 stdout_differs=24 with_warnings=40 cs/shapes=2744/624=4.40 pratio=2.98 n=76 |
| `compile__default__ae80a6ed+7a8b764e` | 2026-09-12 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=40 cs/shapes=2744/624=4.40 pratio=2.98 n=76 |
| `compile__default__ae80a6ed+8aae3c6b` | 2026-09-11 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `compile__default__ae80a6ed+eeea0b01` | 2026-09-11 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `compile__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_VIOLCS_3_PYC_CSMEMBER_1_PYC_CSCONTENT_1_PYC_WALKCTX_1_PYC_CSCALLSITE_3_PYC_CONTAINERUNION_1__39079fd9+99c0e972` | 2026-09-10 | programs=77 compile_fail=4 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=2449/622=3.94 pratio=2.65 n=76 |
| `compile__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_VIOLCS_3_PYC_CSMEMBER_1_PYC_CSCONTENT_1_PYC_WALKCTX_1__39079fd9+99c0e972` | 2026-09-10 | programs=77 compile_fail=3 run_fail=0 stdout_differs=0 with_warnings=44 cs/shapes=2403/618=3.89 pratio=2.63 n=76 |
| `compile__PYC_CSCALLSITE_3_PYC_CONTAINERUNION_1__39079fd9+99c0e972` | 2026-09-10 | programs=77 compile_fail=3 run_fail=0 stdout_differs=0 with_warnings=42 cs/shapes=2723/625=4.36 pratio=2.96 n=76 |
| `compile__default__39079fd9+99c0e972` | 2026-09-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `compile__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_VIOLCS_3_PYC_CSMEMBER_1_PYC_CSCONTENT_1_PYC_WALKCTX_1_PYC_CSCALLSITE_3_PYC_CONTAINERUNION_1__39079fd9+d47b9ae7` | 2026-09-10 | programs=77 compile_fail=5 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=2490/623=4.00 pratio=2.69 n=76 |
| `compile__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_VIOLCS_3_PYC_CSMEMBER_1_PYC_CSCONTENT_1_PYC_WALKCTX_1__39079fd9+474d0ecd` | 2026-09-10 | programs=77 compile_fail=3 run_fail=0 stdout_differs=0 with_warnings=44 cs/shapes=2403/618=3.89 pratio=2.63 n=76 |
| `compile__PYC_CSCALLSITE_3_PYC_CONTAINERUNION_1__39079fd9+474d0ecd` | 2026-09-10 | programs=77 compile_fail=3 run_fail=0 stdout_differs=0 with_warnings=42 cs/shapes=2724/625=4.36 pratio=2.96 n=76 |
| `compile__default__39079fd9+474d0ecd` | 2026-09-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `compile__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_VIOLCS_3_PYC_CSMEMBER_1_PYC_CSCONTENT_1_PYC_WALKCTX_1__b847e122+a1c45574` | 2026-09-10 | programs=77 compile_fail=3 run_fail=0 stdout_differs=0 with_warnings=44 cs/shapes=2403/618=3.89 pratio=2.63 n=76 |
| `compile__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_VIOLCS_3_PYC_CSMEMBER_1_PYC_CSCONTENT_1__b847e122+a1c45574` | 2026-09-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=45 cs/shapes=2406/617=3.90 pratio=2.64 n=76 |
| `compile__PYC_WALKCTX_1__b847e122+a1c45574` | 2026-09-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=2749/625=4.40 pratio=2.98 n=76 |
| `compile__default__b847e122+a1c45574` | 2026-09-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `compile__PYC_WALKCTX_1__b847e122+4c0f07cf` | 2026-09-10 | programs=77 compile_fail=3 run_fail=0 stdout_differs=0 with_warnings=42 cs/shapes=2743/627=4.37 pratio=2.98 n=76 |
| `compile__default__b847e122+153e711e` | 2026-09-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `compile__PYC_VIOLCS_3_PYC_CSMEMBER_1_PYC_CSCONTENT_1__5cb76a2b+09c163b7` | 2026-09-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=44 cs/shapes=2826/625=4.52 pratio=3.03 n=76 |
| `compile__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_VIOLCS_3_PYC_CSMEMBER_1_PYC_CSCONTENT_1__5cb76a2b+09c163b7` | 2026-09-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=45 cs/shapes=2406/617=3.90 pratio=2.64 n=76 |
| `compile__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_VIOLCS_3_PYC_CSMEMBER_1__af467129+3e48560d` | 2026-09-10 | programs=77 compile_fail=3 run_fail=0 stdout_differs=0 with_warnings=44 cs/shapes=2505/624=4.01 pratio=2.73 n=76 |
| `compile__PYC_CSDCPA1_2_PYC_CSLADDER_3__af467129+3e48560d` | 2026-09-10 | programs=77 compile_fail=7 run_fail=0 stdout_differs=0 with_warnings=39 cs/shapes=2091/626=3.34 pratio=2.27 n=76 |
| `compile__PYC_VIOLCS_3_PYC_CSMEMBER_1__af467129+3e48560d` | 2026-09-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=44 cs/shapes=2816/625=4.51 pratio=3.02 n=76 |
| `compile__default__af467129+3e48560d` | 2026-09-10 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_NILSTORE_0__ae16c44e+0e9deefa` | 2026-09-09 | programs=77 compile_fail=6 run_fail=38 stdout_differs=22 with_warnings=39 cs/shapes=2080/622=3.34 pratio=2.27 n=76 |
| `check__default__ae16c44e+0e9deefa` | 2026-09-09 | programs=77 compile_fail=2 run_fail=38 stdout_differs=24 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `check__PYC_NILSTORE_0__ae16c44e+0e9deefa` | 2026-09-09 | programs=77 compile_fail=2 run_fail=38 stdout_differs=24 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `run__PYC_CSLADDER_3__c9d75201+3e48560d` | 2026-09-09 | programs=77 compile_fail=2 run_fail=38 stdout_differs=0 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `run__default__c9d75201+3e48560d` | 2026-09-09 | programs=77 compile_fail=2 run_fail=38 stdout_differs=0 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `run__PYC_CSDCPA1_2_PYC_CSLADDER_3__4b255036+34b996d8` | 2026-09-08 | programs=77 compile_fail=6 run_fail=38 stdout_differs=0 with_warnings=39 cs/shapes=2080/622=3.34 pratio=2.27 n=76 |
| `run__default__4b255036+34b996d8` | 2026-09-08 | programs=77 compile_fail=2 run_fail=38 stdout_differs=0 with_warnings=43 cs/shapes=2740/625=4.38 pratio=2.97 n=76 |
| `run__PYC_CSDCPA1_2_PYC_CSLADDER_3__7392cc64+3e48560d` | 2026-09-08 | programs=77 compile_fail=7 run_fail=37 stdout_differs=0 with_warnings=39 cs/shapes=2151/620=3.47 pratio=2.35 n=76 |
| `run__default__fb66657f+da5596e9` | 2026-09-08 | programs=77 compile_fail=2 run_fail=38 stdout_differs=0 with_warnings=43 cs/shapes=2736/621=4.41 pratio=2.98 n=76 |
| `run__PYC_NOMARKSETTER_1__fb04429f+acdd4e77` | 2026-09-08 | programs=77 compile_fail=3 run_fail=38 stdout_differs=0 with_warnings=42 cs/shapes=2727/621=4.39 pratio=2.97 n=76 |
| `run__PYC_HARDREUSE_4__1fb1a7fa+ce202159` | 2026-09-08 | programs=77 compile_fail=7 run_fail=35 stdout_differs=0 with_warnings=38 cs/shapes=2713/622=4.36 pratio=2.94 n=76 |
| `run__PYC_NOTYPEMARKS_1__1fb1a7fa+612fad5c` | 2026-09-08 | programs=77 compile_fail=2 run_fail=38 stdout_differs=0 with_warnings=43 cs/shapes=2736/621=4.41 pratio=2.98 n=76 |
| `run__default__8231193a+dd84ee63` | 2026-09-08 | programs=77 compile_fail=2 run_fail=39 stdout_differs=0 with_warnings=43 cs/shapes=2736/621=4.41 pratio=2.98 n=76 |
| `run__PYC_NOMARK_2__8231193a+3e48560d` | 2026-09-08 | programs=77 compile_fail=2 run_fail=38 stdout_differs=0 with_warnings=43 cs/shapes=2736/621=4.41 pratio=2.98 n=76 |
| `run__PYC_CSDCPA1_2_PYC_CSLADDER_3__4467f71d+e06e125d` | 2026-09-08 | programs=77 compile_fail=7 run_fail=37 stdout_differs=0 with_warnings=39 cs/shapes=2153/622=3.46 pratio=2.35 n=76 |
| `run__default__4467f71d+e06e125d` | 2026-09-08 | programs=77 compile_fail=2 run_fail=38 stdout_differs=0 with_warnings=43 cs/shapes=2736/621=4.41 pratio=2.98 n=76 |
| `run__PYC_CSSPLIT_0__d0780ee8+3e48560d` | 2026-09-08 | programs=77 compile_fail=2 run_fail=38 stdout_differs=0 with_warnings=43 cs/shapes=2762/621=4.45 pratio=2.99 n=76 |
| `check__default__5a411e2d+cb3eef98` | 2026-09-08 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3713/626=5.93 pratio=3.89 n=76 |
| `check__default__4a149bc0+3e48560d` | 2026-09-08 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3713/626=5.93 pratio=3.89 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3__3e8dcb10+9bc3c367` | 2026-09-07 | programs=77 compile_fail=3 run_fail=39 stdout_differs=24 with_warnings=43 cs/shapes=2342/610=3.84 pratio=2.58 n=76 |
| `check__default__3e8dcb10+9bc3c367` | 2026-09-07 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3713/626=5.93 pratio=3.89 n=76 |
| `check__default__8a9e56e6+33825165` | 2026-09-07 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3713/626=5.93 pratio=3.89 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_CSDEFPART_2__8a9e56e6+c003c82d` | 2026-09-07 | programs=77 compile_fail=3 run_fail=39 stdout_differs=24 with_warnings=43 cs/shapes=2328/609=3.82 pratio=2.57 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3__8a9e56e6+c0bc742e` | 2026-09-07 | programs=77 compile_fail=6 run_fail=39 stdout_differs=22 with_warnings=41 cs/shapes=2375/617=3.85 pratio=2.60 n=76 |
| `check__default__8a9e56e6+c0bc742e` | 2026-09-07 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3713/626=5.93 pratio=3.89 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3__20f76f27+a206be07` | 2026-09-07 | programs=77 compile_fail=4 run_fail=39 stdout_differs=23 with_warnings=42 cs/shapes=3281/622=5.27 pratio=3.55 n=76 |
| `check__default__20f76f27+a206be07` | 2026-09-07 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3713/626=5.93 pratio=3.89 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_CSDEFSPLIT_2__20f76f27+62a5a8d4` | 2026-09-07 | programs=77 compile_fail=4 run_fail=39 stdout_differs=23 with_warnings=42 cs/shapes=3260/627=5.20 pratio=3.49 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3__20f76f27+62a5a8d4` | 2026-09-07 | programs=77 compile_fail=5 run_fail=38 stdout_differs=23 with_warnings=41 cs/shapes=3269/616=5.31 pratio=3.52 n=76 |
| `check__default__20f76f27+1e42a1e5` | 2026-09-07 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3713/626=5.93 pratio=3.89 n=76 |
| `check__default__cbc105e3+b208dad9` | 2026-09-07 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3713/626=5.93 pratio=3.89 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_CSDEFSPLIT_2__818790f0+f3cb2d55` | 2026-09-07 | programs=77 compile_fail=4 run_fail=39 stdout_differs=23 with_warnings=42 cs/shapes=3273/627=5.22 pratio=3.45 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3__e40a5fcd+f3cb2d55` | 2026-09-07 | programs=77 compile_fail=9 run_fail=35 stdout_differs=23 with_warnings=37 cs/shapes=2835/595=4.76 pratio=3.15 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3_PYC_CSCALLSITE_2__1ab67469+f04b8e21` | 2026-09-06 | programs=77 compile_fail=10 run_fail=36 stdout_differs=21 with_warnings=37 cs/shapes=2838/590=4.81 pratio=3.15 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3__7c40f15c+a1e42239` | 2026-09-06 | programs=77 compile_fail=10 run_fail=35 stdout_differs=22 with_warnings=36 cs/shapes=2812/594=4.73 pratio=3.09 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3__7c40f15c+ab997699` | 2026-09-06 | programs=77 compile_fail=10 run_fail=35 stdout_differs=22 with_warnings=36 cs/shapes=2812/594=4.73 pratio=3.09 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3__83e0e25b+9ecbbb68` | 2026-09-06 | programs=77 compile_fail=12 run_fail=36 stdout_differs=20 with_warnings=35 cs/shapes=2825/602=4.69 pratio=3.03 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_3__27ffb6e5+a58dbd70` | 2026-09-06 | programs=77 compile_fail=12 run_fail=35 stdout_differs=23 with_warnings=37 cs/shapes=2910/599=4.86 pratio=3.17 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSLADDER_1__27ffb6e5+bb63d8e1` | 2026-09-06 | programs=77 compile_fail=13 run_fail=35 stdout_differs=22 with_warnings=35 cs/shapes=2826/584=4.84 pratio=3.10 n=76 |
| `check__PYC_CSDCPA1_2__c81a7b1a+f3cb2d55` | 2026-09-06 | programs=77 compile_fail=12 run_fail=35 stdout_differs=23 with_warnings=37 cs/shapes=2955/604=4.89 pratio=3.20 n=76 |
| `check__default__af7176ef+ac5f4016` | 2026-09-06 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3713/626=5.93 pratio=3.89 n=76 |
| `check__PYC_CSDCPA1_2_PYC_CSDEFSPLIT_0__88c773c9+f3cb2d55` | 2026-09-06 | programs=77 compile_fail=16 run_fail=35 stdout_differs=20 with_warnings=39 cs/shapes=2708/591=4.58 pratio=2.99 n=76 |
| `check__PYC_CSDCPA1_2__88c773c9+f3cb2d55` | 2026-09-06 | programs=77 compile_fail=16 run_fail=34 stdout_differs=20 with_warnings=38 cs/shapes=2764/591=4.68 pratio=3.04 n=76 |
| `check__default__ece3a980+a471d532` | 2026-09-06 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3713/626=5.93 pratio=3.89 n=76 |
| `check__PYC_CSDCPA1_2__5e012d78+8450a439` | 2026-09-05 | programs=77 compile_fail=19 run_fail=34 stdout_differs=18 with_warnings=36 cs/shapes=2716/595=4.56 pratio=2.97 n=76 |
| `check__PYC_CSDCPA1_2__3c388f22+adf4abe8` | 2026-09-05 | programs=77 compile_fail=20 run_fail=33 stdout_differs=17 with_warnings=33 cs/shapes=2540/570=4.46 pratio=2.89 n=74 |
| `compile__PYC_CSELEM_3__fc25f947+ca955581` | 2026-09-05 | programs=77 compile_fail=3 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=3060/626=4.89 pratio=3.23 n=76 |
| `compile__PYC_CSELEM_3__0ec1632e+c4905f52` | 2026-09-05 | programs=77 compile_fail=3 run_fail=0 stdout_differs=0 with_warnings=43 cs/shapes=3060/626=4.89 pratio=3.23 n=76 |
| `check__PYC_CSELEM_3_PYC_CSREJOIN_0__7e05207f+037f2f8f` | 2026-09-04 | programs=77 compile_fail=3 run_fail=38 stdout_differs=24 with_warnings=43 cs/shapes=3081/626=4.92 pratio=3.25 n=76 |
| `check__PYC_CSELEM_3__7e05207f+037f2f8f` | 2026-09-04 | programs=77 compile_fail=3 run_fail=38 stdout_differs=24 with_warnings=43 cs/shapes=3060/626=4.89 pratio=3.23 n=76 |
| `compile__default__8cceaa08+2e452100` | 2026-09-04 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 with_warnings=44 cs/shapes=3748/626=5.99 pratio=3.92 n=76 |
| `check__PYC_CSELEM_3__de9fca7d+adf4abe8` | 2026-09-04 | programs=77 compile_fail=3 run_fail=38 stdout_differs=24 with_warnings=43 cs/shapes=3081/626=4.92 pratio=3.25 n=76 |
| `check__PYC_CSELEM_3__40c21ff9+adf4abe8` | 2026-09-04 | programs=77 compile_fail=3 run_fail=38 stdout_differs=24 with_warnings=43 cs/shapes=3081/626=4.92 pratio=3.25 n=76 |
| `check__default__a935532b+adf4abe8` | 2026-09-04 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3748/626=5.99 pratio=3.92 n=76 |
| `check__default__7a1823c4` | 2026-09-04 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3748/626=5.99 pratio=3.92 n=76 |
| `check__default__5cf5baf7+1a013d49` | 2026-09-04 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 cs/shapes=3748/626=5.99 pratio=3.92 n=76 |
| `check__default__ff308aa5` | 2026-09-04 | programs=77 compile_fail=2 run_fail=39 stdout_differs=24 with_warnings=44 |
| `check__PYC_ELIDE_SLOTS_1__c82a99a8` | 2026-09-03 | programs=77 compile_fail=2 run_fail=40 stdout_differs=24 with_warnings=44 |
| `check__PYC_ELIDE_SLOTS_1__ed9c5829` | 2026-09-03 | programs=77 compile_fail=2 run_fail=43 stdout_differs=23 with_warnings=44 |
| `check__PYC_CLASSEQ_2_PYC_PREFIX_LAYOUT_1__d2742efa` | 2026-09-03 | programs=77 compile_fail=2 run_fail=43 stdout_differs=24 with_warnings=44 |
| `check__PYC_CLASSEQ_2_PYC_PREFIX_LAYOUT_1_PYC_ELIDE_SLOTS_1__2d89043e` | 2026-09-03 | programs=77 compile_fail=8 run_fail=36 stdout_differs=24 with_warnings=39 |
| `check__default__2d89043e` | 2026-09-03 | programs=77 compile_fail=3 run_fail=43 stdout_differs=24 with_warnings=43 |
| `check__default__4b6a5f40+49d048d5` | 2026-09-03 | programs=77 compile_fail=4 run_fail=42 stdout_differs=24 with_warnings=43 |
| `check__default__635d26b6+c1a28ccc` | 2026-09-01 | programs=77 compile_fail=5 run_fail=42 stdout_differs=23 with_warnings=42 |
| `check__default__e3fd890d+8e66a2b0` | 2026-09-01 | programs=77 compile_fail=3 run_fail=44 stdout_differs=23 with_warnings=44 |
| `check__default__b073a011+6142c9e1` | 2026-09-01 | programs=77 compile_fail=3 run_fail=44 stdout_differs=23 with_warnings=44 |
| `check__default__b0aa9f0b+e265215f` | 2026-09-01 | programs=77 compile_fail=3 run_fail=44 stdout_differs=23 with_warnings=44 |
| `check__PYC_CLONE_CSEQ_1__b0aa9f0b+e265215f` | 2026-09-01 | programs=77 compile_fail=4 run_fail=44 stdout_differs=22 with_warnings=43 |
| `check__default__9a2ddd0d+06523fde` | 2026-09-01 | programs=77 compile_fail=4 run_fail=43 stdout_differs=23 with_warnings=43 |
| `check__default__028c1150+7d0964f7` | 2026-08-31 | programs=77 compile_fail=5 run_fail=42 stdout_differs=23 with_warnings=42 |
| `check__default__c8fbb054+2b9aa817` | 2026-08-31 | programs=77 compile_fail=5 run_fail=41 stdout_differs=23 with_warnings=42 |
| `check__default__de4ea252+36eaaedb` | 2026-08-30 | programs=77 compile_fail=5 run_fail=41 stdout_differs=23 with_warnings=42 |
| `check__default__de4ea252` | 2026-08-30 | programs=77 compile_fail=5 run_fail=42 stdout_differs=23 with_warnings=42 |
| `check__default__f2501586` | 2026-08-29 | programs=77 compile_fail=5 run_fail=42 stdout_differs=23 with_warnings=42 |
| `check__default__f2501586+0a43ff92` | 2026-08-29 | programs=77 compile_fail=5 run_fail=41 stdout_differs=23 with_warnings=42 |

## Backfilled from the 2026-08-28 session

These predate the script, so they have no `.tsv` here — they were run by
ad-hoc scripts in a session scratch directory that is gone. Recorded so the
measurements are not repeated, with the commit whose content each ran
against.

| what | commit | result |
|---|---|---|
| compile, default | `39274bf0` (PYC_CSMOLD=3 default) | 5 fail: chess, go, linalg, othello3, sudoku5 |
| compile, `PYC_CSMOLD=3` vs default | pre-`39274bf0`, dirty | identical program for program **— but see the warning below** |
| compile, `PYC_CSELEM=3`, unbounded shape work | pre-`22f42cca`, dirty | 11 fail (+adatron, kanoodle, othello, rdb timeouts; plcfrs, quameon) |
| compile, `PYC_CSELEM=3`, shape memoized + width-capped | `22f42cca` | 9 fail (+kanoodle, plcfrs, rdb timeouts; quameon) |
| check (warnings + run rc + stdout vs CPython), default | `22f42cca` | see `check__default__22f42cca.tsv` |

**The `PYC_CSMOLD=3` A/B was run as two CONCURRENT sweeps and its one
apparent difference was an artifact.** `ac_encode` came back `rc=1` in the
baseline arm and `rc=0` in the test arm; re-run alone under the baseline it
is `rc=0`. Two sweeps contending for the machine produce spurious 400s
timeouts. Run them one at a time — the script does not enforce this.

## The 2026-08-29 A/B: issues/119, unrolled tuple `__str__`/`__hash__`

The two `f2501586` rows above are one A/B — baseline is clean `f2501586`,
the `+0a43ff92` arm is the same tree plus the issues/119 fix (unrolled
`tuple.__str__`/`__hash__`, `PYC_TUPLE_AS_LIST` defaulted on). Run
SEQUENTIALLY, with a rebuild between arms and a positive control
confirming the baseline binary still reproduced the bug.

Diffing the TSVs program-by-program, **all 77 programs are identical
except one line**:

```
< richards   0  4  134  124  -      baseline: SIGABRT
> richards   0  4    0  124  -      with fix: exit 0
```

**That is not a win, and the totals mislead.** `richards` prints `False`
ten times and `TIME 0.00`; CPython prints `True`. It went from a loud
abort to a SILENT WRONG ANSWER — the shape ifa/102 is about. It escaped
the `stdout_differs` column only because CPython itself times out on
richards (`cpy_rc=124`), so the sweep never compared the output.

It is not new wrong logic: richards has no dict, no set, no `hash()`, and
never prints a tuple, so the unrolled methods cannot change its
semantics. The baseline aborted in a polymorphic dispatch with `no branch
matched`, so that arm could not have produced the right answer either.
Both arms are wrong; only the failure mode moved. Filed as issues/120.

### Two traps this A/B walked into, for whoever runs the next one

- **`git stash -u` eats the result you just measured.** A finished
  `.tsv` is untracked, so stashing to build the baseline arm swept it
  away, and the pop then conflicted because BOTH arms had overwritten the
  same tracked corpus outputs (`shedskin_examples/**/*.ppm`, `.bmp`) and
  `INDEX.md`. Commit or copy the `.tsv` out before stashing.
- **A sweep dirties the working tree**, which changes the tree key. Any
  edit — even to `corpus_sweep.sh` itself — makes the next invocation
  MISS the cache and silently start a fresh 40-minute run. Check that a
  repeat prints `cached:` and nothing else.

## The 2026-08-30 A/B: ifa/112's `remove_unused_closures` `return` -> `break`

The two `de4ea252` rows are one A/B. Baseline is clean HEAD; the
`+36eaaedb` arm changes the `return` at `fa.cc:9382` to `break`, so that
EVERY AVar of a Var gets its unused closures cleaned rather than only
the first one reached. Run sequentially, with a rebuild between arms.

Program by program across all 77, the diff is **one line**:

```
score4   baseline run_rc=124 (timeout)   break run_rc=0 (completes)
```

**That difference is NOISE, not an effect.** Re-run alone under the SAME
(break) build, score4 gives `rc=124`, `rc=0`, `rc=124` across three
runs: its runtime straddles the 120s `-t` boundary, and CPython times
out on it too (`cpy_rc=124`, so there is no stdout oracle either). Same
shape as the `ac_encode` artifact recorded above, with one difference —
these arms were run SEQUENTIALLY, so contention is not the cause.
score4 simply sits on the limit.

So the A/B is **neutral**: no real change in compile status, warning
counts, run status or stdout anywhere in the corpus. `break` does change
the emitted C (32 structural lines on msp_ss, all additional getters,
41367 -> 41383 lines) — it is just not a change the corpus can observe.

Worth knowing for the next A/B: a program whose runtime is near `-t`
flips on its own. Check any single-program difference by re-running that
program alone, several times, under ONE build, before attributing it to
the change under test.

## The 2026-08-31 A/B: ifa/098's second defect (silent dispatch failures)

Baseline is `check__default__de4ea252+36eaaedb`, whose tree content is
identical to clean HEAD `c8fbb054` (the `+36eaaedb` arm IS what
`c8fbb054` committed) — so no baseline arm had to be re-run. The test arm
`c8fbb054+2b9aa817` adds ifa/098's `dispatched_this_pass` fix to
`collect_argument_type_violations`: an `out_edge_map` entry no longer
counts as "dispatched" unless one of its edges is in the per-pass
`EntrySet::out_edges`.

Totals are identical (`compile_fail=5 run_fail=41 stdout_differs=23
with_warnings=42`), and **program by program every difference is in the
`warns` column alone** — `compile_rc`, `run_rc`, `cpy_rc` and
`stdout_match` match on all 77. Warnings rise on 20 programs, 1615 →
2040 corpus-wide (`rubik` 67 → 176, `doom` 92 → 210, `plcfrs` 82 → 123).

That is the intended shape: the change surfaces dispatch failures that
were previously swallowed. It is *not* purely cosmetic, though —
`fa->type_violations.set_count()` gates the splitter's self-product
eviction — which is why the run/stdout columns were the ones to check,
and why `-m compile` would not have been evidence.

## 2026-08-31: corpus_sweep.sh went parallel, and CPython results are cached

`check` went from **~40 minutes to ~11** (657 s warm), and the result is
not a different measurement — validated against the serial script on the
same tree and the same `pyc` binary, **76 of 77 programs byte-identical**.

Where the time goes now, and what bounds it:

| phase | wall | bound by |
|---|---|---|
| compile, `-j32` | 311 s | `othello3` ALONE — it takes 306 s to fail |
| run, `-J8` | 334 s | the ten binaries that sit on the 120 s cap |
| CPython, `-J8` | **0 s** | 72/72 cache hits |

Total 646 s. Whether the compile phase can overlap the run phase is the
only remaining lever, and it is not obviously worth taking: `othello3`
alone is 306 of the 311 s, and running binaries under a 32-wide compile
is exactly the contention the confirmation rule below exists to detect.

The CPython cache lives in `sweeps/cpython-cache/<key>/` (gitignored, 17
MB), keyed on the corpus tree hash + uncommitted `**/*.py` + the python3
version. It is worth having because **19 of the 77 programs time out
under CPython** — 38 minutes per `check` sweep spent re-deriving a
constant that only a corpus change can move. `-C` forces a re-run.

### The one differing program, and what it taught

```
score4   serial baseline run_rc=0   parallel run_rc=124
```

Not parallelism. Re-run ALONE under this build, score4 gives `rc=124`
three times out of three (plus the run inside the confirmation pass), and
the 2026-08-30 A/B above already recorded it flipping 124/0/124 alone. It
straddles the cap. The *serial baseline's* `0` was the outlier.

### Why the confirmation rule is "rc=124 only"

The first attempt re-ran anything that used more than half its timeout:
**51 programs, 89 minutes, one finding.** The rule is now the useful half
of that. A parallel pass can only turn a completion into a timeout, never
the reverse, so `rc=124` is the only verdict contention can fabricate.

The one real fabrication it caught is worth recording: at `-J8`, CPython
reported `hq2x` as `rc=124`; alone it finishes in **116 s of a 120 s
cap**. No `-J` setting fixes a program that close to the line — only the
alone-run does. And a fabricated CPython timeout is not cosmetic: it
drops the program out of the stdout comparison entirely (`stdout_match`
becomes `-`), so `hq2x` would have silently stopped being checked. That
is why CPython's timeouts are confirmed unconditionally while the pyc
side is `-R`: the CPython answer is cached, so it is paid once per
corpus, and the pyc side measured **0 fabrications in 72 programs**.

### The cache never hit, in any session, ever

Found while testing the above, and older than any of it. The tree key is
`sha1(git diff HEAD + git status --porcelain)`, and **finishing a sweep
mutates all of its own inputs**: it writes a new untracked
`sweeps/*.tsv`, appends a row to the tracked `sweeps/INDEX.md`, and lets
every corpus binary rewrite its own output files (`chaos/py.ppm`,
`tonyjpegdecoder/tiger1.bmp`, `oliva2/oliva.pgm`, …, all tracked). So the
key computed on the next invocation never matched the one just recorded —
measured directly: three different digests off one unchanged source tree.
Every "repeat" was a fresh 40-minute sweep.

The key now excludes `sweeps/` and everything under `shedskin_examples/`
that is not a `.py`. A corpus SOURCE edit still invalidates it; a corpus
OUTPUT does not. Proven end to end: two `-m check` runs back to back, no
edits between them — 646 s, then `cached:` instantly.

One trap for whoever touches this next: it needs TWO `git` invocations,
not one clever pathspec. Git applies every `:!` exclusion *after* all
inclusions, so `-- . ':!shedskin_examples' ':(glob)shedskin_examples/**/*.py'`
silently drops the re-include and a corpus source edit stops
invalidating the key. The "must differ" case is what caught it.

### …and then the commit orphaned it anyway

Fixing the above exposed the other half. The tree key answers a HUMAN's
question — *which commit was this measured against?* — and it therefore
changes when you **commit**. So the ten minutes you just spent measuring
a change were thrown away by the very commit that landed it. Reproduced
directly: commit, re-run, watch a full sweep start.

There is now a second key answering the machine's question — *is the
thing under test the same?* — written into every new TSV as
`# content <digest>`, over the `pyc` binary (libifa is linked into it),
`__pyc__/*.py` (read at run time, not linked), every corpus `*.py`, the
`-e` overrides, the mode, and **both timeouts** — a `-t 20` sweep is not
the same measurement as a `-t 120` one, and the tree key never noticed.
Lookup tries the exact filename first, then any same-mode/same-env TSV
carrying the same content digest, reporting which one it matched.

It is deliberately conservative. `make clean` re-stamps `BUILD_VERSION`
into `version.o` and changes the binary with no source change, costing a
needless re-measure. A false MISS wastes time; a false HIT would report
a stale answer as current.

Filenames are unchanged, so nothing in this directory moved and the
five older TSVs still resolve by tree name exactly as before — they
simply carry no content line to match on.

**"Never run two sweeps concurrently" still holds** — more so now, since
one sweep already uses the whole machine.

## The 2026-09-01 A/B: ifa/121's codegen DCE

Baseline `check__default__028c1150+7d0964f7`, test arm
`check__default__9a2ddd0d+06523fde`. The change emits each function body
into its own buffer and writes out only what `init` transitively names.

Program by program across all 77, the diff is **one line, and it is a
win**:

```
< linalg   compile_rc=1   (6 C errors, all in functions this drops)
> linalg   compile_rc=0   run_rc=134
```

`linalg` was one of the five corpus compile failures; its errors
(`no matching function for call to '_CG_list_mult_internal'`) were all
inside emitted-but-unreferenced clones. **Compile failures 5 → 4.** It
still aborts at run time — ifa/102's class, expected for a program that
does not converge. `run_fail` 42 → 43 and `with_warnings` 42 → 43 are
the same event: linalg now produces a binary and a warning count where
before it produced neither.

Everything else — `run_rc`, `cpy_rc`, `stdout_match`, warning counts —
is identical on all 77 programs.

## The 2026-09-01 A/B: ifa/121's two clone-equivalence changes

Both arms ran on one tree; the second differs only by `PYC_CLONE_CSEQ=1`.
They answer different questions and got opposite verdicts.

### A — `prim_period_offset` answers instead of aborting. LANDED.

`check__default__b0aa9f0b+e265215f` vs `check__default__9a2ddd0d+06523fde`,
**one line**:

```
< go   compile_rc=1   (fail: missmatched offsets)
> go   compile_rc=0   run_rc=139
```

`prim_period_offset` has exactly one caller — `ES_FN::equivalent` — and it
called `fail()` when a union receiver's member classes disagreed about a
field's offset, killing the compile from inside an equivalence QUESTION.
`go` is the only corpus program that hits it. It now returns a
`kOffsetAmbiguous` sentinel and the predicate answers "not equivalent",
which is conservative: strictly more splitting than a merge would be.
Compile failures **4 → 3**. `go` then core-dumps, so it moves into
ifa/102's compiles-then-crashes bucket rather than becoming a working
program — an honest improvement, not a win.

### B — let the `cssyms` loop decide clone equivalence. REJECTED.

`check__PYC_CLONE_CSEQ_1__b0aa9f0b+e265215f`, same tree plus the
coarsening, **two lines** — one of them a regression:

```
  go        compile_rc=1 -> 0     (this is A's doing, not B's)
  voronoi2  compile_rc=0 -> 1     REGRESSION
```

`voronoi2` compiled AND ran at the baseline; under B it fails with
`no matching function for call to '_CG_f_16022_133'` — issue 097's exact
signature, a call site whose argument type diverges from the merged
callee's formal. So CreationSet equivalence plus the offset check is
still not sufficient evidence to merge two contours.

It was tempting: pygmy goes 244 → 183 clones with a byte-identical
rendered image, and both e2e suites stay at 308/0 (only two ifa-test
goldens move, `clone` and `dce` on `iterator_missing_field`, `funs=4 → 3`
— `codegen-c` is unchanged, because the merged clone was one the
ifa/121 DCE already dropped). **The test suites do not see this
regression at all.** Only the corpus does, which is the whole argument
for running it on anything touching clone equivalence.

## 2026-09-01: zero-width struct placeholders (ifa/121)

`check__default__b073a011+6142c9e1` vs `check__default__b0aa9f0b+e265215f`:
**identical on all 77 programs**, no column changed.

The struct emitter must emit a member for every `has` index — eliding one
breaks the `eN` numbering that several access sites compute independently
— but the typeless ones do not need STORAGE. `_CG_void eN;` became
`char eN[0];`: **7078 placeholders across 60 programs, 56624 bytes of
struct storage removed**, pygmy's rendered image byte-identical.

## 2026-09-01: ifa/122's layout check made fatal

`check__default__635d26b6+c1a28ccc` vs `check__default__e3fd890d+8e66a2b0`,
a two-line diff and both lines are the intended trade:

```
< bh   compile_rc=0  run_rc=139     > bh   compile_rc=1
< go   compile_rc=0  run_rc=139     > go   compile_rc=1
```

`compile_fail` **3 → 5**, `run_fail` **44 → 42**. Nothing else in the
corpus trips the check — the same two programs the census found, and no
surprises from making it an error.

This is a deliberate regression in the "programs that build" column and
not a regression in anything that worked: both already produced a
segfault (`go`) and a corrupted heap (`bh`), and ifa/123 traced `go`'s
crash to exactly the construct the check names. Unlike a type violation,
a layout violation has no permissive meaning — there is no runtime check
to insert, only a program that reads one class's field through another's
layout — so it is fatal in every mode rather than gated on
`fruntime_errors`.
| `compile__PYC_LLVM_1__eb635d2a` | 2026-11-06 | programs=77 compile_fail=2 run_fail=0 stdout_differs=0 unverifiable=0 with_warnings=18 cs/shapes=2670/798=3.35 pratio=2.27 n=76 |
| `check__default__eb635d2a` | 2026-11-06 | programs=77 compile_fail=1 run_fail=0 stdout_differs=1 unverifiable=0 with_warnings=21 cs/shapes=2670/798=3.35 pratio=2.27 n=76 |
