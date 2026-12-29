// SPDX-License-Identifier: BSD-3-Clause
#include "python_ifa_int.h"
#include "python_parse.h"
#include <algorithm>
#include <map>
#include <functional>
#include <set>
#include <string>
#include <vector>

#include "codegen/codegen_common.h"

#ifdef USE_LLVM
#include "codegen/llvm.h"
#endif

static void build_environment(PycModule *mod, PycCompiler &ctx) {
  ctx.mod = mod;
  ctx.node = mod->pymod;
  enter_scope(ctx);
  scope_sym(ctx, sym_int);
  scope_sym(ctx, sym_float);
  scope_sym(ctx, sym_complex);
  scope_sym(ctx, sym_string);
  scope_sym(ctx, sym_bytes);
  scope_sym(ctx, sym_list);
  scope_sym(ctx, sym_tuple);
  scope_sym(ctx, sym_bool);
  scope_sym(ctx, sym_true);
  scope_sym(ctx, sym_false);
  scope_sym(ctx, sym_nil);
  scope_sym(ctx, sym_nil_type);
  scope_sym(ctx, sym_any);
  scope_sym(ctx, sym_anytype, "__pyc_class_type__");
  scope_sym(ctx, sym_function, "__pyc_function_type__");
  scope_sym(ctx, sym_closure, "__pyc_closure_type__");
  scope_sym(ctx, sym_unknown);
  scope_sym(ctx, sym_object);
  scope_sym(ctx, sym_super);
  scope_sym(ctx, sym_uint8, "__pyc_char__");
  scope_sym(ctx, sym_operator, "__pyc_operator__");
  scope_sym(ctx, sym_primitive, "__pyc_primitive__");
#define P(_x) scope_sym(ctx, sym_##_x);
#include "pyc_symbols.h"
  exit_scope(ctx);
}

static void build_init(Code *code) {
  Sym *fn = sym___main__;
  fn->cont = new_sym();
  fn->ret = sym_nil;
  if1_send(if1, &code, 4, 0, sym_primitive, sym_reply, fn->cont, fn->ret);
  if1_closure(if1, fn, code, 1, &fn);
}

static void c_call_transfer_function(PNode *pn, EntrySet *es) {
  AVar *a = make_AVar(pn->rvals[2], es);
  AVar *result = make_AVar(pn->lvals[0], es);
  // either provide an example or an explicity type (which will be a meta_type)
  if (a->out->n == 1 && a->out->v[0]->sym->is_meta_type)
    update_gen(result, make_abstract_type(a->out->v[0]->sym->meta_type));
  else
    flow_vars(a, result);
}

// The __pyc_c_call__ targets whose declared argument types are real
// constraints, not placeholders a C macro reinterprets (see the
// whitelist rationale in c_call_codegen). cg_emit_llvm.cc keeps its own
// copy of this list.
static bool is_strict_c_call(cchar *name) {
  return name && (!strcmp(name, "_CG_str_eq") || !strcmp(name, "_CG_str_ne") || !strcmp(name, "_CG_str_lt") ||
                  !strcmp(name, "_CG_str_le") || !strcmp(name, "_CG_str_gt") || !strcmp(name, "_CG_str_ge") ||
                  !strcmp(name, "_CG_fopen") || !strcmp(name, "_CG_chr") || !strcmp(name, "_CG_ord") ||
                  !strcmp(name, "_CG_str_to_int64_base") || !strcmp(name, "_CG_strcat"));
}

// A strict target's arguments, checked in FA against their declared
// types. Codegen used to be the only check, and under the default
// permissive mode it emitted a runtime assert with no diagnostic at all:
// pygasus's `ord(f.read(1))` passed `bytes` to `_CG_ord`'s `str`, compiled
// silently, and aborted at startup. Recorded here, the mismatch is an
// ordinary type violation -- fatal (ifa/158), reported at the call with
// its call chain. The codegen checks stay as a backstop.
//
// The rule is c_call_arg_type_mismatch's, on FA's per-CreationSet types
// rather than codegen's C representations: any two numeric types agree;
// a numeric and a non-numeric one never do; two non-numeric types must
// be the same type. `None` is skipped -- a `{None, str}` argument is a
// pointer, and a None reaching the call is ifa/164's concern.
static void c_call_check_function(PNode *pn, EntrySet *es) {
  if (!is_strict_c_call(pn->rvals[3]->sym->constant)) return;
  for (int i = 5; i < pn->rvals.n; i += 2) {
    Sym *declared = unalias_type(pn->rvals[i - 1]->sym);
    if (!declared) continue;
    AVar *arg = make_AVar(pn->rvals[i], es);
    Vec<CreationSet *> bad;
    for (CreationSet *cs : arg->out->sorted) {
      if (!cs || !cs->sym) continue;
      Sym *t = cs->sym->type;
      if (!t || t == declared || t == sym_nil_type) continue;
      if (declared->num_kind && t->num_kind) continue;
      bad.add(cs);
    }
    if (bad.n) type_violation(ATypeViolation_kind::PRIMITIVE_ARGUMENT, arg, make_AType(bad), make_AVar(pn->lvals[0], es));
  }
}

static void c_call_codegen(FILE *fp, PNode *n, Fun *f) {
  cchar *name = n->rvals[3]->sym->constant;
  if (name && !strcmp(name, "__pyc_net_wait_read__")) {
    fprintf(fp, "co_await _CG_Await_Net_Read{(int)%s};\n", n->rvals[5]->cg_string);
    return;
  }
  if (name && !strcmp(name, "__pyc_net_wait_write__")) {
    fprintf(fp, "co_await _CG_Await_Net_Write{(int)%s};\n", n->rvals[5]->cg_string);
    return;
  }
  if (name && !strcmp(name, "__pyc_sleep__")) {
    fprintf(fp, "co_await _CG_Await_Sleep{(double)%s};\n", n->rvals[5]->cg_string);
    return;
  }
  // issue 077 (extended by 096): __pyc_c_call__(ret_type, name, type1,
  // arg1, type2, arg2, ...) declares each argument's expected type
  // explicitly (the Vars at rvals[4], rvals[6], ... -- the odd
  // offsets from 5 below are the actual argument VALUES). Dispatch
  // that picked this __pyc_c_call__-based dunder body (e.g.
  // str.__eq__) only checked the RECEIVER's type; nothing has ever
  // verified the OTHER arguments still match what's declared here. A
  // salvage-degraded operand reaching such a call (issue 076's
  // mechanism, or any similar imprecision) can let them diverge --
  // printing the mismatched argument verbatim produces C the call was
  // never built to accept (e.g. _CG_str_eq(t2, <int64 value>), or
  // msp_ss.py's issue 096 repro: _CG_fopen(t2, <_CG_any value>)).
  //
  // Deliberately scoped to a whitelist of specific target names, NOT
  // applied to every __pyc_c_call__ site. Discovered the hard way
  // (three rounds of false positives against the full corpus, ~200
  // failures down to 14, before 077 found this): some __pyc_c_call__
  // sites declare a type that DOESN'T match what's actually passed,
  // on purpose, because the underlying C macro does its own internal
  // conversion -- e.g. __pyc__/04_sequence.py's `list.__add__`
  // declares `int, l` for `l`, a whole LIST, because `_CG_list_add`'s
  // macro (pyc_c_runtime.h) runs each side through `_CG_to_list(...)`
  // regardless of the nominal declared type. A per-argument type
  // check can't distinguish "this declared type is a real constraint"
  // from "this declared type is a placeholder the macro will
  // reinterpret" without per-call-site knowledge nothing in the IR
  // currently carries -- so this only runs for names individually
  // confirmed, by inspection of pyc_c_runtime.h, to take their
  // declared types literally. Each addition below issue 077's
  // original str-comparison family was verified this way for 096:
  // `_CG_fopen`/`_CG_str_to_int64_base`/`_CG_ord` take a real `char*`
  // path/string argument (no macro-level reinterpretation); `_CG_chr`
  // takes a real `int`; `_CG_strcat` (bytes.__add__/__radd__,
  // 01b_bytes.py) takes two real `bytes` operands, unlike
  // `_CG_list_add`'s deliberately-erased second argument.
  bool strict_c_call = is_strict_c_call(name);
  // The mismatch judgment itself (unalias_type() for Type_ALIAS
  // declared types like `int`; tolerating any two numeric types
  // regardless of width/precision; requiring exact cg_string
  // agreement -- and thus correctly flagging, not exempting -- a
  // pointer-representable actual like `_CG_any` reaching a call that
  // declares a real pointer type -- see sudoku2.py's str.__ne__
  // history, ifa/issues/closed/077) lives in
  // c_call_arg_type_mismatch() (ifa/if1/sym.{h,cc}) so cg_emit_llvm.cc's
  // LLVM-backend counterpart (issue 096 design point 4) shares it
  // rather than re-deriving the same two false-positive fixes.
  //
  // A BACKSTOP since c_call_check_function: FA now records these
  // mismatches as type violations, which are fatal (ifa/158), so a
  // program reaching here means FA saw a type codegen does not -- a
  // `_CG_any` actual, or a representation the per-CreationSet rule
  // considers equal.
  for (int i = 5; strict_c_call && i < n->rvals.n; i += 2) {
    bool mismatch = c_call_arg_type_mismatch(n->rvals[i - 1]->sym, n->rvals[i]->type);
    if (mismatch) {
      if (!fruntime_errors) fail("argument type mismatch at C call '%s'", name ? name : "?");
      // cg.cc's c_prim_primitive (this function's only
      // caller) already wrote the "lval = " prefix -- or, if the
      // result is dead, just "  " -- before invoking this cgfn, so
      // this has to complete a valid C EXPRESSION, not a standalone
      // statement. The comma operator lets the always-firing assert
      // run first; the trailing dummy value is never reached (assert
      // aborts) and only needs to typecheck against the destination.
      if (n->lvals.n && n->lvals[0]->cg_string)
        fprintf(fp, "(assert(!\"runtime error: C call argument type mismatch\"), (%s)0);\n",
                n->lvals[0]->type ? n->lvals[0]->type->cg_string : "int");
      else
        fputs("(assert(!\"runtime error: C call argument type mismatch\"), 0);\n", fp);
      return;
    }
  }
  // issues/114: cast the result to the DECLARED type. __pyc_c_call__'s
  // first argument says what the call yields as far as FA is
  // concerned, and that no longer always matches the C function's own
  // return type -- _CG_generator_value returns a machine word while
  // the declared type is now whatever the generator yields. The word
  // IS the pointer. A no-op when the two already agree.
  if (n->lvals.n && n->lvals[0]->cg_string && n->lvals[0]->type && n->lvals[0]->type->cg_string)
    fprintf(fp, "(%s)", n->lvals[0]->type->cg_string);
  fputs(name, fp);
  fputs("(", fp);
  int first = 1;
  // issues/114: for pyc's own generator entry points, cast each
  // int-declared argument to `long long`. Their handle argument is a
  // machine word but now arrives typed `{None, <yielded>}`, and
  // passing that verbatim is a C++ overload-resolution failure.
  //
  // Scoped to `_CG_generator_*` deliberately: a blanket argument cast
  // is NOT safe, because some sites declare a type that does not match
  // what they pass on purpose -- list.__add__ declares `int` for a
  // whole LIST because _CG_list_add runs each side through
  // _CG_to_list, and casting there would destroy the pointer.
  bool cast_args = name && !strncmp(name, "_CG_generator_", 14);
  for (int i = 5; i < n->rvals.n; i += 2) {
    if (!first) {
      fputs(", ", fp);
    } else
      first = 0;
    if (cast_args && n->rvals[i - 1] && n->rvals[i - 1]->sym && n->rvals[i - 1]->sym->name &&
        !strcmp(n->rvals[i - 1]->sym->name, "int"))
      fputs("(long long)", fp);
    fputs(n->rvals[i]->cg_string, fp);
  }
  fputs(");\n", fp);
}

static void format_string_transfer_function(PNode *pn, EntrySet *es) {
  AVar *result = make_AVar(pn->lvals[0], es);
  update_gen(result, make_abstract_type(sym_string));
}

static void to_str_transfer_function(PNode *pn, EntrySet *es) {
  AVar *result = make_AVar(pn->lvals[0], es);
  update_gen(result, make_abstract_type(sym_string));
}

// issues/040: a %d/%i/%o/%x/%X/%u/%c spec receiving a float argument
// (or %f/%e/%g/%E/%G receiving an int argument) is undefined behavior
// in C -- vsnprintf's va_arg(int)/va_arg(double) reads the wrong
// register class (x86-64 SysV: float/double varargs pass via XMM,
// while an integer specifier's va_arg reads the general-purpose/stack
// save area) -- garbage, not a truncated or promoted value, unlike
// Python's own %d/%f which happily accept either. Only fixable when
// the format string is a compile-time constant we can parse here
// (matches this same primitive's existing %s-stringification scope
// boundary, python_ifa_build_if1.cc's __mod__ handling -- non-constant
// formats keep the old, unchecked behavior; per-argument types, by
// contrast, are only known this late, post-FA, not at that frontend
// site).
static void collect_format_convs(cchar *fmt, Vec<char> &convs) {
  for (cchar *p = fmt; *p; p++) {
    if (*p != '%') continue;
    p++;
    if (*p == '%') continue;
    while (*p && (strchr("-+ #0", *p) || (*p >= '0' && *p <= '9') || *p == '.')) p++;
    if (*p) convs.add(*p);
  }
}

// issues/165: a Python `%d` is rewritten to `%lld` by
// _CG_widen_int_convs (pyc_c_runtime.h), because the value it reads is
// int64 -- so the emitter's job is to make sure it REALLY is. That was
// only half true before: an int-typed argument was passed at its own
// width, which for `_CG_bool` (uint8) or `_CG_int` (32-bit) is narrower
// than the conversion now reads.
//
// `%c` is the exception: C's `%c` consumes an `int`, and the rewrite
// leaves it alone, so cast to `(int)` and not `(int64)`.
//
// The pre-existing issues/040 case -- a float reaching an integer
// conversion, or an int reaching a float one -- is the same fix and is
// kept: on x86-64 SysV the two land in different register classes, so a
// mismatch is not a truncation but garbage.
static bool fmt_arg_is_numeric(Sym *t) {
  if (!t) return false;
  return t->num_kind == IF1_NUM_KIND_INT || t->num_kind == IF1_NUM_KIND_UINT ||
         t->num_kind == IF1_NUM_KIND_FLOAT || t == sym_bool;
}

// Emit the cast that makes `t` match `conv`. conv == 0 means the format
// string is not a compile-time constant, so the conversion is unknown:
// widen an integer to int64 anyway (that is what the rewrite will read)
// and leave a float alone, since nothing can be inferred for it.
static void format_string_emit_cast(FILE *fp, Sym *t, char conv) {
  if (!fmt_arg_is_numeric(t)) return;
  bool is_float = t->num_kind == IF1_NUM_KIND_FLOAT;
  if (!conv) {
    if (!is_float) fputs("(int64)", fp);
  } else if (strchr("diouxX", conv)) {
    fputs("(int64)", fp);
  } else if (conv == 'c') {
    fputs("(int)", fp);
  } else if (strchr("feEgGF", conv) && !is_float) {
    fputs("(double)", fp);
  }
}

static void format_string_emit_arg(FILE *fp, Var *av, char conv) {
  fputs(", ", fp);
  format_string_emit_cast(fp, av->type, conv);
  fputs(av->cg_string, fp);
}

// issues/172: what a resume by next() delivers to a paused `x = yield`.
// CPython delivers None -- except that the FIRST resume, which starts the
// body, delivers nothing at all, since no yield is paused yet. The
// generator's `sendval` cell is a field, and field types are flow-
// insensitive, so the priming next() of the common `next(g);
// g.send(5)` idiom puts a None in the cell that is never read, and `x`
// types as {None, int}, which has no representation.
//
// So `__pyc_advance__` stores `__pyc_resume_none__(self, self.sendval)`.
// For a generator object (CreationSet) recorded in pyc_send_none_zero it
// yields the cell's own types without None -- at run time a zero of that
// type -- and None otherwise. The record is a DECISION, taken by reanalyze
// (pyc_record_send_none_cells) on converged types and kept across passes,
// so this transfer is monotone within a pass. It is an ACCOMMODATION: a
// non-priming next() into a scalar cell reads 0 where CPython gives None.
// Permissive only (PYC_SEND_NONE_ZERO), it warns, and --strict refuses.
static std::set<CreationSet *> pyc_send_cells;      // every generator object seen here
static std::set<CreationSet *> pyc_send_none_zero;  // the decisions

static void resume_none_transfer_function(PNode *pn, EntrySet *es) {
  AVar *gen = make_AVar(pn->rvals[2], es);
  AVar *cell = make_AVar(pn->rvals[3], es);
  AVar *result = make_AVar(pn->lvals[0], es);
  bool any_nil = false;
  for (CreationSet *cs : gen->out->sorted) {
    if (!cs) continue;
    pyc_send_cells.insert(cs);
    if (!pyc_send_none_zero.count(cs)) any_nil = true;
  }
  if (any_nil) update_gen(result, make_abstract_type(sym_nil_type));
  if (gen->out->sorted.n && !any_nil) {
    // The cell's own types, None excluded: the self-loop through the cell
    // adds nothing the send() stores have not.
    Vec<CreationSet *> keep;
    for (CreationSet *c : cell->out->sorted)
      if (c && c->sym && c->sym->type != sym_nil_type) keep.add(c);
    if (keep.n) update_gen(result, make_AType(keep));
  }
}

static void resume_none_codegen(FILE *fp, PNode *n, Fun *f) {
  if (!n->lvals.n || !n->lvals[0]->cg_string) return;
  fprintf(fp, "%s = 0;\n", n->lvals[0]->cg_string);
}

bool pyc_record_send_none_cells() {
  static int accept = -1;
  if (accept < 0) {
    cchar *v = getenv("PYC_SEND_NONE_ZERO");
    accept = runtime_errors && (!v || atoi(v));
  }
  static std::set<CreationSet *> noted;  // --strict: each refused cell once
  bool again = false;
  // By id, not by pointer: the warnings' order must not follow heap layout.
  std::vector<CreationSet *> cells(pyc_send_cells.begin(), pyc_send_cells.end());
  std::sort(cells.begin(), cells.end(), [](CreationSet *a, CreationSet *b) { return a->id < b->id; });
  for (CreationSet *cs : cells) {
    if (pyc_send_none_zero.count(cs) || !fa->css_set.set_in(cs)) continue;
    AVar *cell = nullptr;
    for (AVar *av : cs->vars)
      if (av && av->var && av->var->sym && av->var->sym->name && !strcmp(av->var->sym->name, "sendval")) cell = av;
    if (!cell || !cell->out) continue;
    bool has_nil = false, has_scalar = false;
    for (CreationSet *c : cell->out->sorted) {
      if (!c || !c->sym || !c->sym->type) continue;
      if (c->sym->type == sym_nil_type) has_nil = true;
      else if (c->sym->type->num_kind) has_scalar = true;
    }
    if (!has_nil || !has_scalar) continue;
    if (!accept && !noted.insert(cs).second) continue;
    if (accept) {
      pyc_send_none_zero.insert(cs);
      again = true;
    }
    // Where: the send() that puts the number in the cell -- a writer of the
    // cell, in a contour whose call carries the line. Generator objects
    // share a CreationSet unless something demands a split, so the object's
    // own creation point can belong to a generator that is never sent
    // anything. Failing that, the creation point: the constructor is called
    // by the wrapper built from the generator's `def`.
    cchar *path = nullptr;
    int line = 0;
    for (AVar *w : cell->backward) {
      if (!w || !w->out || !w->contour || w->contour == GLOBAL_CONTOUR || !w->contour_is_entry_set) continue;
      bool number = false;
      for (CreationSet *c : w->out->sorted)
        if (c && c->sym && c->sym->type && c->sym->type->num_kind) number = true;
      if (!number) continue;
      for (AEdge *e : ((EntrySet *)w->contour)->edges)
        if (e && e->pnode && e->pnode->code && e->pnode->code->ast && e->pnode->code->source_line() &&
            (!path || e->pnode->code->line() < line)) {
          path = e->pnode->code->pathname();
          line = e->pnode->code->line();
        }
    }
    for (AVar *d : cs->defs) {
      if (path) break;
      if (!d || !d->contour || d->contour == GLOBAL_CONTOUR) continue;
      for (AEdge *e : ((EntrySet *)d->contour)->edges)
        if (e && e->pnode && e->pnode->code && e->pnode->code->ast && e->pnode->code->source_line()) {
          path = e->pnode->code->pathname();
          line = e->pnode->code->line();
          break;
        }
      if (path) break;
    }
    if (accept)
      fprintf(stderr,
              "%s:%d: warning: this generator is both resumed by next() and sent a number. A next() resume delivers "
              "None, which has no representation beside a number, so it reads 0 where CPython gives None; the "
              "priming next() delivers nothing and is unaffected (issues/172; PYC_SEND_NONE_ZERO=0 or --strict "
              "refuses)\n",
              path ? path : "?", line);
    else
      fprintf(stderr,
              "%s:%d: note: this generator is both resumed by next() and sent a number, so the value of its yield "
              "is {None, number}, which has no representation. The priming next() delivers nothing in CPython, but "
              "pyc cannot tell it from a later next() (issues/172)\n",
              path ? path : "?", line);
  }
  return again;
}

static void format_string_codegen(FILE *fp, PNode *n, Fun *f) {
  Var *v = n->rvals[3];
  cchar *fmt = n->rvals[2]->sym->constant;
  Vec<char> convs;
  if (fmt) collect_format_convs(fmt, convs);
  bool is_tuple = v->type && v->type->type_kind == Type_RECORD && !cg_has_classtag(v->type);
  fputs("_CG_format_string(", fp);
  fputs(n->rvals[2]->cg_string, fp);
  if (is_tuple) {
    for (int i = 0; i < v->type->has.n; i++) {
      fputs(", ", fp);
      format_string_emit_cast(fp, v->type->has[i]->type, i < convs.n ? convs[i] : 0);
      fprintf(fp, "%s->e%d", v->cg_string, i);
    }
  } else if (convs.n == 1) {
    format_string_emit_arg(fp, v, convs[0]);
  } else {
    format_string_emit_arg(fp, v, 0);
  }
  fputs(");\n", fp);
}

static void to_str_codegen(FILE *fp, PNode *n, Fun *f) {
  Var *v = n->rvals[2];
  if (Sym *c = cg_builtin_class_named(v)) {
    fputs("_CG_String(\"<class '", fp);
    fputs(if1->callback->class_display_name(c), fp);
    fputs("'>\");", fp);
  } else
    fputs("_CG_String(\"<instance>\");", fp);
}

static void write_codegen(FILE *fp, PNode *n, Fun *f) {
  fputs("_CG_write(", fp);
  fputs(n->rvals[n->rvals.n - 1]->cg_string, fp);
  fputs(");\n", fp);
}

static void writeln_codegen(FILE *fp, PNode *n, Fun *f) {
  fputs("_CG_writeln(", fp);
  fputs(");\n", fp);
}

// __pyc_accommodation__(FLAG, MESSAGE): library code declaring an
// accommodation (issues/171) where it makes one. termios.tcgetattr, for
// one, returns its cc list as ints, where CPython mixes bytes and ints.
// The rule is the compiler's: on under --permissive unless the
// environment sets FLAG=0, refused under --strict, and announced either
// way. The library cannot decide that itself, and the frontend must not
// recognise the library function by name, so the declaration is a
// primitive: the transfer function only RECORDS which contours reach it,
// and pyc_report_accommodations judges once analysis has converged, so a
// contour reached only in a transient pass reports nothing.
static std::vector<std::pair<PNode *, EntrySet *>> pyc_accommodation_sites;
static std::set<std::pair<PNode *, EntrySet *>> pyc_accommodation_seen;

static void accommodation_transfer_function(PNode *pn, EntrySet *es) {
  if (pn->lvals.n) update_gen(make_AVar(pn->lvals[0], es), make_abstract_type(sym_nil_type));
  if (pyc_accommodation_seen.insert({pn, es}).second) pyc_accommodation_sites.push_back({pn, es});
}

static void accommodation_codegen(FILE *fp, PNode *n, Fun *f) {
  if (n->lvals.n && n->lvals[0]->cg_string) fprintf(fp, "%s = 0;\n", n->lvals[0]->cg_string);
}

static cchar *accommodation_arg(PNode *pn, int i) {
  if (pn->rvals.n <= i || !pn->rvals[i]->sym || !pn->rvals[i]->sym->constant)
    fail("internal error: __pyc_accommodation__ takes two string constants, a flag and a message");
  return pn->rvals[i]->sym->constant;
}

// issues/253: a function stored on a class (`W.g = h`) is a method of its
// instances in CPython. An instance here holds a copy of its class's attributes
// (issues/173), and a call reaches the method the class body defined, so where
// an instance reads that name the store is refused, not ignored.
extern Vec<Code *> pyc_attribute_stores;

// The class whose attributes a store or a read through `v` reaches, when the
// value is the class itself (`W`, or a class value) and not an instance.
static Sym *class_accessed(Var *v, CreationSet *cs) {
  if (cs->sym->is_meta_type) return cs->sym->meta_type;
  return cs->sym->self && cs->sym->self != cs->sym && v->sym == cs->sym->self ? cs->sym : nullptr;
}

bool pyc_report_method_stores() {
  struct Store {
    Sym *cls;
    cchar *name;
    Code *code;
  };
  std::vector<Store> stores;
  std::set<std::string> lost;
  auto each = [](Fun *f, Var *v, auto fn) {
    for (EntrySet *es : f->ess)
      if (es)
        for (CreationSet *cs : make_AVar(v, es)->out->sorted)
          if (cs && cs->sym) fn(cs);
  };
  auto symbol = [](Var *v) { return v && v->sym && v->sym->is_symbol ? if1_cannonicalize_string(if1, v->sym->name) : nullptr; };
  for (Fun *f : fa->funs)
    for (PNode *p : f->fa_all_PNodes) {
      if (!p->fa_live || !p->prim || p->prim->index != P_prim_setter || !pyc_attribute_stores.set_in(p->code)) continue;
      cchar *name = symbol(p->rvals[3]);
      // A store through a class value that lower_class_attributes gave no
      // accessor would reach nothing.
      if (name)
        each(f, p->rvals[1], [&](CreationSet *cs) {
          if (!cs->sym->is_meta_type) return;
          cchar *path = p->code->pathname() ? p->code->pathname() : "?";
          if (lost.insert(std::string(path) + ":" + std::to_string(p->code->line()) + name).second)
            fprintf(stderr, "%s:%d: error: '%s' is stored on a class value here, which is not supported (issues/173)\n",
                    path, p->code->line(), name);
        });
      bool fun = false;
      each(f, p->rvals[4], [&](CreationSet *cs) { fun = fun || cs->sym->fun || cs->sym->is_closure_class || cs->sym == sym_closure; });
      if (!name || !fun) continue;
      each(f, p->rvals[1], [&](CreationSet *cs) {
        if (Sym *cls = class_accessed(p->rvals[1], cs)) stores.push_back({cls, name, p->code});
      });
    }
  if (stores.empty()) return lost.empty();
  // Does an instance of `cls` get `name` from a class one of the stores changes?
  std::set<Code *> refused;
  auto read = [&](Sym *cls, cchar *name) {
    Vec<Sym *> mro;
    c3_mro(cls, mro);
    if (!mro.n) mro.add(cls);
    for (Sym *k : mro) {
      bool stored = false;
      for (Store &s : stores)
        if (s.cls == k && s.name == name) {
          refused.insert(s.code);
          stored = true;
        }
      if (stored) return;
      for (Sym *m : k->has)
        if (m && m->name && m->in == k && if1_cannonicalize_string(if1, m->name) == name) return;
    }
  };
  for (Fun *f : fa->funs)
    for (PNode *p : f->fa_all_PNodes) {
      if (!p->fa_live || !p->code || p->code->kind != Code_SEND || p->rvals.n < 2) continue;
      bool period = p->prim && p->prim->index == P_prim_period;
      cchar *name = period ? symbol(p->rvals[3]) : symbol(p->rvals[0]);
      if (!name) continue;
      bool any = false;
      for (Store &s : stores) any = any || s.name == name;
      if (!any) continue;
      each(f, p->rvals[1], [&](CreationSet *cs) {
        if (class_accessed(p->rvals[1], cs)) return;
        Sym *aspect = p->rvals[1]->sym->aspect;  // `super().g`
        read(aspect ? aspect : cs->sym, name);
      });
    }
  std::set<std::string> printed;
  for (Store &s : stores)
    if (refused.count(s.code)) {
      cchar *path = s.code->pathname() ? s.code->pathname() : "?", *cls = s.cls->name ? s.cls->name : "?";
      if (!printed.insert(std::string(path) + ":" + std::to_string(s.code->line()) + ":" + s.name + ":" + cls).second)
        continue;  // one store in several contours
      fprintf(stderr, "%s:%d: error: a function is assigned to '%s' of class '%s', whose instances read it: only a def "
                      "in the class body makes a method (issues/253)\n",
              path, s.code->line(), s.name, cls);
    }
  return refused.empty() && lost.empty();
}

// Reports each accommodation the analysed program reaches, at each call
// into the contour that reached it. Returns false when one is refused.
bool pyc_report_accommodations() {
  bool ok = true;
  struct AccDiag {
    std::string path;
    int line;
    cchar *flag;
    cchar *msg;
    bool accept;
  };
  std::vector<AccDiag> diags;
  for (auto &site : pyc_accommodation_sites) {
    PNode *pn = site.first;
    EntrySet *es = site.second;
    if (!fa || !fa->ess_set.set_in(es)) continue;
    cchar *flag = accommodation_arg(pn, 2), *msg = accommodation_arg(pn, 3);
    cchar *v = getenv(flag);
    bool accept = fruntime_errors && (!v || atoi(v));
    bool any = false;
    for (AEdge *e : es->edges)
      if (e && e->pnode && e->pnode->code && e->pnode->code->ast) {
        diags.push_back({e->pnode->code->pathname() ? e->pnode->code->pathname() : "?", e->pnode->code->line(), flag,
                         msg, accept});
        any = true;
      }
    if (!any) diags.push_back({"?", 0, flag, msg, accept});
    if (!accept) ok = false;
  }
  std::sort(diags.begin(), diags.end(), [](const AccDiag &a, const AccDiag &b) {
    if (a.path != b.path) return a.path < b.path;
    if (a.line != b.line) return a.line < b.line;
    if (int c = strcmp(a.flag, b.flag)) return c < 0;
    return strcmp(a.msg, b.msg) < 0;
  });
  std::set<std::string> printed;
  for (auto &d : diags) {
    std::string key = std::string(d.flag) + "|" + d.path + ":" + std::to_string(d.line);
    if (!printed.insert(key).second) continue;
    if (d.accept)
      fprintf(stderr, "%s:%d: warning: %s: %s. Permissive only; %s=0 or --strict refuses (issues/171)\n",
              d.path.c_str(), d.line, d.flag, d.msg, d.flag);
    else
      fprintf(stderr, "%s:%d: error: %s; accepted only by permissive mode's %s accommodation (issues/171)\n",
              d.path.c_str(), d.line, d.msg, d.flag);
  }
  pyc_accommodation_sites.clear();
  pyc_accommodation_seen.clear();
  return ok;
}

static void add_primitive_transfer_functions() {
  // The 4th arg to prim_reg (llvm_cgfn) and the special-case
  // `to_string` LLVM cgfn retired with v1 LLVM (issue 014).
  // v2 LLVM doesn't consult RegisteredPrim::llvm_cgfn — it
  // dispatches via the lower_send_prim chain in cg_normalize_v2.
  prim_reg(sym_write->name, return_nil_transfer_function, write_codegen)->is_visible = 1;
  prim_reg(sym_writeln->name, return_nil_transfer_function, writeln_codegen)->is_visible = 1;
  RegisteredPrim *c_call_prim = prim_reg(sym___pyc_c_call__->name, c_call_transfer_function, c_call_codegen);
  c_call_prim->check_fn = c_call_check_function;
  c_call_prim->is_visible = 1;
  c_call_prim->is_functional = 0;
  prim_reg(sym___pyc_format_string__->name, format_string_transfer_function, format_string_codegen)->is_visible = 1;
  prim_reg(sym___pyc_to_str__->name, to_str_transfer_function, to_str_codegen)->is_visible = 1;
  prim_reg(cannonicalize_string("__pyc_resume_none__"), resume_none_transfer_function, resume_none_codegen)->is_visible = 1;
  prim_reg(cannonicalize_string("to_string"), return_string_transfer_function)->is_visible = 1;
  prim_reg(cannonicalize_string("__pyc_net_wait_read__"), return_nil_transfer_function)->is_visible = 1;
  prim_reg(cannonicalize_string("__pyc_net_wait_write__"), return_nil_transfer_function)->is_visible = 1;
  prim_reg(cannonicalize_string("__pyc_sleep__"), return_nil_transfer_function)->is_visible = 1;
  RegisteredPrim *acc = prim_reg(cannonicalize_string("__pyc_accommodation__"), accommodation_transfer_function,
                                 accommodation_codegen);
  acc->is_visible = 1;
  acc->is_functional = 0;  // never folded or deleted: reaching it is the point
}

/*
  Sym::aspect is set by the code handling builtin 'super' to
  the class whose superclass we wish to dispatch to.  Replace
  with the dispatched-to class.

  Only the Syms super's lowering registered in super_aspect_syms
  get this hop: issue 027's class-qualified static dispatch
  (`Base.method(recv, ...)`) also sets ->aspect, but to its FINAL
  masquerade class -- hopping those to the superclass would
  mis-dispatch every qualified call one level up.
*/
static void fixup_aspect() {
  for (Sym *s : super_aspect_syms) if (s && s->aspect) {
    if (s->aspect->dispatch_types.n < 2) fail("unable to dispatch to super of '%s'", s->aspect->name);
    s->aspect = s->aspect->dispatch_types[1];
  }
  super_aspect_syms.clear();
  for (Sym *s : super_class_aspect_syms) if (s && s->aspect) {
    if (!s->aspect->meta_type) make_meta_type(s->aspect);
    s->aspect = s->aspect->meta_type;
  }
  super_class_aspect_syms.clear();
}

void build_module_attributes_if1(PycModule *mod, PycCompiler &ctx, Code **code) {
  ctx.node = mod->pymod;
  enter_scope(ctx);
  if (mod == ctx.modules->v[1])
    if1_move(if1, code, make_string("__main__"), mod->name_sym->sym);
  else
    if1_move(if1, code, make_string(mod->name), mod->name_sym->sym);
  if1_move(if1, code, make_string(mod->filename), mod->file_sym->sym);
  // if1_move(if1, code, ..., __path__);
  exit_scope(ctx);
}

static int add_dirnames(cchar *p, Vec<cchar *> &a) {
  if (a.n > 100) return 0;
  struct dirent **namelist = 0;
  int n = scandir(p, &namelist, 0, alphasort), r = 0;
  if (n < 1) return r;
  for (int i = 0; i < n; i++) {
    if (STREQ(namelist[i]->d_name, ".") || STREQ(namelist[i]->d_name, "..")) continue;
    if (STREQ(namelist[i]->d_name, "EGG-INFO")) continue;
    if (strlen(namelist[i]->d_name) > 9 && STREQ(&namelist[i]->d_name[strlen(namelist[i]->d_name) - 9], ".egg-info"))
      continue;
    if (!is_directory(p, "/", namelist[i]->d_name)) continue;
    if (is_regular_file(p, "/__init__.py")) continue;
    a.add(dupstrs(p, "/", namelist[i]->d_name));
    r++;
    // free(namelist[i]); GC doesn't play well with standard malloc/free
  }
  // free(namelist); GC doesn't play well with standard malloc/free
  return r;
}

static int add_subdirs(cchar *p, Vec<cchar *> &a) {
  int s = a.n, n = add_dirnames(p, a), e = s + n;
  for (int i = s; i < e; i++) add_subdirs(a[i], a);
  return n;
}

static Vec<cchar *> *make_search_path() {
  Vec<cchar *> *search_path = new Vec<cchar *>;
  char f[PATH_MAX];
  char *here = dupstr(getcwd(f, PATH_MAX));
  search_path->add(here);
  // pyc's own standard-library shims (math, ...) live under
  // <system_dir>/pyc_lib, alongside the __pyc__ builtin module. Put
  // them on the module search path so `import math` resolves to the
  // shim (issue 025 bucket C). The cwd is searched first, so a user
  // module can still shadow a shim with its own file.
  search_path->add(dupstrs((cchar *)system_dir, "/pyc_lib"));
  const char *pythonpath_env = getenv("PYTHONPATH");
  if (!pythonpath_env) return search_path;
  char *path = (char *)pythonpath_env;
  while (1) {
    char *p = path;
    char *e = strchr(p, ':'), *ee = e;
    while (e > p && e[-1] == '/') e--;
    p = dupstr(p, e);
    if (file_exists(p)) {
      search_path->add(p);
      add_subdirs(p, *search_path);
    }
    if (!ee) break;
    path = ee + 1;
  }
  return search_path;
}

static void build_search_path(PycCompiler &ctx) { ctx.search_path = make_search_path(); }


void install_new_fun(Sym *f) {
  if1_finalize_closure(if1, f);
  Fun *fun = new Fun(f);
  finalize_types(if1);
  fixup_aspect();
  build_arg_positions(fun);
  pdb->add(fun);
  if1_write_log();
}

// Stage-3 REPL: one-time baseline.  Initialises the global if1/pdb/ctx and
// processes the builtin module through build_syms + build_if1.  Does NOT call
// build_init or build_type_hierarchy — those require the user module.
// builtin_mods must outlive all fork children (use a static Vec in the caller).
BaselineIF1State ast_to_if1_baseline(Vec<PycModule *> &builtin_mods) {
  PycCompiler *ctx = new PycCompiler();
  ifa_init(ctx);
  if1->partial_default = Partial_NEVER;
  build_builtin_symbols();
  add_primitive_transfer_functions();
  ctx->modules = &builtin_mods;
  Code *code = 0;
  builtin_mods[0]->filename = cannonicalize_string(builtin_mods[0]->filename);
  ctx->filename = builtin_mods[0]->filename;
  build_search_path(*ctx);
  build_environment(builtin_mods[0], *ctx);
  if (build_syms(builtin_mods[0], *ctx) < 0) fail("baseline: builtin build_syms failed");
  // issue 011: computed once here (self-contained -- the builtin
  // module never calls into user code) and shared via CoW across
  // every REPL fork child, so ast_to_if1_extend's own call only has
  // to iterate over the user-level call graph it collects.
  compute_can_raise(builtin_mods, *ctx);
  compute_no_return(builtin_mods, *ctx);  // issues/196
  finalize_types(if1);
  ctx->mod = builtin_mods[0];
  build_module_attributes_if1(builtin_mods[0], *ctx, &code);
  build_if1_module_pyda(builtin_mods[0]->pymod, *ctx, &code);
  // issues/011/049: Sym::direct_raise is only set once build_if1 has
  // walked a function's body (PY_raise_stmt), so this has to run after
  // the call just above, not alongside compute_can_raise near the top
  // of this function. See user_code_reaches_raise's own comment
  // (python_ifa_build_syms.cc) for why.
  collect_builtin_raise_names(builtin_mods[0]->pymod, *ctx);
  finalize_types(if1);
  return {ctx, code};
}

// Stage-3 REPL: per-iteration extend (called in a fork child).
// The fork child inherits baseline's if1/ctx via CoW.  This function updates
// ctx->modules to all_mods, processes user modules (all_mods[1..]), then
// finalises with build_init + build_type_hierarchy.
int ast_to_if1_extend(Vec<PycModule *> &all_mods, BaselineIF1State bl) {
  PycCompiler *ctx = bl.ctx;
  Code *code = bl.code;
  ctx->modules = &all_mods;
  if (pyc_ffi_shim) ctx->c_code.add(pyc_ffi_shim);  // issues/188: after the runtime header
  // Snapshot n: build_syms may add imported modules to all_mods via import_file.
  // Those are processed lazily by build_import_if1; we must not double-process them.
  int n_user = all_mods.n;
  for (int i = 1; i < n_user; i++) {
    PycModule *x = all_mods[i];
    x->filename = cannonicalize_string(x->filename);
    if (build_syms(x, *ctx) < 0) return -1;
    // issues/107: after the whole module is walked, any name still
    // unresolved was never bound anywhere -- forward references have had
    // their chance by now.
    if (report_import_errors(*ctx) > 0) return -1;
    if (report_undefined_names(*ctx) > 0) return -1;
  }
  pyc_ffi_bind_exports(*ctx);  // issues/188: callback trampolines are exported (ifa/212)
  pyc_dataclass_check(*ctx);    // issues/195
  pyc_enum_check(*ctx);         // issues/208
  // issue 011: user-level call graph (the builtin module's own was
  // already computed once in ast_to_if1_baseline). all_mods.n here
  // (not the n_user snapshot) so imports build_syms pulled in mid-loop
  // are included -- their build_syms already ran, inline, above.
  {
    Vec<PycModule *> user_mods;
    for (int i = 1; i < all_mods.n; i++) user_mods.add(all_mods[i]);
    compute_construction_set_fields(user_mods, *ctx);  // issues/219: before can_raise, which reads it
    compute_stored_fields(all_mods, *ctx);             // issues/226
    // issues/272: the library again too. `any(xs)` or `x in l` can raise only
    // because of a method the program defines.
    compute_can_raise(all_mods, *ctx);
    compute_no_return(user_mods, *ctx);  // issues/196
    // issues/011/049: the 5 AST-shape-specific arms in build_syms_pyda
    // (raise/assert/yield family) miss an ordinary call into a
    // builtin method that raises (str.index(), issues/037) -- see
    // user_code_reaches_raise's own comment (python_ifa_build_syms.cc)
    // for the full story.
    if (user_code_reaches_raise(user_mods, *ctx)) pyc_program_has_raise = true;
  }
  finalize_types(if1);
  for (int i = 1; i < n_user; i++) {
    PycModule *x = all_mods[i];
    ctx->mod = x;
    build_module_attributes_if1(x, *ctx, &code);
    build_if1_module_pyda(x->pymod, *ctx, &code);
  }
  finalize_types(if1);
  if (test_scoping) exit(0);
  // issues/196: every imported module's init_flag is False before
  // anything runs, the builtin module included.
  {
    Code *pre = nullptr;
    for (Sym *f : ctx->module_init_flags) if1_move(if1, &pre, sym_false, f);
    if1_gen(if1, &pre, code);
    code = pre;
  }
  enter_scope(all_mods[0]->pymod, *ctx);
  build_init(code);
  exit_scope(*ctx);
  build_type_hierarchy();
  fixup_aspect();
  return 0;
}

// issue 011 (per-callee can-raise gating, post-FA refinement): the
// precise Fun-level pass complementing Sym::can_raise's pre-FA
// syntactic one (python_ifa_build_syms.cc's compute_can_raise). Must
// run after ifa_analyze() (pyc.cc) -- that's when Fun::calls, built
// by clone() partway through it, first exists and is stable; running
// any earlier would see an incomplete or absent call graph. A simple
// worklist fixed point over calls_funs() (the union of a Fun's own
// call-site resolutions, not the per-site precision codegen's
// cg_exc_check_provably_safe separately needs from Fun::calls
// directly) -- same shape as ifa/optimize/inline.cc's simple_inlining,
// which walks the same post-clone call graph.
void compute_fun_can_raise() {
  for (Fun *f : fa->funs)
    if (f->sym && f->sym->direct_raise) f->can_raise = 1;
  bool changed = true;
  while (changed) {
    changed = false;
    // A generator body's raise leaves through whatever resumes it, which
    // has no call edge to the body (as compute_es_can_raise, fa.cc).
    // Without this, `next(g)` folded its test for the body's pending
    // exception away and raised StopIteration in its place.
    bool gen_raises = false;
    for (Fun *f : fa->funs)
      if (f->can_raise && f->sym && f->sym->is_generator) gen_raises = true;
    for (Fun *f : fa->funs) {
      if (f->can_raise) continue;
      if (gen_raises && if1->callback && if1->callback->resumes_generator(f)) {
        f->can_raise = 1;
        changed = true;
        continue;
      }
      Vec<Fun *> callees;
      f->calls_funs(callees);
      for (Fun *callee : callees.values())
        if (callee && callee->can_raise) {
          f->can_raise = 1;
          changed = true;
          break;
        }
    }
  }
}

// issue 069 (per-program unroll): tuple __eq__/__lt__ are unrolled
// constant-index / len-guarded folds; the unroll count must cover the
// program's largest tuple. Scan all module ASTs for the max (fold-aware)
// tuple arity, GENERATE the two methods at exactly that arity, parse them,
// and append them to the builtin `tuple` class -- so the unroll fits the
// program instead of a fixed bound (removing the cap and the verbosity).

// Fixed-arity tuple value: a tuple literal (its element count) or a `+` of
// two fixed-arity tuples (literal-only concat folding, cf.
// try_fold_tuple_arity in build_if1). -1 if not a fixed-arity tuple.
static int estimate_tuple_arity(PyDAST *n) {
  if (!n) return -1;
  if (n->kind == PY_tuple) return n->children.n;
  if (n->kind == PY_binop && n->op == PY_OP_ADD && n->children.n == 2) {
    int l = estimate_tuple_arity(n->children[0]), r = estimate_tuple_arity(n->children[1]);
    if (l >= 0 && r >= 0) return l + r;
  }
  return -1;
}
static void scan_tuple_arities(PyDAST *n, std::set<int> &as) {
  if (!n) return;
  int a = estimate_tuple_arity(n);
  if (a >= 0) as.insert(a);
  for (PyDAST *c : n->children) scan_tuple_arities(c, as);
}
static void scan_max_tuple_arity(PyDAST *n, int &mx) {
  if (!n) return;
  int a = estimate_tuple_arity(n);
  if (a > mx) mx = a;
  for (PyDAST *c : n->children) scan_max_tuple_arity(c, mx);
}

// ROADMAP 6.1: a `*args` parameter holds a tuple no literal in the source
// spells -- its arity is a CALL's surplus argument count. When the program
// defines any `*args` function, a call's argument count bounds the tuples
// it can create, so the unroll must cover the largest call too; otherwise
// `f(1, "two", 3.0)` printed its 3-tuple through the runtime-index tail and
// mixed its slot types. Programs without `*args` are unaffected.
// The frontend's intrinsics: reserved names, lowered in place, whose
// arguments never bind a `*args` tuple. __pyc_c_call__ passes two per C
// argument, so time.strftime's 13-argument call counted as a 28-argument
// call, every tuple method was generated for arities up to 28, and parsing
// that source took logging's frontend from 1 s to 5 s, 50 s at one more
// argument (issues/207).
static bool is_intrinsic_call(PyDAST *power) {
  if (power->kind != PY_power || power->children.n < 2) return false;
  PyDAST *callee = power->children[0];
  if (callee->kind != PY_name || !callee->str_val) return false;
  cchar *nm = callee->str_val;
  return !strcmp(nm, "__pyc_c_call__") || !strcmp(nm, "__pyc_primitive__") || !strcmp(nm, "__pyc_operator__");
}

static void scan_star_args(PyDAST *n, bool &has_star, int &max_call_args, bool skip_args = false) {
  if (!n) return;
  if (n->kind == PY_star_arg) has_star = true;
  if (n->kind == PY_arglist && !skip_args && n->children.n > max_call_args) max_call_args = n->children.n;
  bool intrinsic = is_intrinsic_call(n);
  for (int i = 0; i < n->children.n; i++) {
    PyDAST *c = n->children[i];
    // The intrinsic's own trailer (children[1], a PY_call holding the
    // arglist) is not counted; what is nested in its arguments still is.
    bool skip = intrinsic && i == 1 && c->kind == PY_call;
    if (skip) {
      for (PyDAST *a : c->children) scan_star_args(a, has_star, max_call_args, a->kind == PY_arglist);
    } else
      scan_star_args(c, has_star, max_call_args);
  }
}

// Whether `n` contains the identifier `name` (a generated intrinsic's call
// site, not a user name).
bool mentions_name(PyDAST *n, cchar *name) {
  if (!n) return false;
  if (n->str_val && !strcmp(n->str_val, name)) return true;
  for (PyDAST *c : n->children)
    if (mentions_name(c, name)) return true;
  return false;
}

// ifa/185: the dispatch constraints of the generated tuple methods'
// formals, keyed on each parameter's PyDAST (pyc_formal_dispatch).
static Map<PyDAST *, PycFormalDispatch *> formal_dispatch;

PycFormalDispatch *pyc_formal_dispatch(PyDAST *param) { return formal_dispatch.get(param); }

// One generated def's constraints, one entry per positional parameter.
typedef std::vector<PycFormalDispatch> TupleDefSpec;

// ifa/185: every element is read with the `index_object` primitive and a
// LITERAL index, not `self[k]`. `self[k]` is a call to tuple.__getitem__,
// which is that same primitive behind `__pyc_clone_constants__(key)`, so
// each read minted a __getitem__ contour per constant index per receiver
// group (3,066 of 4,125 EntrySets on sunfish at pass 10 under the unroll).
// Measured with arity dispatch: sunfish compiles in 134 s this way, 168 s
// through __getitem__. A runtime index (`self[i]`) still goes through
// __getitem__.
//
// ifa/185: tuple.__eq__ as overloads on the operands' ARITY, written to `f`
// as a class body with one TupleDefSpec per def in `specs`. "k" is a static
// arity, "dyn" a tuple with none (list layout, from tuple(iterable) or a
// slice). Subsumption picks the most specific, so:
//
//   (self k,   t tuple k)    element by element, straight line;
//   (self k,   t tuple dyn)  length check, then the same;
//   (self dyn, t tuple)      `t == self`: a record `t` goes to (k, dyn), so
//                            it is never indexed at a runtime position,
//                            which would demote it to list layout;
//   (self dyn, t tuple dyn)  the runtime loop;
//   (self,     t)            False: different static arities, None
//                            (ifa/090 repro 2: `move in [(1, 2), ...]`
//                            with move None), or not a tuple at all --
//                            CPython never equates a tuple with a list.
//
// Bodies are emitted for every arity 0..max_arity; one that no CreationSet
// reaches is never analysed.
static void emit_tuple_arity_eq(FILE *f, int max_arity, std::vector<TupleDefSpec> &specs) {
  const PycFormalDispatch none = {-1, false}, any_tuple = {-1, true}, dyn_self = {DISPATCH_ARITY_DYNAMIC, false},
                          dyn_tuple = {DISPATCH_ARITY_DYNAMIC, true};
  fputs("  def __eq__(self, t):\n    return False\n", f);
  specs.push_back({none, none});
  fputs("  def __eq__(self, t):\n    return t == self\n", f);
  specs.push_back({dyn_self, any_tuple});
  fputs("  def __eq__(self, t):\n", f);
  fputs("    n = len(self)\n", f);
  fputs("    if n != len(t): return False\n", f);
  fputs("    for i in range(n):\n", f);
  fputs("      if not (self[i] == t[i]): return False\n", f);
  fputs("    return True\n", f);
  specs.push_back({dyn_self, dyn_tuple});
  for (int k = 0; k <= max_arity; k++) {
    PycFormalDispatch self_k = {k, false}, tuple_k = {k, true};
    for (int dyn = 0; dyn < 2; dyn++) {
      fputs("  def __eq__(self, t):\n", f);
      if (dyn) fprintf(f, "    if len(t) != %d: return False\n", k);
      for (int i = 0; i < k; i++) fprintf(f, "    if not (__pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d) == __pyc_primitive__(__pyc_symbol__(\"index_object\"), t, %d)): return False\n", i, i);
      fputs("    return True\n", f);
      specs.push_back({self_k, dyn ? dyn_tuple : tuple_k});
    }
  }
}

// ifa/185: the other tuple methods, dispatched on arity like __eq__.
// `arities` is every arity a fixed-arity tuple can have (see
// inject_tuple_methods_over). Each method gets one straight-line body per
// arity, so every index is a constant in range, plus an UNCONSTRAINED body:
// a runtime loop, for a tuple with no fixed arity (list layout, which a
// runtime index can read) and for any arity the scan missed.
//
// Why straight-line at all (issues/119): __str__, __hash__ and the `==`
// in __contains__/count/index dispatch a method ON AN ELEMENT, and with a
// loop index the element of a HETEROGENEOUS record is the union of its
// fields, which has no single resolution (`print((1, (2, 3)))` aborted).
// A constant index is one field. Before arity dispatch the constant
// indices came from an unroll to max_arity behind `n >= k` guards, which
// did not fold once one contour held several arities.
static void emit_tuple_arity_methods(FILE *f, std::vector<int> &arities, bool call_prepended, bool map_fixed,
                                     std::vector<TupleDefSpec> &specs) {
  const PycFormalDispatch none = {-1, false}, dyn_self = {DISPATCH_ARITY_DYNAMIC, false},
                          dyn_tuple = {DISPATCH_ARITY_DYNAMIC, true};
  auto self_k = [](int k) { return PycFormalDispatch{k, false}; };
  auto tuple_k = [](int k) { return PycFormalDispatch{k, true}; };

  // __lt__: lexicographic, as CPython defines it -- the first unequal pair
  // decides, otherwise the shorter tuple is smaller. Both operands'
  // arities are dispatched, so a pair of fixed arities compares exactly
  // min(k, m) elements. A list-layout side is read at runtime positions.
  // `t is None` answers False, as the unrolled method did.
  for (int k : arities)
    for (int m : arities) {
      fputs("  def __lt__(self, t):\n", f);
      for (int i = 0; i < k && i < m; i++) {
        fprintf(f, "    if __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d) < __pyc_primitive__(__pyc_symbol__(\"index_object\"), t, %d): return True\n", i, i);
        fprintf(f, "    if __pyc_primitive__(__pyc_symbol__(\"index_object\"), t, %d) < __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d): return False\n", i, i);
      }
      fprintf(f, "    return %s\n", k < m ? "True" : "False");
      specs.push_back({self_k(k), tuple_k(m)});
    }
  for (int k : arities) {
    fputs("  def __lt__(self, t):\n    m = len(t)\n", f);
    for (int i = 0; i < k; i++) {
      fprintf(f, "    if %d >= m: return False\n", i);
      fprintf(f, "    if __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d) < __pyc_primitive__(__pyc_symbol__(\"index_object\"), t, %d): return True\n", i, i);
      fprintf(f, "    if __pyc_primitive__(__pyc_symbol__(\"index_object\"), t, %d) < __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d): return False\n", i, i);
    }
    fprintf(f, "    return %d < m\n", k);
    specs.push_back({self_k(k), dyn_tuple});
    fputs("  def __lt__(self, t):\n    n = len(self)\n", f);
    for (int i = 0; i < k; i++) {
      fprintf(f, "    if %d >= n: return True\n", i);
      fprintf(f, "    if __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d) < __pyc_primitive__(__pyc_symbol__(\"index_object\"), t, %d): return True\n", i, i);
      fprintf(f, "    if __pyc_primitive__(__pyc_symbol__(\"index_object\"), t, %d) < __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d): return False\n", i, i);
    }
    fprintf(f, "    return n < %d\n", k);
    specs.push_back({dyn_self, tuple_k(k)});
  }
  // functools.partial's call (pyc_lib/functools.py): `f(*stored, *args)`,
  // which the grammar does not have, as `f(stored[0], ..., *args)` for each
  // arity of the stored tuple. The elements keep their own types and `*args`
  // binds by its arity (issues/189 step 1), so the call binds named
  // parameters. A runtime-length tuple concatenates (the unconstrained body).
  //
  // Not `f(*(stored + args))` with a fixed-arity tuple.__add__ (issues/213):
  // overloads for each PAIR of arities cost analysis time where they are
  // never called (itertools_more FA 7.4 s to 9.2 s), and a sum's arity needs
  // the per-arity methods too (logging_basic 13 arities to 26).
  for (int k : arities) {
    if (!call_prepended) break;
    fputs("  def __pyc_call_prepended__(self, f, args):\n", f);
    fputs("    return f(", f);
    for (int i = 0; i < k; i++) fprintf(f, "__pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d), ", i);
    fputs("*args)\n", f);
    specs.push_back({self_k(k), none, none});
  }
  if (call_prepended) {
    fputs("  def __pyc_call_prepended__(self, f, args):\n", f);
    fputs("    return f(*(self + args))\n", f);
    specs.push_back({none, none, none});
  }
  // dataclasses.astuple / asdict over a tuple field (pyc_lib/
  // _dataclasses_convert.py): CPython's `type(obj)(inner(v) for v in obj)`,
  // with f applied to each element in its own type, for each arity; a
  // runtime-length tuple maps through a list (issues/216).
  for (int k : arities) {
    if (!map_fixed) break;
    fputs("  def __pyc_map__(self, f):\n", f);
    fputs("    return (", f);
    for (int i = 0; i < k; i++) fprintf(f, "f(__pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d)), ", i);
    fputs(")\n", f);
    specs.push_back({self_k(k), none});
  }
  if (map_fixed) {
    fputs("  def __pyc_map__(self, f):\n", f);
    fputs("    return tuple([f(x) for x in self])\n", f);
    specs.push_back({none, none});
  }
  fputs("  def __lt__(self, t):\n", f);
  fputs("    if t is None: return False\n", f);
  fputs("    n = len(self)\n", f);
  fputs("    m = len(t)\n", f);
  fputs("    for i in range(n):\n", f);
  fputs("      if i >= m: return False\n", f);
  fputs("      if self[i] < t[i]: return True\n", f);
  fputs("      if t[i] < self[i]: return False\n", f);
  fputs("    return n < m\n", f);
  specs.push_back({none, none});

  // One-operand methods: `self` alone is dispatched. `per` is the
  // statement at index %d (printf'd with the index as every argument).
  struct OneOp {
    const char *sig;   // "def ...(...):"
    int nparams;       // positional parameters, self first
    const char *pre;   // before the elements; %d is the arity
    const char *per;   // per element; every %d is the index
    const char *post;  // after the elements; %d is the arity
    const char *loop;  // the whole unconstrained body
  };
  static const OneOp ops[] = {
      {"__hash__(self)", 1, "    h = 0\n", "    h = __pyc_c_call__(int, \"_CG_hash_mix\", int, h, int, __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d).__hash__())\n", "    return h\n",
       "    h = 0\n    for i in range(len(self)):\n      h = __pyc_c_call__(int, \"_CG_hash_mix\", int, h, int, self[i].__hash__())\n    return h\n"},
      // `in`, count and index compare each element by `==`; cross-type
      // `==` answers False, as in CPython.
      {"__contains__(self, item)", 2, "", "    if __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d) == item: return True\n", "    return False\n",
       "    for i in range(len(self)):\n      if self[i] == item: return True\n    return False\n"},
      {"count(self, x)", 2, "    c = 0\n", "    if __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d) == x: c += 1\n", "    return c\n",
       "    c = 0\n    for i in range(len(self)):\n      if self[i] == x: c += 1\n    return c\n"},
      // The tuple's elements as a list of int / of __pyc_bytes_fmtarg__,
      // read at constant indices so each conversion is one field's own:
      // pyc_lib/struct.py's pack (minpng's (bool, int, int), ifa/134) and
      // bytes %-formatting (minilight's (bytes, bytes, int, int)).
      {"__pyc_bytes_fmtargs__(self)", 1, "    r = []\n", "    r.append(__pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d).__pyc_bytes_fmtarg__())\n",
       "    return r\n",
       "    r = []\n    for i in range(len(self)):\n      r.append(self[i].__pyc_bytes_fmtarg__())\n    return r\n"},
      {"__pyc_toints__(self)", 1, "    r = []\n", "    r.append(int(__pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d)))\n", "    return r\n",
       "    r = []\n    for i in range(len(self)):\n      r.append(int(self[i]))\n    return r\n"},
  };
  auto spec_for = [&](PycFormalDispatch s0, int nparams) {
    TupleDefSpec sp(nparams, none);
    sp[0] = s0;
    return sp;
  };
  for (const OneOp &op : ops) {
    for (int k : arities) {
      fprintf(f, "  def %s:\n", op.sig);
      fprintf(f, op.pre, k);
      for (int i = 0; i < k; i++) fprintf(f, op.per, i, i, i, i);
      fprintf(f, op.post, k);
      specs.push_back(spec_for(self_k(k), op.nparams));
    }
    fprintf(f, "  def %s:\n%s", op.sig, op.loop);
    specs.push_back(spec_for(none, op.nparams));
  }

  // __repr__, `(1,)` for one element. CPython's tuple defines only
  // __repr__ (str() reaches it through __str__, in 04_sequence.py), so a
  // subclass that overrides __repr__ prints through it (issues/220).
  for (int k : arities) {
    fputs("  def __repr__(self):\n", f);
    if (!k) {
      fputs("    return \"()\"\n", f);
    } else {
      fputs("    x = \"(\"\n", f);
      for (int i = 0; i < k; i++) {
        if (i) fputs("    x += \", \"\n", f);
        fprintf(f, "    x += __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d).__repr__()\n", i);
      }
      fprintf(f, "    x += \"%s)\"\n", k == 1 ? "," : "");
      fputs("    return x\n", f);
    }
    specs.push_back(spec_for(self_k(k), 1));
  }
  fputs("  def __repr__(self):\n", f);
  fputs("    n = len(self)\n", f);
  fputs("    x = \"(\"\n", f);
  fputs("    for i in range(n):\n", f);
  fputs("      if i: x += \", \"\n", f);
  fputs("      x += self[i].__repr__()\n", f);
  fputs("    if n == 1: x += \",\"\n", f);
  fputs("    x += \")\"\n", f);
  fputs("    return x\n", f);
  specs.push_back(spec_for(none, 1));

  // issues/168, 201: a computed format's arguments, each rendered at a
  // constant index so the conversion is that field's own (__pyc_any_type__'s
  // __pyc_fmtall__ is the one-value case). A list-layout tuple has one
  // element type, so it loops.
  cchar *few = "      raise TypeError(\"not enough arguments for format string\")\n";
  cchar *many = "      raise TypeError(\"not all arguments converted during string formatting\")\n";
  for (int k : arities) {
    fputs("  def __pyc_fmtall__(self, f):\n    n = __pyc_c_call__(int, \"_CG_fmt_count\", str, f)\n", f);
    fprintf(f, "    if n > %d:\n%s", k, few);
    if (k) fprintf(f, "    if n < %d:\n%s", k, many);
    fputs("    r = __pyc_c_call__(str, \"_CG_fmt_text\", str, f, int, 0)\n", f);
    for (int i = 0; i < k; i++)
      fprintf(f,
              "    s = __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d).__pyc_fmtarg__("
              "__pyc_c_call__(str, \"_CG_fmt_spec\", str, f, int, %d))\n"
              "    r = __pyc_c_call__(str, \"_CG_fmt_join\", str, r, str, s, str, "
              "__pyc_c_call__(str, \"_CG_fmt_text\", str, f, int, %d))\n",
              i, i, i + 1);
    fputs("    return r\n", f);
    specs.push_back(spec_for(self_k(k), 2));
  }
  fputs("  def __pyc_fmtall__(self, f):\n    n = len(self)\n    k = __pyc_c_call__(int, \"_CG_fmt_count\", str, f)\n", f);
  fprintf(f, "    if k > n:\n%s    if k < n:\n%s", few, many);
  fputs("    r = __pyc_c_call__(str, \"_CG_fmt_text\", str, f, int, 0)\n", f);
  fputs("    for i in range(n):\n", f);
  fputs("      s = self[i].__pyc_fmtarg__(__pyc_c_call__(str, \"_CG_fmt_spec\", str, f, int, i))\n", f);
  fputs("      r = __pyc_c_call__(str, \"_CG_fmt_join\", str, r, str, s, str, "
        "__pyc_c_call__(str, \"_CG_fmt_text\", str, f, int, i + 1))\n", f);
  fputs("    return r\n", f);
  specs.push_back(spec_for(none, 2));

  // CPython's tuple.index: start/stop normalized like a slice (as list.index
  // in 04_sequence.py), ValueError when absent.
  auto index_prologue = [&](const char *n) {
    fprintf(f, "    n = %s\n", n);
    fputs("    b = start\n", f);
    fputs("    if b < 0:\n", f);
    fputs("      b += n\n", f);
    fputs("      if b < 0: b = 0\n", f);
    fputs("    e = n\n", f);
    fputs("    if stop is not None:\n", f);
    fputs("      e = stop\n", f);
    fputs("      if e < 0: e += n\n", f);
    fputs("      if e > n: e = n\n", f);
  };
  for (int k : arities) {
    fputs("  def index(self, x, start=0, stop=None):\n", f);
    char nk[16];
    snprintf(nk, sizeof(nk), "%d", k);
    index_prologue(nk);
    for (int i = 0; i < k; i++) fprintf(f, "    if b <= %d and %d < e and __pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d) == x: return %d\n", i, i, i, i);
    fputs("    raise ValueError(\"tuple.index(x): x not in tuple\")\n", f);
    specs.push_back(spec_for(self_k(k), 4));
  }
  fputs("  def index(self, x, start=0, stop=None):\n", f);
  index_prologue("len(self)");
  fputs("    for i in range(n):\n", f);
  fputs("      if b <= i and i < e and self[i] == x: return i\n", f);
  fputs("    raise ValueError(\"tuple.index(x): x not in tuple\")\n", f);
  specs.push_back(spec_for(none, 4));

  // issues/110: an element-recursive __pyc_deepcopy__, CONSTRUCTED rather than
  // copied and overwritten: copy-then-overwrite leaves each field the union
  // of the original element and its copy, and for a tuple element those are
  // two record CreationSets with no common C type (`deepcopy(((T(), 1), 2))`
  // segfaulted). One literal per arity; make_seq for a list-layout tuple,
  // the construction tuple.__add__ uses.
  for (int k : arities) {
    fputs("  def __pyc_deepcopy__(self):\n", f);
    if (!k) {
      fputs("    return self\n", f);
    } else {
      fputs("    return (", f);
      for (int i = 0; i < k; i++) fprintf(f, "%s__pyc_primitive__(__pyc_symbol__(\"index_object\"), self, %d).__pyc_deepcopy__()", i ? ", " : "", i);
      fputs(k == 1 ? ",)\n" : ")\n", f);
    }
    specs.push_back(spec_for(self_k(k), 1));
  }
  fputs("  def __pyc_deepcopy__(self):\n", f);
  fputs("    n = len(self)\n", f);
  fputs("    if n == 0: return self\n", f);
  fputs("    r = []\n", f);
  fputs("    for i in range(n):\n", f);
  fputs("      r.append(self[i].__pyc_deepcopy__())\n", f);
  fputs("    return __pyc_primitive__(__pyc_symbol__(\"make_seq\"), tuple, r)\n", f);
  specs.push_back(spec_for(none, 1));
}

// Attach `specs` to the funcdefs of the generated class body `gbody`, in
// order. Only plain positional parameters are generated, so each is the
// varargslist child itself.
static void apply_tuple_def_specs(PyDAST *gbody, std::vector<TupleDefSpec> &specs) {
  size_t i = 0;
  for (PyDAST *meth : gbody->children) {
    if (meth->kind != PY_funcdef) continue;
    assert(i < specs.size());
    TupleDefSpec &spec = specs[i++];
    PyDAST *params = meth->children[1];
    PyDAST *varargsl = params->children.n ? params->children[0] : nullptr;
    assert(varargsl && varargsl->children.n == (int)spec.size());
    for (int j = 0; j < varargsl->children.n; j++)
      if (spec[j].arity != -1 || spec[j].class_typed)
        formal_dispatch.put(varargsl->children[j], new PycFormalDispatch(spec[j]));
  }
  assert(i == specs.size());
}

// min_arity: a floor for the unroll count. The REPL can't pre-scan future
// interactive input, so it passes a generous floor; the batch path passes 0
// and gets the exact program max.
//
// The scan covers every module the program imports, not just `mods`:
// imports are resolved inside build_syms, after this has shaped the
// builtin module, so without prescan_imported_modules a tuple built in
// an imported module -- or a `*args` function defined in one, like
// pyc_lib/struct.py's pack -- was missed, and a heterogeneous one was
// refused through the runtime-index tail.
// `asts` is every module to scan: `mods` plus what they import.
static void inject_tuple_methods_over(Vec<PycModule *> &mods, Vec<PyDAST *> &asts, int min_arity) {
  int max_arity = min_arity;
  for (PyDAST *a : asts) scan_max_tuple_arity(a, max_arity);
  // ifa/185: the arities a fixed-arity tuple can have: every literal's
  // (builtin modules included), a `*args` tuple's (any call's argument
  // count), and the REPL's floor. A tuple of any other arity -- none can be
  // built, but a missed construct would be one -- still reaches each
  // method's unconstrained runtime-loop body, so the set bounds precision,
  // not correctness. (__eq__ alone is emitted for all of 0..max_arity: its
  // unconstrained body answers False.)
  std::set<int> arity_set;
  for (int k = 0; k <= min_arity; k++) arity_set.insert(k);
  for (PyDAST *a : asts) scan_tuple_arities(a, arity_set);
  {
    bool has_star = false;
    int max_call_args = 0;
    for (PyDAST *a : asts) scan_star_args(a, has_star, max_call_args);
    if (has_star && max_call_args > max_arity) max_arity = max_call_args;
    if (has_star)
      for (int k = 0; k <= max_call_args; k++) arity_set.insert(k);
  }
  arity_set.insert(max_arity);
  std::vector<int> arities(arity_set.begin(), arity_set.end());
  // The generated methods, wrapped in a throwaway class so the parser
  // yields funcdef nodes (which we move onto `tuple`).
  char *buf = nullptr;
  size_t sz = 0;
  FILE *f = open_memstream(&buf, &sz);
  // ifa/185: every method dispatches on ARITY (Sym::dispatch_arity) rather
  // than unrolling to max_arity behind `n >= k` guards; see
  // emit_tuple_arity_methods. One throwaway class, whose funcdefs are moved
  // onto `tuple` with their specs.
  std::vector<TupleDefSpec> arity_specs;
  fputs("class __pyc_tuple_arity__:\n", f);
  emit_tuple_arity_eq(f, max_arity, arity_specs);
  // Only a program that calls it (pyc_lib/functools.py's partial) gets
  // __pyc_call_prepended__: an overload costs analysis time where it is
  // never called (serial_pty, whose tuple arities reach 60: FA 5.9 s to
  // 12.2 s with them and no contour changed).
  bool call_prepended = false;
  for (PyDAST *a : asts) call_prepended = call_prepended || mentions_name(a, "__pyc_call_prepended__");
  // Likewise __pyc_map__, for a program that converts a dataclass.
  bool map_fixed = false;
  for (PyDAST *a : asts) map_fixed = map_fixed || mentions_name(a, "__pyc_map__");
  emit_tuple_arity_methods(f, arities, call_prepended, map_fixed, arity_specs);
  fclose(f);
  std::string gen_src(buf, sz);
  free(buf);
  PyDAST *gen = dparse_python_buf_to_ast("<tuple_cmp>", gen_src.c_str(), (int)gen_src.size());
  if (!gen) return;
  PyDAST *gcls = nullptr;
  for (PyDAST *c : gen->children)
    if (c->kind == PY_classdef && c->children.n) gcls = c;
  if (!gcls) return;
  apply_tuple_def_specs(gcls->children.last(), arity_specs);
  // Append the generated funcdefs to the builtin `tuple` class body.
  for (PyDAST *c : mods[0]->pymod->children) {
    if (c->kind != PY_classdef || !c->children.n) continue;
    PyDAST *nm = c->children[0];
    if (!nm || !nm->str_val || strcmp(nm->str_val, "tuple")) continue;
    PyDAST *body = c->children.last();
    for (PyDAST *meth : gcls->children.last()->children)
      if (meth->kind == PY_funcdef) body->children.add(meth);
    break;
  }
}

// issues/171 #13, issues/007: properties. A descriptor is TYPE-DIRECTED --
// `o.NAME` calls the getter when o's class defines the property and reads a
// field otherwise (voronoi2 has both for one name) -- so the choice is left
// to ordinary method dispatch, for the read, the store and the delete alike:
//
//  - a class's property NAME becomes three accessor METHODS on it,
//    `__pyc_get_NAME__`, `__pyc_set_NAME__` and `__pyc_del_NAME__`. Each is
//    the user's function renamed (`@property`, `@NAME.setter`,
//    `@NAME.deleter`), a call of the function `property(...)` names, or,
//    where the property has no such function, a raise of CPython's
//    AttributeError;
//  - every builtin class gets default accessors that read, store and
//    (as `del o.attr` always has here) ignore the field; user classes
//    inherit them through `object`;
//  - build_if1 lowers every attribute read, store and delete of NAME to
//    the accessor call (pyc_is_property_name / _setter_name / _deleter_name).
//
// Only the names are global; which accessor runs is decided per receiver
// class by dispatch, like any method. Runs before the builtin module is
// built, which is why it is a pre-scan over the program's modules (as
// inject_tuple_methods is), including every module reached by import
// (prescan_imported_modules).
static Vec<cchar *> pyc_property_names;
static Vec<cchar *> real_property_names;
static Vec<cchar *> pyc_setter_names;  // also a ctypes Structure's fields (issues/188)
static Vec<cchar *> pyc_deleter_names;

static bool name_in(Vec<cchar *> &v, cchar *name) {
  if (!name) return false;
  for (cchar *p : v)
    if (!strcmp(p, name)) return true;
  return false;
}

bool pyc_is_property_name(cchar *name) { return name_in(pyc_property_names, name); }
bool pyc_is_real_property_name(cchar *name) { return name_in(real_property_names, name); }
bool PycCallbacks::has_computed_member(Sym *t, cchar *name) {
  if (!name_in(real_property_names, name)) return false;
  return type_has_method(t, (std::string("__pyc_prop_") + name + "__").c_str());
}
bool pyc_is_setter_name(cchar *name) { return name_in(pyc_setter_names, name); }
bool pyc_is_deleter_name(cchar *name) { return name_in(pyc_deleter_names, name); }
bool pyc_has_property_names() { return pyc_property_names.n || pyc_setter_names.n || pyc_deleter_names.n; }

void pyc_add_setter_name(cchar *name) {
  if (!pyc_is_setter_name(name)) pyc_setter_names.add(dupstr(name));
}
// A getter written out as `__pyc_get_NAME__` in a class the property scan
// does not visit: the ctypes classes generated into the builtin module.
void pyc_add_property_name(cchar *name) {
  if (!pyc_is_property_name(name)) pyc_property_names.add(dupstr(name));
}

// One property of one class, as the scan of its body finds it. `defines`:
// the class builds the descriptor itself (`@property`, `property(...)`),
// so an accessor it lacks is one the property does not have. Without it
// the class only extends an inherited property (`@Base.NAME.setter`) and
// inherits the other accessors with it.
struct ClassProp {
  cchar *name;
  bool get, set, del, defines;
  bool is_field;  // a public name for a field, not an accessor (public_name_for_field)
  int line;
};

static ClassProp *class_prop(Vec<ClassProp> &props, cchar *name, int line) {
  for (int i = 0; i < props.n; i++)
    if (!strcmp(props.v[i].name, name)) return &props.v[i];
  props.add(ClassProp{dupstr(name), false, false, false, false, false, line});
  return &props.v[props.n - 1];
}

static cchar *accessor_name(cchar *kind, cchar *pname) {
  char buf[512];
  snprintf(buf, sizeof(buf), "__pyc_%s_%s__", kind, pname);
  return dupstr(buf);
}

// A decorator's dotted name without the trailing whitespace DParser can
// leave on it (decorator_name_is), or nullptr for one called with arguments.
static char *plain_decorator_name(PyDAST *dec) {
  if (!dec || dec->kind != PY_decorator || dec->children.n != 1 || !dec->children[0]->str_val) return nullptr;
  char *s = dupstr(dec->children[0]->str_val);
  for (int n = (int)strlen(s); n > 0 && isspace((unsigned char)s[n - 1]); n--) s[n - 1] = 0;
  return s;
}

static void relocate(PyDAST *n, cchar *filename, int line) {
  n->filename = filename;
  n->line = line;
  for (PyDAST *c : n->children) relocate(c, filename, line);
}

// Parse `text`, the methods of a throwaway class, and append them to
// `body`, located at `line` of the class they join.
static void add_generated_methods(PyDAST *body, std::string &text, int line) {
  std::string src = "class __pyc_prop__:\n" + text;
  PyDAST *gen = dparse_python_buf_to_ast("<property>", src.c_str(), (int)src.size());
  if (!gen || !gen->children.n) fail("internal error: property accessor generation failed to parse");
  for (PyDAST *meth : gen->children[0]->children.last()->children)
    if (meth->kind == PY_funcdef) {
      relocate(meth, body->filename, line);
      body->add(meth);
    }
}

static bool class_body_defines(PyDAST *body, cchar *fname) {
  for (PyDAST *d0 : body->children) {
    PyDAST *d = d0->kind == PY_decorated ? d0->children.last() : d0;
    if (d->kind == PY_funcdef && d->children.n && d->children[0]->str_val && !strcmp(d->children[0]->str_val, fname))
      return true;
  }
  return false;
}

// `NAME = property(fget, fset, fdel, doc)` in a class body: the functions
// it names (nullptr for an absent or None one), or false when an argument
// is not a plain name, which leaves the statement to be refused as the
// unimplemented builtin it then is.
static bool property_call_args(PyDAST *stmt, cchar *&pname, cchar *fn[3]) {
  if (stmt->kind != PY_assign || stmt->children.n != 2) return false;
  PyDAST *tgt = stmt->children[0], *val = stmt->children[1];
  if (tgt->kind != PY_name || !tgt->str_val) return false;
  if (!(val->kind == PY_power && val->children.n == 2 && val->children[0]->kind == PY_name &&
        val->children[0]->str_val && !strcmp(val->children[0]->str_val, "property") &&
        val->children[1]->kind == PY_call))
    return false;
  pname = tgt->str_val;
  fn[0] = fn[1] = fn[2] = nullptr;
  if (!val->children[1]->children.n) return true;
  PyDAST *args = val->children[1]->children[0];
  Vec<PyDAST *> as;
  if (args->kind == PY_arglist)
    for (PyDAST *c : args->children) as.add(c);
  else
    as.add(args);
  static cchar *kw[] = {"fget", "fset", "fdel"};
  for (int i = 0; i < as.n; i++) {
    PyDAST *a = as[i];
    int slot = i;
    if (a->kind == PY_keyword_arg) {
      if (a->children.n != 2 || !a->children[0]->str_val) return false;
      if (!strcmp(a->children[0]->str_val, "doc")) continue;
      for (slot = 0; slot < 3 && strcmp(a->children[0]->str_val, kw[slot]); slot++);
      a = a->children[1];
    } else if (slot == 3)
      continue;  // doc
    if (slot >= 3 || a->kind != PY_name || !a->str_val) return false;
    if (strcmp(a->str_val, "None")) fn[slot] = a->str_val;
  }
  return true;
}

static cchar *bound_name(PyDAST *stmt);

static bool mentions_class_cell(PyDAST *n) {
  // `super()` and `__class__` read the class the def is lexically in, and
  // `__name` is mangled with it; none survives leaving the class body.
  if (n->kind == PY_name && n->str_val) {
    cchar *s = n->str_val;
    size_t len = strlen(s);
    if (!strcmp(s, "super") || !strcmp(s, "__class__")) return true;
    if (len > 2 && s[0] == '_' && s[1] == '_' && !(s[len - 1] == '_' && s[len - 2] == '_')) return true;
  }
  for (PyDAST *c : n->children)
    if (mentions_class_cell(c)) return true;
  return false;
}

// issues/007: a decorator on a METHOD. A method is found by dispatch on its
// function, so the value a decorator makes of it has no slot to live in.
// For a module-level class it gets one: the decorated def moves out in
// front of the class under a private name, where decoration is the
// ordinary `name = d(f)`, and the method becomes a call of that value,
//
//     @d                          @d
//     def m(self, a, b=1): ...    def __pyc_dec_C_m__(self, a, b=1): ...
//                                 class C:
//                                   def m(self, a, b):
//                                     return __pyc_dec_C_m__(self, a, b)
//
// which is what CPython's `C.m = d(m)` does on `c.m(a, b)`. The signature a
// caller sees in CPython is the WRAPPER's, which is not known here, so the
// method takes every parameter of the original and none of its defaults
// (those stay with the function the decorator receives): a call that
// leans on a wrapper's own defaults is a compile error, not a guess. The
// decorators run just before the class statement instead of inside it. A def this cannot
// express (`*args`, `super()`, a nested class) is left for build_if1 to
// refuse.
static void hoist_decorated_method(cchar *cname, PyDAST *body, int i, Vec<PyDAST *> &hoist) {
  PyDAST *stmt = body->children[i];
  if (stmt->kind != PY_decorated || stmt->children.n < 2 || stmt->children.last()->kind != PY_funcdef) return;
  PyDAST *def = stmt->children.last();
  if (def->children.n < 3 || def->children[1]->kind != PY_parameters) return;
  for (int k = 0; k < stmt->children.n - 1; k++) {
    Vec<PyDAST *> decs;
    if (stmt->children[k]->kind == PY_suite)
      for (PyDAST *c : stmt->children[k]->children) decs.add(c);
    else
      decs.add(stmt->children[k]);
    for (PyDAST *d : decs) {
      char *dn = plain_decorator_name(d);
      if (dn && (!strcmp(dn, "staticmethod") || !strcmp(dn, "classmethod") || !strcmp(dn, "property") ||
                 !strcmp(dn, "__pyc_metamethod__")))
        return;
    }
  }
  PyDAST *params = def->children[1];
  PyDAST *formals = params->children.n ? params->children[0] : nullptr;
  if (params->children.n > 1 || (formals && formals->kind != PY_varargslist)) return;
  std::string names;
  if (formals)
    for (PyDAST *f : formals->children) {
      PyDAST *nm = f->kind == PY_arg_default && f->children.n == 2 ? f->children[0] : f;
      if (nm->kind != PY_name || !nm->str_val) return;
      names += (names.size() ? ", " : "") + std::string(nm->str_val);
    }
  if (mentions_class_cell(def)) return;
  cchar *mname = def->children[0]->str_val;
  std::string priv = std::string("__pyc_dec_") + cname + "_" + mname + "__";
  std::string text = std::string("  def ") + mname + "(" + names + "):\n    return " + priv + "(" + names + ")\n";
  std::string src = "class __pyc_prop__:\n" + text;
  PyDAST *gen = dparse_python_buf_to_ast("<property>", src.c_str(), (int)src.size());
  if (!gen || !gen->children.n) fail("internal error: decorated method forwarder failed to parse");
  PyDAST *cbody = gen->children[0]->children.last();
  PyDAST *fwd = cbody->kind == PY_funcdef ? cbody : cbody->children[0];
  relocate(fwd, def->filename, def->line);
  def->children[0]->str_val = dupstr(priv.c_str());
  fwd->parent = body;
  body->children.v[i] = fwd;
  hoist.add(stmt);
}

// issues/117: `NAME = property(GETTER)` whose getter's whole body is
// `return self.FIELD` is nothing but a public name for a private field.
// Renaming that field to NAME inside the class makes `obj.NAME` an
// ordinary field read, with no accessor call (voronoi2's SiteList.xmin).
// The rename only reaches the class body, so it is taken only when no
// other place in the program names FIELD: a subclass or an outside
// function storing `o.FIELD` would otherwise write a different field.
static Vec<PyDAST *> property_scan_roots;

static int count_attr(PyDAST *n, cchar *attr) {
  int c = n->kind == PY_attribute && n->children.n && n->children[0]->str_val &&
          !strcmp(n->children[0]->str_val, attr);
  for (PyDAST *k : n->children) c += count_attr(k, attr);
  return c;
}

static int count_self_attr(PyDAST *n, cchar *attr) {
  int c = n->kind == PY_power && n->children.n >= 2 && n->children[0]->kind == PY_name && n->children[0]->str_val &&
          !strcmp(n->children[0]->str_val, "self") && n->children[1]->kind == PY_attribute &&
          n->children[1]->children.n && n->children[1]->children[0]->str_val &&
          !strcmp(n->children[1]->children[0]->str_val, attr);
  for (PyDAST *k : n->children) c += count_self_attr(k, attr);
  return c;
}

// `self.FROM` -> `self.TO`, marked as the field itself.
static void rename_self_attr(PyDAST *n, cchar *from, cchar *to) {
  if (n->kind == PY_power && n->children.n >= 2 && n->children[0]->kind == PY_name && n->children[0]->str_val &&
      !strcmp(n->children[0]->str_val, "self") && n->children[1]->kind == PY_attribute &&
      n->children[1]->children.n && n->children[1]->children[0]->str_val &&
      !strcmp(n->children[1]->children[0]->str_val, from)) {
    n->children[1]->children[0]->str_val = to;
    if (n->children.n == 2) n->is_raw_field = 1;
  }
  for (PyDAST *c : n->children) rename_self_attr(c, from, to);
}

// `return self.ATTR` as the getter's entire body -> ATTR, else nullptr.
static cchar *trivial_getter_field(PyDAST *fdef) {
  PyDAST *body = fdef->children.last();
  if (body->kind == PY_suite) {
    if (body->children.n != 1) return nullptr;
    body = body->children[0];
  }
  if (body->kind != PY_return_stmt || body->children.n != 1) return nullptr;
  PyDAST *r = body->children[0];
  if (!(r->kind == PY_power && r->children.n == 2 && r->children[0]->kind == PY_name && r->children[0]->str_val &&
        !strcmp(r->children[0]->str_val, "self") && r->children[1]->kind == PY_attribute &&
        r->children[1]->children.n && r->children[1]->children[0]->str_val))
    return nullptr;
  return r->children[1]->children[0]->str_val;
}

static cchar *public_name_for_field(PyDAST *body, cchar *pname, cchar *fn[3]) {
  if (!fn[0] || fn[1] || fn[2]) return nullptr;
  cchar *field = nullptr;
  for (PyDAST *d : body->children)
    if (d->kind == PY_funcdef && d->children.n && d->children[0]->str_val && !strcmp(d->children[0]->str_val, fn[0]))
      field = trivial_getter_field(d);
  if (!field || !strcmp(field, pname)) return nullptr;
  int inside = count_attr(body, field), everywhere = 0;
  for (PyDAST *r : property_scan_roots) everywhere += count_attr(r, field);
  // ... and every one in it must be a `self.FIELD`, which the rename reaches.
  if (inside != everywhere || inside != count_self_attr(body, field)) return nullptr;
  return field;
}

static void scan_class_properties(PyDAST *cls, Vec<PyDAST *> *hoist) {
  cchar *cname = cls->children[0]->str_val;
  PyDAST *body = cls->children.last();
  if (body->kind != PY_suite) {  // `class C: STMT`
    PyDAST *suite = new PyDAST();
    suite->kind = PY_suite;
    suite->filename = body->filename;
    suite->line = body->line;
    suite->add(body);
    suite->parent = cls;
    cls->children.v[cls->children.n - 1] = body = suite;
  }
  Vec<ClassProp> props;
  std::string gen;
  int nstmts = body->children.n;
  for (int i = 0; i < nstmts; i++) {
    PyDAST *stmt = body->children[i];
    // The accessors a class writes out itself (the ctypes lowering does).
    if (stmt->kind == PY_funcdef && stmt->children.n && stmt->children[0]->str_val) {
      cchar *f = stmt->children[0]->str_val;
      size_t len = strlen(f);
      if (len > 12 && !strncmp(f, "__pyc_", 6) && f[9] == '_' && !strcmp(f + len - 2, "__")) {
        char *pn = dupstr(f + 10);
        pn[len - 12] = 0;
        if (!strncmp(f + 6, "get", 3)) class_prop(props, pn, stmt->line)->get = true;
        else if (!strncmp(f + 6, "set", 3)) class_prop(props, pn, stmt->line)->set = true;
        else if (!strncmp(f + 6, "del", 3)) class_prop(props, pn, stmt->line)->del = true;
      }
      continue;
    }
    cchar *pname = nullptr, *fn[3];
    if (property_call_args(stmt, pname, fn)) {
      ClassProp *p = class_prop(props, pname, stmt->line);
      p->defines = true;
      p->get = p->set = p->del = false;  // the assignment replaces the descriptor
      if (cchar *field = public_name_for_field(body, pname, fn)) {
        // Reads stay field reads: NAME is the field now. The class still
        // gets the raising setter and deleter, which its own stores to
        // the field (is_raw_field) do not go through.
        rename_self_attr(body, field, dupstr(pname));
        p->get = p->is_field = true;
        stmt->kind = PY_pass_stmt;
        stmt->children.clear();
        continue;
      }
      static cchar *kinds[] = {"get", "set", "del"};
      for (int k = 0; k < 3; k++) {
        if (!fn[k]) continue;
        // The property holds the FUNCTION, so the call is not virtual: a
        // subclass redefining it does not change the property.
        std::string callee = class_body_defines(body, fn[k]) ? std::string(cname) + "." + fn[k] : std::string(fn[k]);
        gen += std::string("  def ") + accessor_name(kinds[k], pname) + (k == 1 ? "(self, v):\n" : "(self):\n");
        gen += std::string(k == 0 ? "    return " : "    ") + callee + (k == 1 ? "(self, v)\n" : "(self)\n");
        (k == 0 ? p->get : k == 1 ? p->set : p->del) = true;
      }
      stmt->kind = PY_pass_stmt;  // `property` itself is never evaluated
      stmt->children.clear();
      continue;
    }
    if (stmt->kind != PY_decorated || stmt->children.n < 2 || stmt->children.last()->kind != PY_funcdef) continue;
    do {
      // Only the OUTERMOST decorator can be the property: it is applied last,
      // to whatever the ones under it made of the function, and those stay.
      PyDAST *first = stmt->children[0];
      Vec<PyDAST *> *holder = &stmt->children;
      if (first->kind == PY_suite) {
        if (!first->children.n) break;
        holder = &first->children;
        first = first->children[0];
      }
      char *dn = plain_decorator_name(first);
      if (!dn) break;
      PyDAST *def = stmt->children.last();
      cchar *fname = def->children[0]->str_val;
      cchar *kind = nullptr;
      char *dot = strrchr(dn, '.');
      if (!strcmp(dn, "property"))
        kind = "get";
      else if (dot && (!strcmp(dot + 1, "setter") || !strcmp(dot + 1, "deleter") || !strcmp(dot + 1, "getter"))) {
        // `@P.setter def F`: CPython binds F to a copy of P with the new
        // function. That is P itself only when F is P's name.
        *dot = 0;
        cchar *base = strrchr(dn, '.') ? strrchr(dn, '.') + 1 : dn;
        if (strcmp(base, fname))
          fail("%s:%d: error: @%s.%s on a function named '%s' makes a second property; name the function '%s' "
               "(issues/007)", stmt->filename ? stmt->filename : "?", first->line, dn, dot + 1, fname, base);
        if (!strcmp(dot + 1, "getter"))
          fail("%s:%d: error: @%s.getter is not supported; define the getter with @property (issues/007)",
               stmt->filename ? stmt->filename : "?", first->line, dn);
        kind = !strcmp(dot + 1, "setter") ? "set" : "del";
      } else
        break;
      bool inherited = kind[0] != 'g' && strchr(dn, '.');  // `@Base.NAME.setter`
      ClassProp *p = class_prop(props, fname, first->line);
      if (kind[0] == 'g') {
        p->defines = p->get = true;
        p->set = p->del = false;  // a new @property replaces the descriptor
      } else {
        if (!inherited && !p->defines)
          fail("%s:%d: error: @%s.%s: '%s' is not a property defined earlier in class '%s' (issues/007)",
               stmt->filename ? stmt->filename : "?", first->line, dn, dot + 1, dn, cname);
        (kind[0] == 's' ? p->set : p->del) = true;
      }
      def->children[0]->str_val = accessor_name(kind, fname);
      // Consume the decorator; the node stays while others remain under it.
      if (holder->n == 1 && (holder == &stmt->children || stmt->children.n == 2)) {
        def->parent = body;
        body->children.v[i] = def;
      } else {
        Vec<PyDAST *> rest;
        for (int k = 1; k < holder->n; k++) rest.add(holder->v[k]);
        holder->clear();
        for (PyDAST *r : rest) holder->add(r);
      }
      } while (0);
    if (hoist) hoist_decorated_method(cname, body, i, *hoist);
  }
  for (int i = 0; i < props.n; i++) {
    ClassProp &p = props.v[i];
    if (!p.is_field && !name_in(pyc_property_names, p.name)) pyc_property_names.add(p.name);
    if (!name_in(pyc_setter_names, p.name)) pyc_setter_names.add(p.name);
    if (!name_in(pyc_deleter_names, p.name)) pyc_deleter_names.add(p.name);
    if (!p.defines) continue;
    // What the property lacks raises, as CPython's descriptor does.
    static cchar *kinds[] = {"get", "set", "del"}, *what[] = {"getter", "setter", "deleter"};
    gen += std::string("  def __pyc_prop_") + p.name + "__(self):\n    pass\n";  // has_computed_member
    if (!name_in(real_property_names, p.name)) real_property_names.add(p.name);
    bool has[] = {p.get, p.set, p.del};
    for (int k = 0; k < 3; k++) {
      if (has[k]) continue;
      gen += std::string("  def ") + accessor_name(kinds[k], p.name) + (k == 1 ? "(self, v):\n" : "(self):\n");
      gen += std::string("    raise AttributeError(\"property '") + p.name + "' of '" + cname + "' object has no " +
             what[k] + "\")\n";
    }
  }
  if (gen.size()) add_generated_methods(body, gen, cls->line);
}

// `hoist`: where a module-level class's decorated methods go
// (hoist_decorated_method); null inside any other statement.
static void scan_properties(PyDAST *n, Vec<PyDAST *> *hoist = nullptr) {
  if (!n) return;
  if (n->kind == PY_classdef && n->children.n >= 2 && n->children[0]->str_val) scan_class_properties(n, hoist);
  if (n->kind == PY_module) {
    for (int i = 0; i < n->children.n; i++) {
      Vec<PyDAST *> hoisted;
      scan_properties(n->children[i], &hoisted);
      if (!hoisted.n) continue;
      Vec<PyDAST *> rest;
      for (int k = i; k < n->children.n; k++) rest.add(n->children[k]);
      n->children.n = i;
      for (PyDAST *h : hoisted) n->add(h);
      for (PyDAST *r : rest) n->children.add(r);
      i += hoisted.n;
    }
    return;
  }
  // A class decorator leaves the class a module-level statement.
  bool through = hoist && n->kind == PY_decorated;
  for (PyDAST *c : n->children) scan_properties(c, through && c == n->children.last() ? hoist : nullptr);
}

// issues/250: a class that binds a property's name to something else (`g = 5`
// or `def g` under a base with a property `g`) hides the property: it takes
// the default accessors, which read and write the attribute itself.
static void hide_inherited_properties(PyDAST *n) {
  if (n->kind == PY_classdef && n->children.n > 2 && n->children.last()->kind == PY_suite) {
    PyDAST *body = n->children.last();
    std::string gen;
    Vec<cchar *> done;
    for (PyDAST *st : body->children) {
      cchar *nm = bound_name(st);
      if (!nm || !pyc_is_property_name(nm) || name_in(done, nm)) continue;
      done.add(nm);
      std::string get = std::string("__pyc_get_") + nm + "__", set = std::string("__pyc_set_") + nm + "__",
                  del = std::string("__pyc_del_") + nm + "__";
      if (class_body_defines(body, get.c_str()) || class_body_defines(body, set.c_str())) continue;  // its own property
      gen += "  def " + get + "(self):\n    return self." + nm + "\n";
      if (name_in(pyc_setter_names, nm)) gen += "  def " + set + "(self, v):\n    self." + nm + " = v\n";
      if (name_in(pyc_deleter_names, nm)) gen += "  def " + del + "(self):\n    pass\n";
    }
    if (gen.size()) {
      std::string src = "class __pyc_prop__:\n" + gen;
      PyDAST *g = dparse_python_buf_to_ast("<property_accessors>", src.c_str(), (int)src.size());
      if (!g || !g->children.n) fail("internal error: property accessor generation failed to parse");
      PyDAST *gbody = g->children[0]->children.last();
      if (gbody->kind == PY_funcdef) body->add(gbody);
      else for (PyDAST *m : gbody->children) body->add(m);
    }
  }
  for (PyDAST *c : n->children) hide_inherited_properties(c);
}

// issues/173 item 1: a class attribute stored through its class.
//
// An instance copies its class's attributes when it is made, and a subclass
// when it is defined, so a later `A.n = 4` reached neither. CPython looks the
// name up when it is read: the instance's own value, then the classes of the
// MRO. For a name some code stores on a class, and reads in any way but
// through the class that holds it, that lookup is written out as accessors,
// chosen by dispatch on the receiver as a property's are:
//
//     class A:
//       n = 2
//       __pyc_own_n__ = False                 # an instance's own value?
//       def __pyc_get_n__(self):
//         return self.n if self.__pyc_own_n__ else A.n
//       def __pyc_set_n__(self, v): self.n = v; self.__pyc_own_n__ = True
//       @__pyc_metamethod__                   # `cls.n`, on a class value
//       def __pyc_get_n__(cls): return A.n
//       @__pyc_metamethod__
//       def __pyc_set_n__(cls, v): A.n = v
//       @staticmethod                         # `B.n`, B a subclass by name
//       def __pyc_cls_get_n__(): return A.n
//
// A subclass inherits them. One that may get a value of its own from a store
// (`B.n = 5`) has its own set, which ask `B.__pyc_cown_n__` first and then the
// base. The scan below only decides which NAMES take accessors; a name with
// accessors it did not need behaves the same.
static Vec<cchar *> class_attr_names;

struct ClassDecl {
  PyDAST *def, *body;
  cchar *name;
  bool top, decorated;
};

static cchar *trailing_attr(PyDAST *n) {
  if (!n || n->kind != PY_power || n->children.n < 2) return nullptr;
  PyDAST *a = n->children.last();
  return a->kind == PY_attribute && a->children.n ? a->children[0]->str_val : nullptr;
}

static void body_names(PyDAST *n, Vec<cchar *> &out) {
  if (n->kind == PY_name && n->str_val) out.add(n->str_val);
  if (n->kind == PY_tuple || n->kind == PY_testlist || n->kind == PY_exprlist || n->kind == PY_star_expr)
    for (PyDAST *c : n->children) body_names(c, out);
}

// The names a class body binds by assignment; `annotated`, by `x: T = v`.
static void class_body_values(PyDAST *body, Vec<cchar *> &out, Vec<cchar *> *annotated = nullptr) {
  for (PyDAST *s : body->children) {
    if (s->kind == PY_assign)
      for (int i = 0; i < s->children.n - 1; i++) body_names(s->children[i], out);
    if (s->kind == PY_annassign && s->children.n == 3) {
      body_names(s->children[0], out);
      if (annotated) body_names(s->children[0], *annotated);
    }
  }
}

static cchar *bound_name(PyDAST *stmt);
static PyDAST *copy_pyast(PyDAST *n);

struct ClassAttrScan {
  Vec<ClassDecl> classes;
  std::set<std::string> class_names;
  std::map<std::string, std::set<std::string>> by_name;  // attribute -> classes whose NAME a store goes through
  std::set<std::string> by_value, by_instance, read_through;
  std::set<PyDAST *> targets;
  std::set<PyDAST *> entered;
  std::multiset<std::string> shadowed;  // class names the enclosing functions bind to something else

  void classes_in(PyDAST *n, bool top) {
    for (PyDAST *c : n->children) {
      PyDAST *d = c->kind == PY_decorated && c->children.n ? c->children.last() : c;
      if (d->kind == PY_classdef && d->children.n >= 2 && d->children[0]->str_val) {
        if (d->children.last()->kind != PY_suite) {  // `class B(A): pass`
          PyDAST *st = d->children.last(), *body = new PyDAST;
          body->kind = PY_suite;
          body->filename = st->filename;
          body->line = st->line;
          body->col = st->col;
          body->add(st);
          body->parent = d;
          d->children[d->children.n - 1] = body;
        }
        classes.add(ClassDecl{d, d->children.last(), d->children[0]->str_val, top, d != c});
        class_names.insert(d->children[0]->str_val);
      }
      classes_in(d, false);
    }
  }

  // What the attribute of `n` is taken from: 'c' a class by name (`who`),
  // 'v' a class value, 'i' anything else.
  char base_kind(PyDAST *n, cchar *cls_param, cchar *&who) {
    PyDAST *b = n->children[n->children.n - 2];
    if (n->children.n == 2) {
      if (b->kind != PY_name || !b->str_val) return 'i';
      if (cls_param && !strcmp(b->str_val, cls_param)) return 'v';
      who = b->str_val;
      return class_names.count(who) && !shadowed.count(who) ? 'c' : 'i';
    }
    if (b->kind == PY_attribute && b->children.n && b->children[0]->str_val) {
      who = b->children[0]->str_val;
      if (!strcmp(who, "__class__")) return 'v';
      return class_names.count(who) ? 'c' : 'i';  // `module.C.n`
    }
    if (b->kind == PY_call && n->children.n == 3 && n->children[0]->kind == PY_name && n->children[0]->str_val &&
        !strcmp(n->children[0]->str_val, "type"))
      return 'v';
    return 'i';
  }

  void target(PyDAST *t, cchar *cls_param) {
    if (t->kind == PY_tuple || t->kind == PY_testlist || t->kind == PY_exprlist || t->kind == PY_star_expr) {
      for (PyDAST *c : t->children) target(c, cls_param);
      return;
    }
    cchar *a = trailing_attr(t), *who = nullptr;
    if (!a) return;
    targets.insert(t);
    char k = base_kind(t, cls_param, who);
    if (k == 'c') by_name[a].insert(who);
    if (k == 'v') by_value.insert(a);
    if (k == 'i') by_instance.insert(a);
  }

  // The class names a function binds itself: a parameter, or a name it assigns.
  void bound_in(PyDAST *n, std::set<std::string> &out, std::set<std::string> &globals) {
    auto add = [&](PyDAST *t) {
      Vec<cchar *> v;
      body_names(t, v);
      for (cchar *x : v)
        if (class_names.count(x)) out.insert(x);
    };
    if (n->kind == PY_funcdef || n->kind == PY_async_funcdef || n->kind == PY_lambda || n->kind == PY_classdef) return;
    if (n->kind == PY_assign)
      for (int i = 0; i < n->children.n - 1; i++) add(n->children[i]);
    if ((n->kind == PY_annassign || n->kind == PY_for_stmt) && n->children.n) add(n->children[0]);
    if (n->kind == PY_global_stmt)
      for (PyDAST *c : n->children) if (c->str_val) globals.insert(c->str_val);
    for (PyDAST *c : n->children) bound_in(c, out, globals);
  }

  static void param_names(PyDAST *n, Vec<cchar *> &out) {
    if (n->kind == PY_name && n->str_val) out.add(n->str_val);
    for (PyDAST *c : n->children) param_names(c, out);
  }

  void scan(PyDAST *n, cchar *cls_param) {
    if ((n->kind == PY_funcdef || n->kind == PY_async_funcdef || n->kind == PY_lambda) && !entered.count(n)) {
      entered.insert(n);
      std::set<std::string> bound, globals;
      for (PyDAST *c : n->children) {
        if (c->kind == PY_parameters || c->kind == PY_varargslist) {
          Vec<cchar *> v;
          param_names(c, v);  // a default or annotation naming a class too: then its stores count as an instance's
          for (cchar *x : v) if (class_names.count(x)) bound.insert(x);
        } else
          bound_in(c, bound, globals);
      }
      for (const std::string &g : globals) bound.erase(g);
      for (const std::string &x : bound) shadowed.insert(x);
      scan(n, cls_param);
      for (const std::string &x : bound) shadowed.erase(shadowed.find(x));
      return;
    }
    if (n->kind == PY_funcdef && n->children.n > 1 && n->children[0]->str_val &&
        !strcmp(n->children[0]->str_val, "__pyc_unew__") && n->children[1]->children.n) {
      PyDAST *vl = n->children[1]->children[0];  // a class is its first parameter too
      if (vl->children.n && vl->children[0]->kind == PY_name) cls_param = vl->children[0]->str_val;
    }
    if (n->kind == PY_decorated && n->children.n >= 2 && n->children.last()->kind == PY_funcdef) {
      bool cm = false;
      PyDAST *d = n->children[0];
      if (d->kind == PY_suite) {
        for (PyDAST *c : d->children)
          if (char *dn = plain_decorator_name(c)) cm = cm || !strcmp(dn, "classmethod");
      } else if (char *dn = plain_decorator_name(d))
        cm = !strcmp(dn, "classmethod");
      PyDAST *def = n->children.last();
      PyDAST *vl = cm && def->children.n > 1 && def->children[1]->children.n ? def->children[1]->children[0] : nullptr;
      if (vl && vl->children.n && vl->children[0]->kind == PY_name) cls_param = vl->children[0]->str_val;
    }
    if (n->kind == PY_assign)
      for (int i = 0; i < n->children.n - 1; i++) target(n->children[i], cls_param);
    else if ((n->kind == PY_annassign || n->kind == PY_for_stmt || (n->kind == PY_augassign && n->children.n >= 3)) &&
             n->children.n) {
      target(n->children[0], cls_param);
      if (n->kind == PY_augassign) targets.erase(n->children[0]);  // it reads too
    }
    if (n->kind == PY_power)
      for (int i = 1; i < n->children.n; i++) {
        PyDAST *t = n->children[i];
        if (t->kind != PY_attribute || !t->children.n || !t->children[0]->str_val) continue;
        if (i == n->children.n - 1 && targets.count(n)) continue;
        PyDAST head = *n;  // the trailers up to this one
        head.children.clear();
        for (int k = 0; k <= i; k++) head.children.add(n->children[k]);
        cchar *who = nullptr;
        char k = base_kind(&head, cls_param, who);
        bool own = false;  // through the class whose body defines it
        if (k == 'c')
          for (ClassDecl &c : classes)
            if (!strcmp(c.name, who)) {
              Vec<cchar *> v;
              class_body_values(c.body, v);
              own = name_in(v, t->children[0]->str_val);
            }
        if (!own) read_through.insert(t->children[0]->str_val);
      }
    for (PyDAST *c : n->children) scan(c, cls_param);
  }

  Vec<PyDAST *> bases(ClassDecl &c) {
    Vec<PyDAST *> out;
    for (int i = 1; i < c.def->children.n - 1; i++) {
      PyDAST *b = c.def->children[i];
      if (b->kind == PY_tuple || b->kind == PY_arglist || b->kind == PY_testlist)
        for (PyDAST *x : b->children) out.add(x);
      else
        out.add(b);
    }
    return out;
  }

  bool has(ClassDecl &c, cchar *attr, int depth = 0) {
    Vec<cchar *> v;
    class_body_values(c.body, v);
    if (name_in(v, attr) || by_name[attr].count(c.name)) return true;
    for (PyDAST *b : bases(c))
      if (depth < 64 && base_has(b, attr, depth + 1)) return true;
    return false;
  }

  bool base_has(PyDAST *b, cchar *attr, int depth) {
    cchar *bn = b->kind == PY_name ? b->str_val : trailing_attr(b);
    if (bn)
      for (ClassDecl &c : classes)
        if (!strcmp(c.name, bn) && has(c, attr, depth)) return true;
    return false;
  }
};

static std::string dotted_text(PyDAST *n) {
  if (n->kind == PY_name) return n->str_val;
  std::string s = n->children[0]->str_val ? n->children[0]->str_val : "";
  for (int i = 1; i < n->children.n; i++) s += std::string(".") + n->children[i]->children[0]->str_val;
  return s;
}

// The accessors' own `self.n` and `K.n` are the field; a base's `B.n` is not.
static void mark_raw_attribute(PyDAST *n, cchar *attr, cchar *cls) {
  if (n->kind == PY_power && n->children.n == 2 && n->children[0]->kind == PY_name && trailing_attr(n) &&
      !strcmp(trailing_attr(n), attr) &&
      (!strcmp(n->children[0]->str_val, "self") || !strcmp(n->children[0]->str_val, cls)))
    n->is_raw_field = 1;
  for (PyDAST *c : n->children) mark_raw_attribute(c, attr, cls);
}

static void add_class_attribute_accessors(ClassAttrScan &s, ClassDecl &c, cchar *attr) {
  std::string n = attr, k = c.name, own = "__pyc_own_" + n + "__", cown = "__pyc_cown_" + n + "__";
  Vec<cchar *> v;
  class_body_values(c.body, v);
  bool defines = name_in(v, attr);
  bool stored = s.by_name[n].count(k) || s.by_value.count(n);
  bool inst = s.by_instance.count(n);
  // `c.n = v` may store on a class too, c a variable that holds one. The class
  // then needs a setter of its own: the base's would change the base. Where no
  // such store is reached, the flag stays False and its test folds away.
  if (!defines && !stored && !inst) return;  // the base's accessors serve it
  std::string base;                 // where the value comes from until a store gives this class its own
  if (!defines)
    for (PyDAST *b : s.bases(c))
      if (s.base_has(b, attr, 0)) {
        if (base.size() && !stored) {  // only a store through a variable could: refused if one is reached
          std::string src = "class __pyc_attr__:\n  @__pyc_metamethod__\n  def __pyc_set_" + n +
                            "__(cls, v):\n    cls.__pyc_class_attribute_of_several_bases__(v)\n";
          PyDAST *g = dparse_python_buf_to_ast("<class_attributes>", src.c_str(), (int)src.size());
          relocate(g, c.body->filename, c.def->line);
          for (PyDAST *m : g->children[0]->children.last()->children) c.body->add(m);
          return;
        }
        if (base.size())
          fail("%s:%d: error: class '%s' may be given its own '%s' and inherits one from several bases, which is not "
               "supported (issues/173)",
               c.def->filename ? c.def->filename : "?", c.def->line, c.name, attr);
        base = dotted_text(b);
      }
  std::string get, iget, src = "class __pyc_attr__:\n", mine = k + "." + n;
  if (defines)
    get = iget = "    return " + mine + "\n";
  else {
    // Asked first: a store no call reaches gives the class nothing.
    src += "  " + cown + " = False\n";
    std::string test = "    if " + k + "." + cown + ":\n      return " + mine + "\n    ";
    std::string none = "has no attribute '" + n + "'\")\n";
    get = test + (base.size() ? "return " + base + "." + n + "\n"
                              : "raise AttributeError(\"type object '" + k + "' " + none);
    iget = test + (base.size() ? "return " + base + "." + n + "\n"
                               : "raise AttributeError(\"'" + k + "' object " + none);
  }
  std::string set = "    " + mine + " = v\n" + (defines ? "" : "    " + k + "." + cown + " = True\n");
  if (inst) {
    src += "  " + own + " = False\n";
    src += "  def __pyc_set_" + n + "__(self, v):\n    self." + n + " = v\n    self." + own + " = True\n";
  }
  src += "  def __pyc_get_" + n + "__(self):\n";
  if (inst) src += "    if self." + own + ":\n      return self." + n + "\n";
  src += iget;
  src += "  @__pyc_metamethod__\n  def __pyc_get_" + n + "__(cls):\n" + get;
  src += "  @__pyc_metamethod__\n  def __pyc_set_" + n + "__(cls, v):\n" + set;
  src += "  @staticmethod\n  def __pyc_cls_get_" + n + "__():\n" + get;
  src += "  @staticmethod\n  def __pyc_cls_set_" + n + "__(v):\n" + set;
  PyDAST *g = dparse_python_buf_to_ast("<class_attributes>", src.c_str(), (int)src.size());
  if (!g || !g->children.n) fail("internal error: class attribute accessor generation failed to parse");
  mark_raw_attribute(g, attr, c.name);
  relocate(g, c.body->filename, c.def->line);
  for (PyDAST *m : g->children[0]->children.last()->children) c.body->add(m);
}

static void lower_class_attributes(Vec<PyDAST *> &roots) {
  class_attr_names.clear();
  ClassAttrScan s;
  for (PyDAST *r : roots) s.classes_in(r, true);
  for (PyDAST *r : roots) s.scan(r, nullptr);
  std::set<std::string> names = s.by_value;
  for (auto &e : s.by_name) names.insert(e.first);
  for (const std::string &n : names) {
    cchar *attr = dupstr(n.c_str());
    if (!s.read_through.count(n) && !s.by_value.count(n)) continue;
    if (pyc_is_property_name(attr) || pyc_is_setter_name(attr)) continue;
    bool any = false, ok = true;
    for (ClassDecl &c : s.classes) {
      if (class_body_defines(c.body, attr)) ok = false;  // a method (issues/253)
      Vec<cchar *> v, annotated;
      class_body_values(c.body, v, &annotated);
      if (name_in(v, attr) || s.by_name[n].count(c.name)) {
        any = true;
        // A decorated class's annotated names are its instances' fields.
        if (c.decorated && name_in(annotated, attr)) ok = false;
      }
    }
    if (!any || !ok) continue;
    class_attr_names.add(attr);
  }
  for (cchar *attr : class_attr_names) {
    for (ClassDecl &c : s.classes)
      if (s.has(c, attr)) {
        add_class_attribute_accessors(s, c, attr);
      }
    pyc_add_property_name(attr);
    pyc_add_setter_name(attr);
  }
}

bool pyc_is_class_attr_name(cchar *name) { return name_in(class_attr_names, name); }

// issues/256: a class's own `__new__`.
//
//     class P:                              class P:
//       def __new__(cls, x):                  @staticmethod
//         o = super().__new__(cls)            def __pyc_unew__(cls, x):
//         return o                              o = __pyc_alloc_of__(cls)
//       def __init__(self, x): ...              return o
//                                             @__pyc_metamethod__
//                                             def __pyc_alloc__(cls, extra=0): return __pyc_new_instance__(P)
//                                             @__pyc_metamethod__
//                                             def __call__(cls, x):       # replaces the call of the class
//                                               o = P.__pyc_unew__(cls, x)
//                                               if isinstance(o, P): o.__pyc_init__(x)
//                                               return o
//                                             def __pyc_init__(self, x): self.__init__(x)
//
// Every class that inherits a `__new__` has its own `__call__`, `__pyc_alloc__`
// and `__pyc_init__`. `__pyc_init__` is dispatched on what `__new__` returned,
// as type.__call__ runs `type(o).__init__`: a factory returns a subclass's
// instance. Both functions get the call's own arguments, and each fills its own
// defaults. So the wrapper has their signature when the functions it may call
// agree on one with constant defaults, and takes `*args` otherwise.
struct NewLowering {
  ClassAttrScan s;
  bool any_def = false, any_call = false;

  static PyDAST *def_in(ClassDecl *c, cchar *name) {
    PyDAST *r = nullptr;
    for (PyDAST *st : c->body->children) {
      PyDAST *d = st->kind == PY_decorated ? st->children.last() : st;
      if (d->kind == PY_funcdef && d->children.n && d->children[0]->str_val && !strcmp(d->children[0]->str_val, name))
        r = d;
    }
    return r;
  }

  [[noreturn]] static void refuse(PyDAST *at, const std::string &msg) {
    fail("%s:%d: error: %s (issues/256)", at->filename ? at->filename : "?", at->line, msg.c_str());
    abort();
  }

  ClassDecl *find(PyDAST *b) {
    cchar *n = b->kind == PY_name ? b->str_val : trailing_attr(b);
    if (n)
      for (ClassDecl &c : s.classes)
        if (!strcmp(c.name, n)) return &c;
    return nullptr;
  }

  // A base that holds no state and has no `__new__` of its own.
  static bool plain_base(PyDAST *b) {
    if (b->kind == PY_keyword_arg) return b->children.n == 2 && plain_base(b->children[1]);
    cchar *n = b->kind == PY_name ? b->str_val : trailing_attr(b);
    return n && (!strcmp(n, "object") || !strcmp(n, "ABC") || !strcmp(n, "ABCMeta"));
  }

  Vec<ClassDecl *> mro(ClassDecl *c, int depth = 0) {
    std::vector<Vec<ClassDecl *>> lists;
    Vec<ClassDecl *> out, direct;
    out.add(c);
    if (depth > 64) return out;
    for (PyDAST *b : s.bases(*c))
      if (ClassDecl *d = find(b))
        if (d != c) lists.push_back(mro(d, depth + 1)), direct.add(d);
    lists.push_back(direct);
    while (true) {
      ClassDecl *next = nullptr;
      bool left = false;
      for (auto &l : lists) {
        if (!l.n) continue;
        left = true;
        bool ok = true;
        for (auto &m : lists)
          for (int i = 1; i < m.n; i++) ok = ok && m[i] != l[0];
        if (ok) {
          next = l[0];
          break;
        }
      }
      if (!left || !next) return out;
      out.add(next);
      for (auto &l : lists)
        if (l.n && l[0] == next) l.remove_index(0);
    }
  }

  PyDAST *opaque_base(ClassDecl *c) {
    for (ClassDecl *k : mro(c))
      for (PyDAST *b : s.bases(*k))
        if (!find(b) && !plain_base(b)) return b;
    return nullptr;
  }

  // The call of the class is already replaced (an enum, a namedtuple).
  bool replaced_call(ClassDecl *c) {
    for (ClassDecl *k : mro(c))
      for (PyDAST *st : k->body->children)
        if (st->kind == PY_decorated && !bound_name(st) && st->children.last()->kind == PY_funcdef &&
            !strcmp(st->children.last()->children[0]->str_val, "__call__"))
          return true;
    return false;
  }

  ClassDecl *definer(ClassDecl *c, cchar *name, ClassDecl *after = nullptr) {
    bool on = !after;
    for (ClassDecl *k : mro(c)) {
      if (on && def_in(k, name)) return k;
      if (k == after) on = true;
    }
    return nullptr;
  }

  void find_uses(PyDAST *n) {
    if (n->kind == PY_power)
      for (int i = 1; i + 1 < n->children.n; i++) any_call = any_call || is_new_call(n, i);
    for (PyDAST *c : n->children) find_uses(c);
  }

  static bool is_new_call(PyDAST *n, int i) {
    PyDAST *a = n->children[i];
    return a->kind == PY_attribute && a->children.n && a->children[0]->str_val &&
           !strcmp(a->children[0]->str_val, "__new__") && n->children[i + 1]->kind == PY_call;
  }

  static PyDAST *expression(const std::string &text, PyDAST *at) {
    std::string src = text + "\n";
    PyDAST *g = dparse_python_buf_to_ast("<new>", src.c_str(), (int)src.size());
    if (!g || !g->children.n) fail("internal error: __new__ lowering failed to parse");
    PyDAST *e = g->children[0];
    while (e->kind != PY_power && e->children.n == 1) e = e->children[0];
    relocate(e, at->filename, at->line);
    return e;
  }

  static Vec<PyDAST *> call_args(PyDAST *call) {
    Vec<PyDAST *> out;
    for (PyDAST *a : call->children)
      if (a->kind == PY_arglist)
        for (PyDAST *x : a->children) out.add(x);
      else
        out.add(a);
    return out;
  }

  static bool is_name(PyDAST *n, cchar *name) { return n->kind == PY_name && n->str_val && !strcmp(n->str_val, name); }

  // `H.__new__(X, ...)`, `in` the class whose body holds it.
  void rewrite_call(PyDAST *n, int i, ClassDecl *in) {
    PyDAST *h = n->children[0], *call = n->children[i + 1];
    Vec<PyDAST *> args = call_args(call);
    if (!args.n || args[0]->kind == PY_star_arg || args[0]->kind == PY_keyword_arg || args[0]->kind == PY_dstar_arg)
      refuse(n, "`__new__` is called without its class");
    ClassDecl *to = nullptr;
    PyDAST *base = nullptr;  // the expression `to` is reached through
    if (i == 2 && is_name(h, "super") && n->children[1]->kind == PY_call) {
      Vec<PyDAST *> sa = call_args(n->children[1]);
      ClassDecl *from = sa.n ? find(sa[0]) : in;
      if (!from) refuse(n, "`super().__new__` outside a class");
      if (PyDAST *b = opaque_base(from)) refuse(n, "`super().__new__` in a class that derives from " + dotted_text(b) + " is not supported");
      to = definer(from, "__new__", from);
      if (to)
        for (ClassDecl &d : s.classes) {
          bool below = false;
          for (ClassDecl *k : mro(&d)) below = below || k == from;
          if (below && definer(&d, "__new__", from) != to)
            refuse(n, std::string("`super().__new__` means a different class's for ") + d.name + ", which is not supported");
        }
      else
        for (ClassDecl &d : s.classes) {
          bool below = false;
          for (ClassDecl *k : mro(&d)) below = below || k == from;
          if (below && definer(&d, "__new__", from))
            refuse(n, std::string("`super().__new__` means a different class's for ") + d.name + ", which is not supported");
        }
      if (to)
        for (PyDAST *b : s.bases(*from))
          if (ClassDecl *d = find(b))
            if (!base && definer(d, "__new__") == to) base = b;
    } else if (i == 1 && is_name(h, "object")) {
    } else {
      PyDAST head = *n;
      head.children.clear();
      for (int k = 0; k < i; k++) head.children.add(n->children[k]);
      PyDAST *e = i == 1 ? h : &head;
      ClassDecl *c = find(e);
      if (c) {
        to = definer(c, "__new__");
        if (!to && (opaque_base(c) || replaced_call(c)))
          refuse(n, std::string("`") + c->name + ".__new__` is not one pyc can call");
        if (to) base = copy_pyast(e);
      } else if (any_def)
        refuse(n, "`__new__` called on a class known only at run time is not supported where a class defines its own");
    }
    Vec<PyDAST *> out;
    if (to) {
      if (!base) refuse(n, "`super().__new__` could not be resolved");
      PyDAST *b = copy_pyast(base);
      if (b->kind == PY_power)
        for (PyDAST *c : b->children) out.add(c);
      else
        out.add(b);
      PyDAST *a = copy_pyast(n->children[i]);
      a->children[0]->str_val = "__pyc_unew__";
      out.add(a);
      out.add(call);
    } else {
      // object.__new__ takes only the class when the class has its own.
      std::string extra;
      for (int k = 1; k < args.n; k++) {
        PyDAST *a = args[k];
        if ((a->kind != PY_star_arg && a->kind != PY_dstar_arg) || a->children.n != 1 || a->children[0]->kind != PY_name)
          refuse(n, "object.__new__() takes exactly one argument (the type to instantiate)");
        extra += (extra.size() ? " + len(" : ", len(") + std::string(a->children[0]->str_val) + ")";
      }
      PyDAST *g = expression("__pyc_alloc_of__(__pyc_cls__" + extra + ")", n);
      PyDAST *gc = g->children[1];
      if (gc->children[0]->kind == PY_arglist) gc = gc->children[0];
      gc->children[0] = args[0];
      args[0]->parent = gc;
      for (PyDAST *c : g->children) out.add(c);
    }
    for (int k = i + 2; k < n->children.n; k++) out.add(n->children[k]);
    n->children.clear();
    for (PyDAST *c : out) n->add(c);
  }

  void rewrite_calls(PyDAST *n, ClassDecl *in) {
    if (n->kind == PY_classdef)
      for (ClassDecl &c : s.classes)
        if (c.def == n) in = &c;
    for (PyDAST *c : n->children) rewrite_calls(c, in);
    if (n->kind == PY_power)
      for (int i = 1; i + 1 < n->children.n; i++)
        if (is_new_call(n, i)) {
          rewrite_call(n, i, in);
          break;
        }
  }

  static PyDAST *params(PyDAST *def) {
    return def->children.n > 1 && def->children[1]->kind == PY_parameters && def->children[1]->children.n
               ? def->children[1]->children[0]
               : nullptr;
  }

  static bool same(PyDAST *a, PyDAST *b) {
    if (a->kind != b->kind || a->op != b->op || a->children.n != b->children.n ||
        strcmp(a->str_val ? a->str_val : "", b->str_val ? b->str_val : ""))
      return false;
    for (int i = 0; i < a->children.n; i++)
      if (!same(a->children[i], b->children[i])) return false;
    return true;
  }

  static bool constant(PyDAST *n) {
    if (n->kind == PY_unaryop && n->children.n == 1) return constant(n->children[0]);
    // A dataclass keeps a field's default in a global of its own.
    return n->kind == PY_number || n->kind == PY_string || is_name(n, "None") || is_name(n, "True") ||
           is_name(n, "False") || (n->kind == PY_name && n->str_val && !strncmp(n->str_val, "__pyc_", 6));
  }

  static bool constant_defaults(PyDAST *p) {
    for (PyDAST *c : p->children)
      if (c->kind == PY_arg_default && !constant(c->children.last())) return false;
    return true;
  }

  static bool same_params(PyDAST *a, PyDAST *b) {
    if (a->children.n != b->children.n) return false;
    for (int i = 1; i < a->children.n; i++)
      if (!same(a->children[i], b->children[i])) return false;
    return true;
  }

  // `__new__(cls, *args, **kw)` that never reads them: any call fits.
  static bool ignores_arguments(PyDAST *def) {
    PyDAST *p = params(def);
    if (!p || p->children.n < 2) return false;
    for (int i = 1; i < p->children.n; i++) {
      PyDAST *c = p->children[i];
      if ((c->kind != PY_star_arg && c->kind != PY_dstar_arg) || !c->children.n) return false;
      if (mentions_name(def->children.last(), c->children[0]->str_val)) return false;
    }
    return true;
  }

  static std::string forwarded(PyDAST *p) {
    std::string r;
    bool kwonly = false;
    for (int i = 1; i < p->children.n; i++) {
      PyDAST *c = p->children[i];
      std::string name = c->kind == PY_name ? c->str_val : c->children.n ? c->children[0]->str_val : "";
      if (c->kind == PY_star_arg) {
        kwonly = true;
        if (name.size()) r += ", *" + name;
      } else if (c->kind == PY_dstar_arg)
        r += ", **" + name;
      else
        r += kwonly ? ", " + name + "=" + name : ", " + name;
    }
    return r;
  }

  void check(ClassDecl *c) {
    if (PyDAST *b = opaque_base(c))
      refuse(c->def, std::string("class ") + c->name + " has a `__new__` and derives from " +
                         (b->kind == PY_name || trailing_attr(b) ? dotted_text(b) : "an expression") +
                         ", which is not supported");
    if (replaced_call(c)) refuse(c->def, std::string("class ") + c->name + ": a `__new__` here is not supported");
    for (ClassDecl *k : mro(c))
      for (PyDAST *st : k->body->children)
        if (st->kind == PY_assign)
          for (int i = 0; i < st->children.n - 1; i++)
            if (is_name(st->children[i], "__new__") || is_name(st->children[i], "__init__"))
              refuse(st, "a class with a `__new__` and an assigned constructor is not supported");
  }

  void add_wrappers(ClassDecl *c, std::map<ClassDecl *, bool> &made) {
    std::string k = c->name, src = "class __pyc_new__:\n";
    src += "  @__pyc_metamethod__\n  def __pyc_alloc__(cls, extra=0):\n"
           "    if extra:\n      raise TypeError(\"object.__new__() takes exactly one argument (the type to "
           "instantiate)\")\n    return __pyc_new_instance__(" + k + ")\n";
    ClassDecl *n = made[c] ? definer(c, "__pyc_unew__") : nullptr;
    PyDAST *sig = nullptr;
    if (n) {
      PyDAST *nd = def_in(n, "__pyc_unew__");
      Vec<PyDAST *> rel;
      bool none = ignores_arguments(nd), init = false;
      if (!none) rel.add(nd);
      for (ClassDecl &d : s.classes) {
        bool below = false;
        for (ClassDecl *m : mro(&d)) below = below || m == c;
        ClassDecl *i = below ? definer(&d, "__init__") : nullptr;
        if (!i) continue;
        init = true;
        PyDAST *id = def_in(i, "__init__");
        if (!rel.in(id)) rel.add(id);
      }
      bool named = true;
      for (PyDAST *r : rel) {
        PyDAST *p = params(r);
        named = named && p && p->children.n && constant_defaults(p) && same_params(p, params(rel[0]));
      }
      if (named && rel.n) sig = params(rel[0]);
      std::string fwd = named ? (sig ? forwarded(sig) : "") : ", *__pyc_a__", bare = fwd.size() ? fwd.substr(2) : "";
      std::string head = named ? ")" : ", *__pyc_a__)";
      bool own_init = definer(c, "__init__");
      src += "  @__pyc_metamethod__\n  def __call__(__pyc_c__" + head + ":\n    __pyc_o__ = " + k +
             ".__pyc_unew__(__pyc_c__" + (none ? "" : fwd) + ")\n";
      if (init) src += "    if isinstance(__pyc_o__, " + k + "):\n      __pyc_o__.__pyc_init__(" + bare + ")\n";
      src += "    return __pyc_o__\n";
      src += "  def __pyc_init__(__pyc_s__" + head + ":\n    " +
             (own_init ? "__pyc_s__.__init__(" + bare + ")" : std::string("pass")) + "\n";
    }
    PyDAST *g = dparse_python_buf_to_ast("<new>", src.c_str(), (int)src.size());
    if (!g || !g->children.n) fail("internal error: __new__ lowering failed to parse");
    for (PyDAST *m : g->children[0]->children.last()->children) {
      PyDAST *d = m->kind == PY_decorated ? m->children.last() : m;
      if (sig && strcmp(d->children[0]->str_val, "__pyc_alloc__"))
        for (int i = 1; i < sig->children.n; i++) params(d)->add(copy_pyast(sig->children[i]));
      relocate(m, c->body->filename, c->def->line);
      c->body->add(m);
    }
  }

  void run(Vec<PyDAST *> &roots) {
    for (PyDAST *r : roots) s.classes_in(r, true);
    for (PyDAST *r : roots) find_uses(r);
    for (ClassDecl &c : s.classes) any_def = any_def || def_in(&c, "__new__");
    if (!any_def && !any_call) return;
    std::map<ClassDecl *, bool> made;  // has a `__new__`
    for (ClassDecl &c : s.classes) {
      made[&c] = definer(&c, "__new__");
      if (!made[&c]) continue;
      for (ClassDecl &d : s.classes)
        if (&d != &c && !strcmp(d.name, c.name))
          refuse(c.def, std::string("class ") + c.name + " has a `__new__` and shares its name with another class, which is not supported");
      check(&c);
    }
    std::set<ClassDecl *> allocates;
    for (ClassDecl &c : s.classes)
      if (made[&c] || (!opaque_base(&c) && !replaced_call(&c))) allocates.insert(&c);
    for (PyDAST *r : roots) rewrite_calls(r, nullptr);
    for (ClassDecl &c : s.classes)
      for (int i = 0; i < c.body->children.n; i++) {
        PyDAST *st = c.body->children[i], *d = st->kind == PY_decorated ? st->children.last() : st;
        if (d->kind != PY_funcdef || !is_name(d->children[0], "__new__")) continue;
        PyDAST *p = params(d);
        if (!p || !p->children.n || p->children[0]->kind != PY_name) refuse(d, "`__new__` without a class parameter is not supported");
        if (st != d) {
          PyDAST *dec = st->children[0];
          if (dec->kind == PY_suite && dec->children.n == 1) dec = dec->children[0];
          char *dn = plain_decorator_name(dec);
          if (!dn || strcmp(dn, "staticmethod")) refuse(d, "a decorated `__new__` is not supported");
        } else {
          cchar *t = "class __pyc_new__:\n  @staticmethod\n  def f():\n    pass\n";
          PyDAST *w = dparse_python_buf_to_ast("<new>", t, (int)strlen(t))->children[0]->children.last()->children[0];
          relocate(w, d->filename, d->line);
          w->children[w->children.n - 1] = d;
          d->parent = w;
          c.body->children[i] = w;
          w->parent = c.body;
        }
        d->children[0]->str_val = "__pyc_unew__";
      }
    for (ClassDecl &c : s.classes)
      if (allocates.count(&c)) add_wrappers(&c, made);
  }
};

// issues/264: CPython's BaseException.__new__ keeps the arguments the class was
// called with, and `str(e)` and `repr(e)` show them unless BaseException.__init__
// replaced them. So an exception class whose own __init__ may not reach that one
// stores its parameters first:
//
//     class E(Exception):
//       def __init__(self, n):
//         self.__pyc_init_3_0__ = n
//         self.n = n
//       def __pyc_init_str__(self): return str(self.__pyc_init_3_0__)
//       def __pyc_init_repr__(self): return repr(self.__pyc_init_3_0__)
//
// The fields are the class's own: a subclass's __init__ that calls this one was
// called with other arguments. A parameter left to its default is shown too,
// which CPython does not do.
static void inject_exception_args(Vec<PyDAST *> &roots, PyDAST *builtin) {
  NewLowering user, lib;
  for (PyDAST *r : roots) user.s.classes_in(r, true);
  lib.s.classes_in(builtin, true);
  auto is_exception = [&](ClassDecl *c) {
    for (ClassDecl *k : user.mro(c))
      for (PyDAST *b : user.s.bases(*k))
        if (!user.find(b))
          if (ClassDecl *l = lib.find(b))
            for (ClassDecl *m : lib.mro(l))
              if (!strcmp(m->name, "BaseException")) return true;
    return false;
  };
  std::function<bool(PyDAST *)> calls_init = [&](PyDAST *n) {
    cchar *a = n->kind == PY_attribute && n->children.n ? n->children[0]->str_val : nullptr;
    if (a && !strcmp(a, "__init__")) return true;
    for (PyDAST *c : n->children)
      if (calls_init(c)) return true;
    return false;
  };
  int serial = 0;
  for (ClassDecl &c : user.s.classes) {
    PyDAST *init = NewLowering::def_in(&c, "__init__");
    if (!init || !is_exception(&c)) continue;
    // The base's __init__ it calls is a builtin exception's.
    if (calls_init(init->children.last()) && !user.definer(&c, "__init__", &c)) continue;
    PyDAST *p = NewLowering::params(init);
    if (!p || !p->children.n || p->children[0]->kind != PY_name || !p->children[0]->str_val) continue;
    std::string self = p->children[0]->str_val, store;
    std::vector<std::string> fields;
    for (int i = 1; i < p->children.n; i++) {
      PyDAST *a = p->children[i];
      if (a->kind == PY_star_arg || a->kind == PY_dstar_arg) break;
      while (a->kind != PY_name && a->children.n) a = a->children[0];  // `n: int = 3`
      if (a->kind != PY_name || !a->str_val) break;
      fields.push_back("__pyc_init_" + std::to_string(serial) + "_" + std::to_string(i - 1) + "__");
      store += "    " + self + "." + fields.back() + " = " + a->str_val + "\n";
    }
    serial++;
    if (!fields.size()) continue;
    std::string all;
    for (auto &f : fields) all += (all.size() ? " + \", \" + " : "") + ("repr(self." + f + ")");
    std::string one = "str(self." + fields[0] + ")";
    std::string gen = "  def __init__(" + self + "):\n" + store + "  def __pyc_init_repr__(self):\n    return " + all +
                      "\n  def __pyc_init_str__(self):\n    return " +
                      (fields.size() == 1 ? one : "\"(\" + " + all + " + \")\"") + "\n";
    std::string src = "class __pyc_exc_args__:\n" + gen;
    PyDAST *g = dparse_python_buf_to_ast("<exception>", src.c_str(), (int)src.size());
    if (!g || !g->children.n) fail("internal error: exception argument generation failed to parse");
    Vec<PyDAST *> made;
    for (PyDAST *m : g->children[0]->children.last()->children) made.add(m);
    PyDAST *body = init->children.last(), *stores = made[0]->children.last();
    relocate(stores, init->filename, init->line);
    if (body->kind != PY_suite) {  // `def __init__(self, n): self.n = n`
      stores->add(body);
      stores->parent = init;
      init->children[init->children.n - 1] = stores;
    } else {
      Vec<PyDAST *> rest;
      for (PyDAST *st : body->children) rest.add(st);
      body->children.clear();
      if (stores->kind == PY_suite)
        for (PyDAST *st : stores->children) body->add(st);
      else
        body->add(stores);
      for (PyDAST *st : rest) body->add(st);
    }
    for (int i = 1; i < made.n; i++) {
      relocate(made[i], init->filename, init->line);
      c.body->add(made[i]);
    }
  }
}

// `imported` is the pre-parsed ASTs of every module `mods` imports
// (prescan_imported_modules). import_file builds exactly these ASTs, so
// the getters renamed here are the ones build_syms later sees.
static void inject_property_accessors(Vec<PycModule *> &mods, Vec<PyDAST *> &imported) {
  for (int i = 1; i < mods.n; i++) {
    property_scan_roots.add(mods[i]->pymod);
  }
  for (PyDAST *a : imported) property_scan_roots.add(a);
  NewLowering().run(property_scan_roots);  // issues/256
  inject_exception_args(property_scan_roots, mods[0]->pymod);
  for (PyDAST *r : property_scan_roots) scan_properties(r);
  lower_class_attributes(property_scan_roots);
  if (!pyc_has_property_names()) return;
  for (PyDAST *r : property_scan_roots) hide_inherited_properties(r);
  // One throwaway class of default accessors per builtin class, parsed at
  // once; each builtin class takes its own copy's funcdefs.
  Vec<PyDAST *> targets;
  for (PyDAST *c : mods[0]->pymod->children)
    if (c->kind == PY_classdef && c->children.n) targets.add(c);
  char *buf = nullptr;
  size_t sz = 0;
  FILE *f = open_memstream(&buf, &sz);
  for (int k = 0; k < targets.n; k++) {
    fprintf(f, "class __pyc_prop_acc_%d__:\n", k);
    for (cchar *pname : pyc_property_names)
      fprintf(f, "  def __pyc_get_%s__(self):\n    return self.%s\n", pname, pname);
    for (cchar *pname : pyc_setter_names)
      fprintf(f, "  def __pyc_set_%s__(self, v):\n    self.%s = v\n", pname, pname);
    // `del o.attr` on a plain field has no effect a compiled program can
    // observe (emit_del_target), so the default deleter has none either.
    for (cchar *pname : pyc_deleter_names) fprintf(f, "  def __pyc_del_%s__(self):\n    pass\n", pname);
    // What `hasattr(o, NAME)` calls (emit_attr_test): an object's getter, and
    // nothing for a class, whose attribute NAME is the property itself.
    bool is_object = !strcmp(targets[k]->children[0]->str_val, "object");
    for (cchar *pname : real_property_names) {
      fprintf(f, "  def __pyc_try_%s__(self):\n    return self.__pyc_get_%s__()\n", pname, pname);
      if (is_object) fprintf(f, "  @__pyc_metamethod__\n  def __pyc_try_%s__(cls):\n    return None\n", pname);
    }
    if (is_object)  // a class value without accessors (issues/173)
      for (cchar *pname : class_attr_names)
        fprintf(f, "  @__pyc_metamethod__\n  def __pyc_get_%s__(cls):\n    return cls.%s\n", pname, pname);
  }
  fclose(f);
  PyDAST *gen = dparse_python_buf_to_ast("<property_accessors>", buf, (int)sz);
  free(buf);
  if (!gen) fail("internal error: property accessor generation failed to parse");
  int k = 0;
  for (PyDAST *gcls : gen->children) {
    if (gcls->kind != PY_classdef || k >= targets.n) continue;
    PyDAST *body = targets[k++]->children.last();
    // A default never replaces an accessor the class writes out itself (the
    // ctypes classes generated into the builtin module do).
    Vec<cchar *> own;
    for (PyDAST *m : body->children)
      if (m->kind == PY_funcdef && m->children.n && m->children[0]->str_val) own.add(m->children[0]->str_val);
    for (PyDAST *meth : gcls->children.last()->children)
      if (meth->kind == PY_decorated || (meth->kind == PY_funcdef && !name_in(own, meth->children[0]->str_val)))
        body->children.add(meth);
  }
}

// issues/228: NotImplemented. CPython's operators call the left operand's
// method and, when it returns NotImplemented, the right operand's reflected
// one, then raise TypeError (`==` and `!=` compare by identity instead).
//
// Only a program that mentions the name pays for that (pyc_uses_notimplemented):
// build_if1 follows each operator's call with a test of its result
// (emit_operator), which folds away wherever the analysis knows the method
// returns a value. The reflected call goes to a hook, `__pyc_r_<op>__`, that
// every type answers with NotImplemented, and that a class defining the
// reflected method overrides with a call of it, so "does it have one?" is
// ordinary dispatch. The hook also holds CPython's rule that arithmetic does
// not ask an operand of the SAME type twice.
static bool uses_notimplemented = false;
bool pyc_uses_notimplemented() { return uses_notimplemented; }

struct ReflectedOp {
  cchar *op, *method, *reflected;
  bool arithmetic;
};
static const ReflectedOp reflected_ops[] = {
    {"add", "__add__", "__radd__", true},          {"sub", "__sub__", "__rsub__", true},
    {"mul", "__mul__", "__rmul__", true},          {"truediv", "__truediv__", "__rtruediv__", true},
    {"floordiv", "__floordiv__", "__rfloordiv__", true}, {"mod", "__mod__", "__rmod__", true},
    {"pow", "__pow__", "__rpow__", true},          {"lshift", "__lshift__", "__rlshift__", true},
    {"rshift", "__rshift__", "__rrshift__", true}, {"and", "__and__", "__rand__", true},
    {"or", "__or__", "__ror__", true},             {"xor", "__xor__", "__rxor__", true},
    {"lt", "__lt__", "__gt__", false},             {"gt", "__gt__", "__lt__", false},
    {"le", "__le__", "__ge__", false},             {"ge", "__ge__", "__le__", false},
    {"eq", "__eq__", "__eq__", false},             {"ne", "__ne__", "__ne__", false},
};

static cchar *bound_name(PyDAST *stmt) {
  if (stmt->kind == PY_decorated && stmt->children.n >= 2) {  // a metamethod is not a member of the class
    PyDAST *d = stmt->children[0];
    if (d->kind == PY_suite && d->children.n) d = d->children[0];
    char *dn = plain_decorator_name(d);
    if (dn && !strcmp(dn, "__pyc_metamethod__")) return nullptr;
  }
  if (stmt->kind == PY_decorated) stmt = stmt->children.last();
  if (stmt->kind == PY_funcdef && stmt->children.n) return stmt->children[0]->str_val;
  if (stmt->kind == PY_assign && stmt->children.n >= 2 && stmt->children[0]->kind == PY_name)
    return stmt->children[0]->str_val;
  return nullptr;
}

static void collect_classes(PyDAST *n, Vec<PyDAST *> &out) {
  if (n->kind == PY_classdef && n->children.n >= 2 && n->children.last()->kind == PY_suite) out.add(n);
  for (PyDAST *c : n->children) collect_classes(c, out);
}

// issues/186: a class body that binds one name twice keeps the last binding.
// Every method def registers a dispatch candidate, so two defs of one name
// were an ambiguous call. Each earlier binding gets a private name of its
// own, and so do the class-level reads up to the next one: they run before
// it and mean the earlier value (`g = f` between two `def f`). Nothing is
// dropped, since a decorator or a default may have an effect. The property
// pass has run, so a property's getter and setter are different names here.
static void rename_class_level_reads(PyDAST *n, cchar *from, cchar *to) {
  switch (n->kind) {
    case PY_name:
      if (n->str_val && !strcmp(n->str_val, from)) n->str_val = to;
      return;
    case PY_attribute:
    case PY_lambda:
    case PY_classdef:  // a function's or another class's own scope
      return;
    case PY_funcdef:  // its defaults run here, its body does not
      rename_class_level_reads(n->children[1], from, to);
      return;
    case PY_varargslist:
      for (PyDAST *c : n->children)
        if (c->kind == PY_arg_default) rename_class_level_reads(c->children[1], from, to);
      return;
    case PY_keyword_arg:
      rename_class_level_reads(n->children[1], from, to);
      return;
    default:
      for (PyDAST *c : n->children) rename_class_level_reads(c, from, to);
  }
}

// A generated overload (a dataclass's, a NamedTuple's) is one of several on
// purpose: its formals carry dispatch specs.
static bool is_generated_overload(PyDAST *def) {
  if (def->children.n < 2 || !def->children[1]->children.n) return false;
  for (PyDAST *p : def->children[1]->children[0]->children)
    if (pyc_formal_dispatch(p)) return true;
  return false;
}

static void rename_shadowed_methods(PyDAST *body) {
  static int n_shadowed = 0;
  Vec<cchar *> names;
  for (PyDAST *st : body->children) {
    PyDAST *def = st->kind == PY_decorated ? st->children.last() : st;
    if (def->kind != PY_funcdef || is_generated_overload(def)) continue;
    if (cchar *nm = bound_name(st))
      if (!name_in(names, nm)) names.add(nm);
  }
  for (cchar *nm : names) {
    // The binding that stays: the last def, or a plain assignment after it,
    // `f = d(f)` too, which reads the def under its hidden name (issues/250).
    int last = -1, binds = 0;
    for (int i = 0; i < body->children.n; i++) {
      PyDAST *st = body->children[i];
      cchar *b = bound_name(st);
      if (!b || strcmp(b, nm)) continue;
      last = i;
      binds++;
    }
    if (binds < 2) continue;
    cchar *hidden = nullptr;
    for (int i = 0; i <= last; i++) {
      PyDAST *st = body->children[i];
      cchar *b = bound_name(st);
      bool binding = b && !strcmp(b, nm);
      if (hidden) {
        if (binding && st->kind == PY_assign)
          for (int k = 1; k < st->children.n; k++) rename_class_level_reads(st->children[k], nm, hidden);
        else
          rename_class_level_reads(st, nm, hidden);
      }
      if (!binding || i == last) continue;
      char buf[32];
      snprintf(buf, sizeof buf, "__pyc_shadowed_%d_", ++n_shadowed);
      hidden = dupstr((std::string(buf) + nm + "__").c_str());
      PyDAST *def = st->kind == PY_decorated ? st->children.last() : st;
      def->children[0]->str_val = hidden;
    }
  }
}

// issues/249: `g = f` in a class body, `f` a method or a module's function,
// and `g = lambda self: ...` define a method. As a class attribute holding a
// function, `g` answered a call only when no base class had a method `g`:
// dispatch finds a method first, so `__repr__ = __str__` was object's repr.
// The assignment becomes the def it amounts to, a copy of the function under
// the new name. A name no base can have a method of overrides nothing, and
// its method or lambda stays an attribute, which dispatch then finds; a
// decorated method or a module's function has to be a method either way.
static PyDAST *copy_pyast(PyDAST *n) {
  PyDAST *r = new PyDAST(*n);
  r->children.clear();
  for (PyDAST *c : n->children) r->add(copy_pyast(c));
  return r;
}

static PyDAST *new_name(PyDAST *at, cchar *name) {
  PyDAST *r = new PyDAST;
  r->kind = PY_name;
  r->filename = at->filename;
  r->line = at->line;
  r->col = at->col;
  r->str_val = name;
  return r;
}

// Both functions share the defaults, which run once, at the first def: one
// that is not a literal moves into a variable in front of it.
static void share_defaults(PyDAST *body, PyDAST *stmt, PyDAST *def) {
  static int n_defaults = 0;
  if (!def->children[1]->children.n) return;
  Vec<PyDAST *> before;
  for (PyDAST *p : def->children[1]->children[0]->children) {
    if (p->kind != PY_arg_default) continue;
    PyDAST *d = p->children[1];
    bool literal = d->kind == PY_number || d->kind == PY_string ||
                   (d->kind == PY_name && d->str_val && (!strcmp(d->str_val, "None") || !strcmp(d->str_val, "True") ||
                                                         !strcmp(d->str_val, "False")));
    if (literal || d->is_default_factory || d->is_call_site_default) continue;
    char buf[48];
    snprintf(buf, sizeof buf, "__pyc_default_%d__", ++n_defaults);
    cchar *name = dupstr(buf);
    PyDAST *asgn = new_name(d, nullptr);
    asgn->kind = PY_assign;
    asgn->add(new_name(d, name));
    asgn->children[0]->ctx = PY_STORE;
    asgn->add(d);
    before.add(asgn);
    p->children.v[1] = new_name(d, name);
    p->children[1]->parent = p;
  }
  if (!before.n) return;
  Vec<PyDAST *> all;
  all.move(body->children);
  for (PyDAST *st : all) {
    if (st == stmt)
      for (PyDAST *b : before) body->add(b);
    body->add(st);
  }
}

// Does anything store to an attribute `.name`? Then it is a field that may
// hold another function later.
static bool stores_attribute(PyDAST *n, cchar *name) {
  if (n->kind == PY_power && n->ctx == PY_STORE && n->children.last()->kind == PY_attribute &&
      n->children.last()->children.n && n->children.last()->children[0]->str_val &&
      !strcmp(n->children.last()->children[0]->str_val, name))
    return true;
  for (PyDAST *c : n->children)
    if (stores_attribute(c, name)) return true;
  return false;
}

// The one statement of `body` that binds `name`, when it is a def.
static PyDAST *only_def(PyDAST *body, cchar *name) {
  PyDAST *found = nullptr;
  for (PyDAST *st : body->children) {
    cchar *b = bound_name(st);
    if (!b || strcmp(b, name)) continue;
    if (found) return nullptr;
    found = st;
  }
  PyDAST *def = found && found->kind == PY_decorated ? found->children.last() : found;
  return def && def->kind == PY_funcdef && def->children.n >= 3 && !is_generated_overload(def) ? found : nullptr;
}

static bool only_marker_decorators(PyDAST *stmt) {
  if (stmt->kind != PY_decorated) return true;
  for (int i = 0; i < stmt->children.n - 1; i++) {
    PyDAST *c = stmt->children[i];
    Vec<PyDAST *> decs;
    if (c->kind == PY_suite) decs.copy(c->children);
    else decs.add(c);
    for (PyDAST *d : decs) {
      char *dn = plain_decorator_name(d);
      if (!dn || (strcmp(dn, "staticmethod") && strcmp(dn, "classmethod"))) return false;
    }
  }
  return true;
}

static void collect_method_names(PyDAST *cls, std::set<std::string> &out) {
  for (PyDAST *st : cls->children.last()->children)
    if (st->kind != PY_assign)
      if (cchar *b = bound_name(st)) out.insert(b);
}

// issues/250: an operator (`a + b`) calls its method by dispatch and reads no
// attribute, so a class whose `__add__` is a computed value needs a method
// there. An operator's method has a known signature: the value moves to a name
// of its own and the method calls it.
static PyDAST *operator_forwarder(PyDAST *st, cchar *name) {
  static const char *unary[] = {"__neg__", "__pos__", "__invert__", "__iter__", "__next__"};
  static const char *inplace[] = {"__iadd__", "__isub__", "__imul__", "__itruediv__", "__ifloordiv__", "__imod__",
                                  "__ipow__", "__ilshift__", "__irshift__", "__iand__", "__ior__", "__ixor__",
                                  "__matmul__", "__imatmul__"};
  int args = 0;
  for (cchar *x : unary) if (!strcmp(x, name)) args = 1;
  for (cchar *x : inplace) if (!strcmp(x, name)) args = 2;
  for (const ReflectedOp &r : reflected_ops) if (!strcmp(r.method, name)) args = 2;
  // A literal or a name is no computed function: `__eq__ = None`.
  PyDAST *v = st->children[1];
  if (v->kind != PY_power || v->children.last()->kind != PY_call) return nullptr;
  if (!strcmp(name, "__init__") || !strcmp(name, "__new__") || !strcmp(name, "__call__"))
    fail("%s:%d: error: '%s' is the result of a call, whose parameters pyc does not know; write it as a def "
         "(issues/252)", st->filename ? st->filename : "?", st->line, name);
  if (!args) return nullptr;
  std::string hidden = std::string("__pyc_value_") + (name + 2);
  std::string src = std::string("class __pyc_prop__:\n  def ") + name + (args == 2 ? "(self, other)" : "(self)") +
                    ":\n    return self." + hidden + (args == 2 ? "(other)\n" : "()\n");
  PyDAST *gen = dparse_python_buf_to_ast("<operator>", src.c_str(), (int)src.size());
  if (!gen || !gen->children.n) fail("internal error: operator forwarder failed to parse");
  PyDAST *cbody = gen->children[0]->children.last();
  PyDAST *fwd = cbody->kind == PY_funcdef ? cbody : cbody->children[0];
  relocate(fwd, st->filename, st->line);
  st->children[0]->str_val = dupstr(hidden.c_str());
  return fwd;
}

// `inherited`: the method names a base of this class may define.
static void lower_function_attributes(PyDAST *body, PyDAST *module, bool module_level, Vec<PyDAST *> &programs,
                                      const std::set<std::string> &inherited) {
  Vec<PyDAST *> stmts;
  stmts.copy(body->children);
  for (PyDAST *st : stmts) {
    if (st->kind != PY_assign || st->children.n != 2 || st->children[0]->kind != PY_name) continue;
    cchar *name = st->children[0]->str_val;
    PyDAST *v = st->children[1], *made = nullptr;
    // The library calls a special method by dispatch (`iter(x)`), but asks a
    // reflected one of its operand by name, which finds an attribute.
    bool special = strlen(name) > 4 && !strncmp(name, "__", 2) && !strcmp(name + strlen(name) - 2, "__");
    for (const ReflectedOp &r : reflected_ops)
      if (r.arithmetic && !strcmp(r.reflected, name)) special = false;
    bool overrides = special || inherited.count(name), stored = false;
    for (PyDAST *p : programs) stored = stored || stores_attribute(p, name);
    if (stored) continue;
    if (PyDAST *fwd = operator_forwarder(st, name)) {
      Vec<PyDAST *> all;
      all.move(body->children);
      for (PyDAST *x : all) {
        body->add(x);
        if (x == st) body->add(fwd);
      }
      continue;
    }
    if (v->kind == PY_lambda) {
      // `lambda: 1` cannot be called through an instance: not a method.
      if (!overrides || v->children.n < 2 || v->children[0]->kind != PY_varargslist || !v->children[0]->children.n) continue;
      made = new_name(st, nullptr);
      made->kind = PY_funcdef;
      made->add(new_name(st, name));
      PyDAST *params = new_name(v, nullptr);
      params->kind = PY_parameters;
      params->add(v->children[0]);
      made->add(params);
      PyDAST *ret = new_name(v, nullptr);
      ret->kind = PY_return_stmt;
      ret->add(v->children.last());
      PyDAST *suite = new_name(v, nullptr);
      suite->kind = PY_suite;
      suite->add(ret);
      made->add(suite);
    } else if (v->kind == PY_name && v->str_val && strcmp(v->str_val, name)) {
      PyDAST *home = body, *src = only_def(body, v->str_val);
      if (!src && module_level) {
        for (PyDAST *b : body->children)
          if (cchar *bn = bound_name(b))
            if (!strcmp(bn, v->str_val)) home = nullptr;
        if (home) src = only_def(home = module, v->str_val);
      }
      if (!src || !only_marker_decorators(src)) continue;
      if (!overrides && home == body && src->kind != PY_decorated) continue;
      PyDAST *def = src->kind == PY_decorated ? src->children.last() : src;
      share_defaults(home, src, def);
      made = copy_pyast(src);
      (made->kind == PY_decorated ? made->children.last() : made)->children[0]->str_val = name;
    }
    if (!made) continue;
    made->parent = body;
    body->children.v[body->children.index(st)] = made;
  }
}

// What a class body binds, made one method per name.
static void lower_class_bindings(Vec<PycModule *> &mods, Vec<PyDAST *> &imported) {
  Vec<PyDAST *> programs;
  for (int i = 1; i < mods.n; i++) programs.add(mods[i]->pymod);
  for (PyDAST *a : imported)
    if (!programs.in(a)) programs.add(a);
  // A class with no bases written out inherits from `object` (and the root
  // every builtin type shares) alone. Its other bases are not resolved yet:
  // take every class's methods for them.
  std::set<std::string> of_object, of_any;
  Vec<PyDAST *> all;
  collect_classes(mods[0]->pymod, all);
  for (PyDAST *c : all)
    if (!strcmp(c->children[0]->str_val, "object") || !strcmp(c->children[0]->str_val, "__pyc_any_type__"))
      collect_method_names(c, of_object);
  for (PyDAST *m : programs) collect_classes(m, all);
  for (PyDAST *c : all) collect_method_names(c, of_any);
  for (PyDAST *m : programs) {
    Vec<PyDAST *> classes;
    collect_classes(m, classes);
    for (PyDAST *c : classes) {
      rename_shadowed_methods(c->children.last());
      bool module_level = c->parent == m || (c->parent && c->parent->kind == PY_decorated && c->parent->parent == m);
      lower_function_attributes(c->children.last(), m, module_level, programs, c->children.n > 2 ? of_any : of_object);
    }
  }
}

// `...` parses as the name Ellipsis (python.g). Its object is added to the
// builtin module only for a program that names it (issues/207).
static void inject_ellipsis(Vec<PycModule *> &mods) {
  static const char text[] =
      "class ellipsis(object):\n"
      "  def __repr__(self):\n    return \"Ellipsis\"\n"
      "  def __str__(self):\n    return \"Ellipsis\"\n"
      "Ellipsis = ellipsis()\n";
  PyDAST *g = dparse_python_buf_to_ast("<Ellipsis>", text, (int)strlen(text)), *builtin = mods[0]->pymod;
  if (!g) fail("internal error: the definition of Ellipsis does not parse");
  for (PyDAST *c : g->children) builtin->add(c);
}

static void inject_notimplemented(Vec<PycModule *> &mods, Vec<PyDAST *> &imported) {
  Vec<PyDAST *> targets;
  for (int i = 1; i < mods.n; i++) collect_classes(mods[i]->pymod, targets);
  for (PyDAST *a : imported) collect_classes(a, targets);
  char *buf = nullptr;
  size_t sz = 0;
  FILE *f = open_memstream(&buf, &sz);
  // Copied into the builtin module.
  fputs("class __pyc_NotImplementedType__:\n"
        "  def __repr__(self):\n    return \"NotImplemented\"\n"
        "  def __str__(self):\n    return \"NotImplemented\"\n"
        "NotImplemented = __pyc_NotImplementedType__()\n"
        "def __pyc_unsupported_operands__(op, a, b):\n"
        "  if op == \"*\" and isinstance(b, (str, bytes, list, tuple)):\n"
        "    raise TypeError(\"can't multiply sequence by non-int of type '\" + type(a).__name__ + \"'\")\n"
        "  if op == \"*\" and isinstance(a, (str, bytes, list, tuple)):\n"
        "    raise TypeError(\"can't multiply sequence by non-int of type '\" + type(b).__name__ + \"'\")\n"
        "  if (op == \"+\" or op == \"+=\") and isinstance(a, bytes):\n"
        "    raise TypeError(\"can't concat \" + type(b).__name__ + \" to bytes\")\n"
        "  if (op == \"+\" or op == \"+=\") and isinstance(a, (str, list, tuple)):\n"
        "    n = type(a).__name__\n"
        "    raise TypeError(\"can only concatenate \" + n + ' (not \"' + type(b).__name__ + '\") to ' + n)\n"
        "  raise TypeError(\"unsupported operand type(s) for \" + op + \": '\" + type(a).__name__ + \"' and '\" + "
        "type(b).__name__ + \"'\")\n"
        "def __pyc_unordered_operands__(op, a, b):\n"
        "  raise TypeError(\"'\" + op + \"' not supported between instances of '\" + type(a).__name__ + \"' and '\" + "
        "type(b).__name__ + \"'\")\n", f);
  // The default hooks, once for each root class, and object's operators.
  for (int k = 0; k < 2; k++) {
    fprintf(f, "class __pyc_ni_root_%d__:\n", k);
    for (const ReflectedOp &r : reflected_ops)
      fprintf(f, "  def __pyc_r_%s__(self, l):\n    return NotImplemented\n", r.op);
    if (k)
      for (const ReflectedOp &r : reflected_ops)
        if (strcmp(r.op, "eq") && strcmp(r.op, "ne"))
          fprintf(f, "  def %s(self, x):\n    return NotImplemented\n", r.method);
  }
  for (int k = 0; k < targets.n; k++) {
    std::set<std::string> own;
    for (PyDAST *stmt : targets[k]->children.last()->children)
      if (cchar *nm = bound_name(stmt)) own.insert(nm);
    fprintf(f, "class __pyc_ni_hooks_%d__:\n  pass\n", k);
    for (const ReflectedOp &r : reflected_ops) {
      if (!strcmp(r.op, "ne") && !own.count("__ne__") && own.count("__eq__")) {
        // object.__ne__ inverts __eq__, unless that is NotImplemented.
        fputs("  def __pyc_r_ne__(self, l):\n    r = self.__eq__(l)\n"
              "    if r is NotImplemented:\n      return NotImplemented\n    return not r\n", f);
        continue;
      }
      if (!own.count(r.reflected)) continue;
      fprintf(f, "  def __pyc_r_%s__(self, l):\n", r.op);
      if (r.arithmetic) fputs("    if type(l) is type(self):\n      return NotImplemented\n", f);
      fprintf(f, "    return self.%s(l)\n", r.reflected);
    }
  }
  fclose(f);
  PyDAST *gen = dparse_python_buf_to_ast("<notimplemented>", buf, (int)sz);
  free(buf);
  if (!gen) fail("internal error: NotImplemented support failed to parse");
  PyDAST *builtin = mods[0]->pymod;
  auto add_methods = [](PyDAST *from, PyDAST *to) {
    PyDAST *body = to->children.last();
    for (PyDAST *m : from->children.last()->children) {
      if (m->kind != PY_funcdef) continue;
      m->parent = body;
      bool replaced = false;
      for (int i = 0; i < body->children.n && !replaced; i++) {
        cchar *nm = body->children[i]->kind == PY_funcdef ? bound_name(body->children[i]) : nullptr;
        if (nm && !strcmp(nm, m->children[0]->str_val)) {
          body->children.v[i] = m;
          replaced = true;
        }
      }
      if (!replaced) body->children.add(m);
    }
  };
  auto builtin_class = [&](cchar *name) -> PyDAST * {
    for (PyDAST *c : builtin->children)
      if (c->kind == PY_classdef && c->children.n && !strcmp(c->children[0]->str_val, name)) return c;
    fail("internal error: no builtin class %s for NotImplemented's hooks", name);
    return nullptr;
  };
  Vec<PyDAST *> add;
  for (PyDAST *c : gen->children) {
    cchar *nm = c->kind == PY_classdef ? c->children[0]->str_val : "";
    int k;
    if (sscanf(nm, "__pyc_ni_root_%d__", &k) == 1)
      add_methods(c, builtin_class(k ? "object" : "__pyc_any_type__"));
    else if (sscanf(nm, "__pyc_ni_hooks_%d__", &k) == 1)
      add_methods(c, targets[k]);
    else
      add.add(c);
  }
  for (PyDAST *c : add) {
    c->parent = builtin;
    builtin->children.add(c);
  }
}

// A builtin type's operator given an instance of a user class hands over to
// the instance's reflected method: `"s" + v`, `1 - v`, `3 == v`. (`object` is
// the base of user classes only here; a number, str or container is none.)
//  - In a program that mentions NotImplemented it returns that, first of all,
//    and the operator itself goes on (emit_operator).
//  - In any other, nothing can decline, so it calls the reflected method
//    (issues/230), for the operators some class in the program reflects. Not
//    the orderings: `object`'s `__gt__` calls `__lt__` back, so for a class
//    with neither, which is refused now, the two would call each other for
//    ever.
// After inject_tuple_methods_over, for the methods it generates.
static std::set<std::string> class_defined_names(PyDAST *program) {
  std::set<std::string> names;
  Vec<PyDAST *> classes;
  collect_classes(program, classes);
  for (PyDAST *c : classes)
    for (PyDAST *stmt : c->children.last()->children)
      if (cchar *nm = bound_name(stmt)) names.insert(nm);
  return names;
}

static bool op_is_reflected(const ReflectedOp &r, const std::set<std::string> &defined) {
  if (!strcmp(r.op, "ne")) return defined.count("__ne__") || defined.count("__eq__");  // object.__ne__ asks __eq__
  return (r.arithmetic || !strcmp(r.op, "eq")) && defined.count(r.reflected);
}

static void builtin_operators_defer(PyDAST *builtin, Vec<PyDAST *> &programs) {
  std::set<std::string> defined;  // by some class in the program
  if (!uses_notimplemented)
    for (PyDAST *a : programs) defined.merge(class_defined_names(a));
  auto reflects = [&](const ReflectedOp &r) { return uses_notimplemented || op_is_reflected(r, defined); };
  static const char *const classes[] = {"int", "float", "bool", "str", "bytes", "list", "tuple", "dict", "set",
                                        "frozenset"};
  Vec<PyDAST *> bodies;
  std::string text;  // one `def` for each of `bodies`, its test to be moved there
  for (PyDAST *c : builtin->children) {
    if (c->kind != PY_classdef || !c->children.n || !c->children[0]->str_val) continue;
    bool wanted = false;
    for (const char *n : classes) wanted |= !strcmp(n, c->children[0]->str_val);
    if (!wanted) continue;
    for (PyDAST *m : c->children.last()->children) {
      cchar *nm = m->kind == PY_funcdef ? m->children[0]->str_val : nullptr;
      const ReflectedOp *op = nullptr;
      cchar *cls = c->children[0]->str_val;
      bool format = !strcmp(cls, "str") || !strcmp(cls, "bytes");
      bool value = format || !strcmp(cls, "int") || !strcmp(cls, "float") || !strcmp(cls, "bool") || !strcmp(cls, "tuple");
      for (const ReflectedOp &r : reflected_ops) {
        if (!nm || (format && !strcmp(r.op, "mod"))) continue;  // `fmt % obj` formats it
        // `lst += obj` extends with an iterable obj, so only a value type's
        // in-place method defers.
        if (!strcmp(r.method, nm) || (value && r.arithmetic && "__i" + std::string(r.method + 2) == nm)) op = &r;
      }
      if (op && !reflects(*op)) op = nullptr;
      PyDAST *body = op ? m->children.last() : nullptr;
      PyDAST *params = op && m->children.n >= 3 ? m->children[1] : nullptr;
      while (params && params->kind == PY_parameters) params = params->children.n ? params->children[0] : nullptr;
      if (!body || body->kind != PY_suite || !params || params->children.n < 2) continue;
      PyDAST *x = params->children[1];
      while (!x->str_val && x->children.n) x = x->children[0];
      if (!x->str_val) continue;
      text += std::string("def f(") + x->str_val + "):\n  if isinstance(" + x->str_val +
              ", object):\n    return " +
              (uses_notimplemented ? "NotImplemented" : std::string(x->str_val) + "." + op->reflected + "(self)") + "\n";
      bodies.add(body);
    }
  }
  if (!bodies.n) return;
  PyDAST *g = dparse_python_buf_to_ast("<reflected>", text.c_str(), (int)text.size());
  if (!g) fail("internal error: reflected operators failed to parse");
  int k = 0;
  for (PyDAST *d : g->children) {
    if (d->kind != PY_funcdef) continue;
    PyDAST *test = d->children.last();
    if (test->kind == PY_suite) test = test->children[0];
    PyDAST *body = bodies[k++];
    Vec<PyDAST *> stmts;
    stmts.add(test);
    for (PyDAST *s : body->children) stmts.add(s);
    body->children.clear();
    for (PyDAST *s : stmts) body->children.add(s);
    test->parent = body;
  }
  if (k != bodies.n) fail("internal error: reflected operators lost one");
}

// The REPL builds the builtin module ONCE, before any input exists, so it
// cannot carry the default accessors a property needs on every builtin
// class. An input with a class that inject_property_accessors would
// rewrite (a property, or a decorated method) is compiled by the
// whole-program path instead, builtin module included: slower, and the
// same answer as a file.
static bool class_wants_accessors(PyDAST *n) {
  if (n->kind == PY_classdef && n->children.n >= 2) {
    PyDAST *body = n->children.last();
    Vec<PyDAST *> stmts;
    if (body->kind == PY_suite)
      for (PyDAST *c : body->children) stmts.add(c);
    else
      stmts.add(body);
    cchar *pname, *fn[3];
    for (PyDAST *stmt : stmts) {
      if (property_call_args(stmt, pname, fn)) return true;
      if (stmt->kind != PY_decorated || stmt->children.last()->kind != PY_funcdef) continue;
      for (int k = 0; k < stmt->children.n - 1; k++) {
        Vec<PyDAST *> decs;
        if (stmt->children[k]->kind == PY_suite)
          for (PyDAST *c : stmt->children[k]->children) decs.add(c);
        else
          decs.add(stmt->children[k]);
        for (PyDAST *d : decs) {
          char *dn = plain_decorator_name(d);
          if (!dn || (strcmp(dn, "staticmethod") && strcmp(dn, "classmethod") && strcmp(dn, "__pyc_metamethod__")))
            return true;
        }
      }
    }
  }
  for (PyDAST *c : n->children)
    if (class_wants_accessors(c)) return true;
  return false;
}

static bool reflects_builtin_operand(PyDAST *program) {
  std::set<std::string> defined = class_defined_names(program);
  for (const ReflectedOp &r : reflected_ops)
    if (op_is_reflected(r, defined)) return true;
  return false;
}

static bool derives_from_container(PyDAST *n) {
  if (n->kind == PY_classdef)
    for (int i = 1; i < n->children.n - 1; i++)
      for (cchar *b : {"dict", "set", "frozenset"})
        if (mentions_name(n->children[i], b)) return true;  // inject_container_bases
  for (PyDAST *c : n->children)
    if (derives_from_container(c)) return true;
  return false;
}

// A store to an attribute of a class (issues/173), which needs accessors.
static bool stores_class_attribute(Vec<PycModule *> &mods, Vec<PyDAST *> &imported) {
  ClassAttrScan s;
  Vec<PyDAST *> roots;
  for (int i = 1; i < mods.n; i++) roots.add(mods[i]->pymod);
  for (PyDAST *a : imported) roots.add(a);
  for (PyDAST *r : roots) s.classes_in(r, true);
  for (PyDAST *r : roots) s.scan(r, nullptr);
  return s.by_name.size() || s.by_value.size();
}

bool pyc_needs_whole_program_frontend(Vec<PycModule *> &mods) {
  Vec<PyDAST *> imported;
  prescan_imported_modules(mods, *make_search_path(), imported);
  if (stores_class_attribute(mods, imported)) return true;
  for (int i = 1; i < mods.n; i++)
    if (class_wants_accessors(mods[i]->pymod) || mentions_name(mods[i]->pymod, "NotImplemented") ||
        mentions_name(mods[i]->pymod, "Ellipsis") || mentions_name(mods[i]->pymod, "__new__") || derives_from_container(mods[i]->pymod) ||
        reflects_builtin_operand(mods[i]->pymod))
      return true;
  for (PyDAST *a : imported)
    if (class_wants_accessors(a) || mentions_name(a, "NotImplemented") || mentions_name(a, "Ellipsis") ||
        mentions_name(a, "__new__") ||
        reflects_builtin_operand(a))
      return true;
  return false;
}

// ---- subclasses of dict, set and frozenset (issues/242)

static void tree_leaves(PyDAST *n, Vec<PyDAST *> &out) {
  if (!n->children.n) out.add(n);
  for (PyDAST *c : n->children) tree_leaves(c, out);
}

// Is `stmt` the call `super().__init__()` or `BASE.__init__(self)`: the
// base's constructor, given nothing?
static bool is_bare_base_init(PyDAST *stmt, const std::set<std::string> &bases) {
  Vec<PyDAST *> l;
  tree_leaves(stmt, l);
  auto is = [&](int i, cchar *s) { return l[i]->str_val && !strcmp(l[i]->str_val, s); };
  if (l.n == 4) return is(0, "super") && l[1]->kind == PY_call && is(2, "__init__") && l[3]->kind == PY_call;
  return l.n == 3 && l[0]->str_val && bases.count(l[0]->str_val) && is(1, "__init__") && l[2]->str_val;
}

static int count_name(PyDAST *n, cchar *name) {
  int r = n->str_val && !strcmp(n->str_val, name);
  for (PyDAST *c : n->children) r += count_name(c, name);
  return r;
}

// A class body that builds its instances by a constructor beginning with the
// bare base call needs nothing more of the base (pyc_lib/collections).
static bool plain_base_init(PyDAST *cls, const std::set<std::string> &bases) {
  PyDAST *body = cls->children.last();
  if (body->kind != PY_suite) return false;
  for (PyDAST *m : body->children) {
    if (m->kind != PY_funcdef || !m->children[0]->str_val || strcmp(m->children[0]->str_val, "__init__")) continue;
    PyDAST *b = m->children.last(), *first = b->kind == PY_suite ? (b->children.n ? b->children[0] : nullptr) : b;
    return first && is_bare_base_init(first, bases) && count_name(body, "__init__") == 2;
  }
  return false;
}

// Does a call of one of `classes`, or of an `__init__`, pass a keyword?
static bool passes_keywords(PyDAST *n, const std::set<std::string> &classes) {
  if (n->kind == PY_power) {
    bool named = false;
    for (PyDAST *c : n->children) {
      if (c->kind == PY_call && named && c->children.n)
        for (PyDAST *a : c->children[0]->children)
          if (a->kind == PY_keyword_arg || a->kind == PY_dstar_arg) return true;
      if (c->kind == PY_call) continue;
      Vec<PyDAST *> l;
      tree_leaves(c, l);
      for (PyDAST *x : l) named |= x->str_val && (classes.count(x->str_val) || !strcmp(x->str_val, "__init__"));
    }
  }
  for (PyDAST *c : n->children)
    if (passes_keywords(c, classes)) return true;
  return false;
}

static void all_classdefs(PyDAST *n, Vec<PyDAST *> &out) {
  if (n->kind == PY_classdef && n->children.n >= 2) out.add(n);
  for (PyDAST *c : n->children) all_classdefs(c, out);
}

// What dict, set and frozenset need for the program's subclasses of them, and
// only for a program that has one:
//  - storage made by `__new__`, before any __init__, as CPython's is
//    (`__pyc_storage__`, which gen_class_pyda's wrapper calls): a subclass's
//    own __init__ need not call the base's;
//  - `__init__(self, xs)`. A call naming `dict` or `set` itself is lowered in
//    build_builtin_call_pyda, which a subclass's constructor and
//    `super().__init__(xs)` do not reach. It fills a plain one and takes its
//    storage: CPython's does not go through a subclass's __setitem__ or add;
//  - set's and frozenset's text with the class's name, `S({1})`.
// The class names are matched only to decide whether to add these: adding
// them to a program that does not need them is harmless.
static void inject_container_bases(Vec<PycModule *> &mods, Vec<PyDAST *> &programs) {
  Vec<PyDAST *> classes;
  for (PyDAST *a : programs) all_classdefs(a, classes);
  static const struct { cchar *cls; bool storage; } kinds[] = {{"dict", true}, {"set", true}, {"frozenset", false}};
  for (auto &k : kinds) {
    std::set<std::string> derived = {k.cls};
    bool any = false, wanted = false;
    for (bool again = true; again;) {
      again = false;
      for (PyDAST *c : classes) {
        if (!c->children[0]->str_val) continue;
        for (int i = 1; i < c->children.n - 1; i++) {
          Vec<PyDAST *> l;
          tree_leaves(c->children[i], l);
          for (PyDAST *b : l)
            if (b->str_val && derived.count(b->str_val)) {
              any = true;
              again |= derived.insert(c->children[0]->str_val).second;
              // One with no __init__ of its own takes its base's: the
              // builtin's only when that is the base named.
              bool own = false;
              if (c->children.last()->kind == PY_suite)
                for (PyDAST *m : c->children.last()->children)
                  own |= m->kind == PY_funcdef && m->children[0]->str_val && !strcmp(m->children[0]->str_val, "__init__");
              if (own ? !plain_base_init(c, derived) : !strcmp(b->str_val, k.cls)) wanted = true;
            }
        }
      }
    }
    if (!any) continue;
    PyDAST *body = nullptr;
    for (PyDAST *c : mods[0]->pymod->children)
      if (c->kind == PY_classdef && c->children[0]->str_val && !strcmp(c->children[0]->str_val, k.cls)) body = c->children.last();
    assert(body);
    std::string src;
    std::string cls = k.cls;
    auto rename = [&](cchar *from, cchar *to) {
      for (PyDAST *m : body->children)
        if (m->kind == PY_funcdef && !strcmp(m->children[0]->str_val, from)) {
          m->children[0]->str_val = dupstr(to);
          return;
        }
      fail("internal error: the builtin class %s has no %s", k.cls, from);
    };
    if (wanted && k.storage) {
      rename("__init__", "__pyc_storage__");
      if (cls == "dict") {
        // The constructor that takes keywords is for a program that passes some:
        // its str keys would be every such dict's.
        bool kw = false;
        for (PyDAST *a : programs) kw |= passes_keywords(a, derived);
        std::string take = kw ? "    d.update(kwds)\n" : "";
        take += "    if self._len:\n"
                "      e = dict(self)\n      e.update(d)\n      d = e\n"
                "    self._keys = d._keys\n    self._vals = d._vals\n    self._len = d._len\n"
                "    self._index = d._index\n    self._mask = d._mask\n";
        if (!kw) src += "  def __init__(self):\n    pass\n";
        // CPython's source is positional-only: `D(xs=1)` is a key.
        src += std::string("  def __init__(self, __pyc_xs") + (kw ? "=(), **kwds" : "") + "):\n    d = dict(__pyc_xs)\n" + take;
      } else
        src += "  def __init__(self):\n    self.__pyc_storage__()\n"  // set's empties it
               "  def __init__(self, xs):\n"
               "    s = set(xs)\n"
               "    self._items = s._items\n    self._len = s._len\n"
               "    self._index = s._index\n    self._mask = s._mask\n";
    }
    rename("__pyc_type_name__", "__pyc_plain_type_name__");
    src += "  def __pyc_type_name__(self):\n"
           "    if type(self) is " + cls + ":\n      return \"" + cls + "\"\n    return type(self).__name__\n";
    if (cls != "dict") {
      rename("__str__", "__pyc_plain_repr__");
      src += "  def __repr__(self):\n"
             "    s = self.__pyc_plain_repr__()\n"
             "    if type(self) is " + cls + ":\n      return s\n"
             "    n = type(self).__name__\n"
             "    if self._len == 0:\n      return n + \"()\"\n" +
             (cls == "set" ? "    return n + \"(\" + s + \")\"\n" : "    return n + s[9:]\n") +
             "  def __str__(self):\n    return self.__repr__()\n";
    }
    src = "class __pyc_container_base__:\n" + src;
    PyDAST *g = dparse_python_buf_to_ast("<container_base>", src.c_str(), (int)src.size());
    if (!g) fail("internal error: the additions to %s do not parse", k.cls);
    for (PyDAST *c : g->children)
      if (c->kind == PY_classdef)
        for (PyDAST *m : c->children.last()->children)
          if (m->kind == PY_funcdef) body->children.add(m);
  }
}

// issues/241: `xs[s]`, `xs[s] = ys` and `del xs[s]` with a `slice` object, for
// the builtin sequences: a second version of each method, whose key is a
// `slice`, chosen by dispatch. Not a test inside the ordinary ones: a folded
// `isinstance(key, slice)` still kept `list.__getitem__` from being inlined at
// every index (linalg: 0 emitted copies to 53). Only for a program that names
// `slice` or defines an indexing method, which could forward one: an overload
// costs analysis time where it is never called.
static void inject_slice_key_methods(Vec<PycModule *> &mods, Vec<PyDAST *> &programs, bool always) {
  bool wanted = always;
  for (PyDAST *a : programs)
    for (cchar *name : {"slice", "__getitem__", "__setitem__", "__delitem__"}) wanted = wanted || mentions_name(a, name);
  if (!wanted) return;
  static const struct { cchar *cls, *src; } kMethods[] = {
      {"str", "g"}, {"bytes", "g"}, {"tuple", "g"}, {"list", "gsd"}, {"bytearray", "gs"}};
  for (auto &m : kMethods) {
    std::string src = "class __pyc_slice_key__:\n";
    for (cchar *p = m.src; *p; p++)
      src += *p == 'g'   ? "  def __getitem__(self, key):\n    return key.__pyc_get__(self)\n"
             : *p == 's' ? "  def __setitem__(self, key, value):\n    return key.__pyc_set__(self, value)\n"
                         : "  def __delitem__(self, key):\n    return key.__pyc_del__(self)\n";
    PyDAST *gen = dparse_python_buf_to_ast("<slice_key>", src.c_str(), (int)src.size());
    assert(gen);
    PyDAST *body = nullptr;
    for (PyDAST *c : mods[0]->pymod->children) {
      if (c->kind == PY_decorated && c->children.n) c = c->children.last();  // bytearray
      if (c->kind == PY_classdef && c->children.n && c->children[0]->str_val && !strcmp(c->children[0]->str_val, m.cls))
        body = c->children.last();
    }
    assert(body);
    for (PyDAST *c : gen->children) {
      if (c->kind != PY_classdef) continue;
      for (PyDAST *meth : c->children.last()->children) {
        if (meth->kind != PY_funcdef) continue;
        formal_dispatch.put(meth->children[1]->children[0]->children[1], new PycFormalDispatch{-1, false, true});
        body->children.add(meth);
      }
    }
  }
}

void inject_tuple_methods(Vec<PycModule *> &mods, int min_arity) {
  Vec<PyDAST *> asts;
  for (PycModule *m : mods) asts.add(m->pymod);
  prescan_imported_modules(mods, *make_search_path(), asts);
  inject_tuple_methods_over(mods, asts, min_arity);
  inject_slice_key_methods(mods, asts, true);
}

int ast_to_if1(Vec<PycModule *> &mods) {
  // Both injections shape the builtin module from the WHOLE program, so
  // both need the imported modules, which build_syms only loads later.
  // Pre-scanned once: import_file reuses these ASTs.
  Vec<PyDAST *> imported;
  prescan_imported_modules(mods, *make_search_path(), imported);
  uses_notimplemented = false;
  for (int i = 1; i < mods.n; i++) uses_notimplemented |= mentions_name(mods[i]->pymod, "NotImplemented");
  for (PyDAST *a : imported) uses_notimplemented |= mentions_name(a, "NotImplemented");
  lower_ctypes(mods, imported);  // issues/188: before the property scan, which reads the classes it generates
  lower_typing_and_dataclasses(mods, imported);  // issues/195: also before it (a frozen field's setter)
  {
    // The lowering can add an import (issues/216): parse what it reaches.
    Vec<PyDAST *> added;
    prescan_added_imports(mods, imported, *make_search_path(), added);
    for (PyDAST *a : added) imported.add(a);
  }
  inject_property_accessors(mods, imported);  // issues/171 #13: @property getters
  lower_class_bindings(mods, imported);  // issues/186, issues/249
  if (uses_notimplemented) inject_notimplemented(mods, imported);  // issues/228
  {
    bool named = false;
    for (int i = 1; i < mods.n; i++) named |= mentions_name(mods[i]->pymod, "Ellipsis");
    for (PyDAST *a : imported) named |= mentions_name(a, "Ellipsis");
    if (named) inject_ellipsis(mods);
  }
  Vec<PyDAST *> asts;
  for (PycModule *m : mods) asts.add(m->pymod);
  for (PyDAST *a : imported) asts.add(a);
  inject_tuple_methods_over(mods, asts, 0);  // issue 069: program-sized tuple __eq__/__lt__
  {
    Vec<PyDAST *> programs;
    for (int i = 1; i < mods.n; i++) programs.add(mods[i]->pymod);
    for (PyDAST *a : imported) programs.add(a);
    inject_slice_key_methods(mods, programs, false);  // issues/241
    inject_container_bases(mods, programs);           // issues/242
    builtin_operators_defer(mods[0]->pymod, programs);  // issues/228, issues/230
  }
  // For the non-REPL path: build baseline for mods[0] (builtin), then extend.
  // The builtin_mods Vec is local; ctx->modules is updated to &mods by extend.
  Vec<PycModule *> builtin_mods;
  builtin_mods.add(mods[0]);
  BaselineIF1State bl = ast_to_if1_baseline(builtin_mods);
  return ast_to_if1_extend(mods, bl);
}
