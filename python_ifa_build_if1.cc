// SPDX-License-Identifier: BSD-3-Clause
#include <string>
#include "python_ifa_int.h"
#include "python_parse.h"
#include <cerrno>
#include <functional>

// ifa/issues/104: unify `list` and `tuple` in the analysis, leaving the
// representation choice to clone.cc's per-CreationSet tuple_able. pyc
// already enforces neither of the semantic distinctions between them --
// `t[0] = 99` on a tuple and a list used as a dict key both work, where
// CPython raises TypeError -- so the split buys nothing at the type
// level while forcing every `{list, tuple}` union into polymorphic
// dispatch. Measured: 19%/14%/10% of split partitions on
// plcfrs/rdb/sudoku5 hold both.
// issues/196: `__name__ == "__main__"` (and `!=`, either operand order) on a
// module's `__name__` that nothing stores to is a comparison of two values
// CPython fixes before the module runs: the module's own name, or
// "__main__" for the program. Fold it here to True or False. Without this
// the guard reaches the analysis as an unfolded str comparison (str.__eq__
// is a C call in one shared contour), so an imported module's main path is
// analysed and compiled though CPython never runs it. A workaround for
// ifa/224 (constant str equality is never folded); delete it when that
// lands. Returns the folded constant, or null when not this shape.
static Sym *fold_module_name_compare(PyDAST *n, int op, PycAST *lv, PycAST *rv, PycCompiler &ctx) {
  if (op != PY_CMP_EQ && op != PY_CMP_NE) return nullptr;
  if (!ctx.modules) return nullptr;
  auto module_of = [&](PyDAST *d, PycAST *a) -> PycModule * {
    if (!d || d->kind != PY_name || !a || !a->sym) return nullptr;
    for (int i = 0; i < ctx.modules->n; i++) {
      PycModule *m = ctx.modules->v[i];
      if (m && m->name_sym && m->name_sym->sym == a->sym) return ctx.stored_module_names.set_in(a->sym) ? nullptr : m;
    }
    return nullptr;
  };
  auto str_literal = [](PycAST *a) -> Sym * {
    return a && a->rval && a->rval->is_constant && a->rval->type == sym_string ? a->rval : nullptr;
  };
  PycModule *m = module_of(n->children[0], lv);
  Sym *lit = m ? str_literal(rv) : nullptr;
  if (!m) {
    m = module_of(n->children[2], rv);
    lit = m ? str_literal(lv) : nullptr;
  }
  if (!m || !lit) return nullptr;
  // build_module_attributes_if1 stores exactly this constant (interned, so
  // equal strings are the same Sym).
  Sym *value = make_string(m == ctx.modules->v[1] ? "__main__" : m->name);
  bool eq = (value == lit);
  return (op == PY_CMP_EQ) == eq ? sym_true : sym_false;
}

static int unify_seq_enabled() {
  static int e = -1;
  if (e < 0) {
    const char *v = getenv("PYC_UNIFY_SEQ");
    e = v ? atoi(v) : 0;
  }
  return e;
}

static int build_if1_pyda(PyDAST *n, PycCompiler &ctx);
static void emit_assign_to_target(PyDAST *tgt, Sym *val, Code **code, PycAST *ast, PycCompiler &ctx);
static Label *exc_transfer_target(PycCompiler &ctx);
static Sym *exc_slot(PycCompiler &ctx);
static void goto_exc_target(Code **code, PycAST *ast, PycCompiler &ctx, Label *target);
static Sym *resolve_global_class(cchar *name, PycCompiler &ctx);
static void emit_exc_check(Code **code, PycAST *ast, PycCompiler &ctx, Sym *known_callee = nullptr);
static Sym *resolve_plain_callee(Sym *cur_val, PycCompiler &ctx);

// The check after `x[k]`, `x[k] = v`. Library code has none (issues/272): it
// indexes its own lists in range, in the inner loops of sort and dict, where
// the check costs up to 40% of the run time.
static void emit_subscript_check(Code **code, PycAST *ast, PycCompiler &ctx) {
  if (!ctx.is_builtin()) emit_exc_check(code, ast, ctx);
}

// issues/219: an attribute read. A read of a name some user class may
// leave unset (pyc_unset_check_name, python_ifa_unset.cc) carries the
// raiser `__pyc_attribute_error__` as a trailing operand (prim_period_checked)
// and is followed by an exception check: the analysis applies the raiser
// only for a receiver whose class does not set the field at construction,
// and otherwise the read is a plain one and the check folds away. Library
// code is not checked: its classes are not analysed.
static Code *emit_member_read(Code **code, PycAST *ast, PycCompiler &ctx, Sym *obj, Sym *member, Sym *result) {
  if (!ctx.is_builtin() && member && member->name && pyc_unset_check_name(member->name)) {
    static Sym *raiser = nullptr;
    if (!raiser) {
      PycSymbol *r = make_PycSymbol(ctx, "__pyc_attribute_error__", PYC_USE);
      if (!r) fail("'__pyc_attribute_error__' not found (is __pyc__/08_exception.py loaded?)");
      raiser = r->sym;
    }
    char msg[256];
    snprintf(msg, sizeof(msg), "object has no attribute '%s'", member->name);
    Code *send = if1_send(if1, code, 6, 1, sym_operator, obj, sym_period, member, make_string(msg), raiser, result);
    send->ast = ast;
    send->partial = Partial_OK;
    emit_exc_check(code, ast, ctx);
    return send;
  }
  Code *send = if1_send(if1, code, 4, 1, sym_operator, obj, sym_period, member, result);
  send->ast = ast;
  send->partial = Partial_OK;
  return send;
}

// issues/262: `o.name` where o may be None:
//
//   if o is None: raise AttributeError("'NoneType' object has no attribute ...")
//
// It folds away where the analysis finds that o cannot be None. Where it is
// not emitted (a program that catches nothing), the backends' own check
// (nil_receiver_rval) reports the same message and ends the program.
static void emit_none_attribute_check(Code **code, PycAST *ast, PycCompiler &ctx, Sym *obj, cchar *name) {
  static Sym *raiser = nullptr;
  if (!raiser) {
    PycSymbol *r = make_PycSymbol(ctx, "__pyc_none_attribute_error__", PYC_USE);
    if (!r) fail("'__pyc_none_attribute_error__' not found (is __pyc__/08_exception.py loaded?)");
    raiser = r->sym;
  }
  Sym *cond = new_sym(ast);
  if1_send(if1, code, 4, 1, sym_primitive, make_symbol("isinstance"), obj, sym_nil_type, cond)->ast = ast;
  Code *then_code = 0;
  if1_send(if1, &then_code, 2, 1, raiser, make_string(name), new_sym(ast))->ast = ast;
  emit_exc_check(&then_code, ast, ctx);
  if1_if(if1, code, 0, cond, then_code, 0, 0, 0, 0, ast);
}

// issues/267: the check after a `__str__`, `__repr__` or `__format__` call the
// compiler makes itself. Only a program with such a method can raise there; the
// optimiser removes the check where the methods called cannot.
static void emit_text_check(Code **code, PycAST *ast, PycCompiler &ctx) {
  if (pyc_user_text_methods) emit_exc_check(code, ast, ctx);
}

// issues/272: the same after a truth test's `__pyc_to_bool__`, and after the
// store of a dict or set display, which hashes the key. Library code is built
// before the program is seen, so it always has the check.
static void emit_truth_check(Code **code, PycAST *ast, PycCompiler &ctx) {
  if (ctx.is_builtin() || pyc_user_truth_methods) emit_exc_check(code, ast, ctx);
}
static void emit_hash_check(Code **code, PycAST *ast, PycCompiler &ctx) {
  if (ctx.is_builtin() || pyc_user_hash_methods) emit_exc_check(code, ast, ctx);
}

static char *pyda_trim(const char *s) {
  if (!s) return nullptr;
  int len = strlen(s);
  while (len > 0 && isspace((unsigned char)s[len-1])) len--;
  char *r = (char *)GC_malloc(len + 1);
  memcpy(r, s, len);
  r[len] = 0;
  return r;
}

// issues/196: an imported module's top-level code runs once, on the first
// import that EXECUTES, as in CPython. It is the body of a function,
// `init_fn`, which every import site calls:
//
//   if init_flag: pass
//   else: init_flag = True; <module attributes>; <module code>
//
// It used to be spliced into the first import site BUILT. When that site
// was in a function body, the module ran only if the function did (and on
// every call of it), and a later top-level import of the same module
// emitted nothing, so its globals had no type: shedskin's `error.error()`
// does `from . import infer`, and `infer`, `utils`, `graph` and `log` were
// never initialized. The flag is set before the code runs, so a circular
// import finds the module partly initialized, as CPython's does; that is
// also why the function exists before its body is built.
static void build_one_module_if1(PycModule *m, PycCompiler &ctx) {
  PycAST *site = getAST((PyDAST *)ctx.node, ctx);
  Code **c = &site->code;
  if (!m->built_if1) {
    m->built_if1 = true;
    PycCompiler &mctx = *m->ctx;
    PycAST *mast = getAST(m->pymod, mctx);
    char ident[400], name[512];
    snprintf(ident, sizeof(ident), "%s", m->name ? m->name : "module");
    for (char *q = ident; *q; q++)
      if (!isalnum((unsigned char)*q)) *q = '_';
    snprintf(name, sizeof(name), "__pyc_init_%s__", ident);
    Sym *fn = new_sym(mast, cannonicalize_string(name), 1);
    fn->is_fun = 1;
    fn->cont = new_sym(mast);
    // A return variable holding None, as a function that falls off its end
    // has; `ret = sym_nil` itself (build_init's way) typed the C function
    // int64 and made it `return NULL`, a -Wnull-conversion warning.
    fn->ret = new_sym(mast);
    m->init_fn = fn;
    m->init_flag = new_global(mast, cannonicalize_string(dupstrs("__pyc_inited_", ident, "__")));
    ctx.module_init_flags.add(m->init_flag);
    // The builders below re-point ctx.node at the module's scope node
    // without restoring it; a second import in the same statement
    // (`import a, b`) would otherwise build into a's PycAST. And a
    // module's unhandled-exception label is per module: one the importer
    // has already allocated must not be placed in this module's code.
    void *saved_node = ctx.node;
    Label *saved_unhandled = mctx.module_unhandled;
    mctx.module_unhandled = nullptr;
    // issues/113: point ctx.mod at the module being built, the way
    // build_syms does. Imports INSIDE m are lowered during the build
    // below, and a relative one (`from .camera import Camera`) resolves
    // against the importing module's package.
    PycModule *saved_mod = mctx.mod;
    mctx.mod = m;
    Code *init = nullptr;
    if1_move(if1, &init, sym_true, m->init_flag, mast);
    build_module_attributes_if1(m, mctx, &init);
    build_if1_module_pyda(m->pymod, mctx, &init);
    mctx.mod = saved_mod;
    mctx.module_unhandled = saved_unhandled;
    ctx.node = saved_node;
    Code *body = nullptr;
    if1_if(if1, &body, nullptr, m->init_flag, nullptr, nullptr, init, nullptr, nullptr, mast);
    if1_move(if1, &body, sym_nil, fn->ret, mast);
    if1_send(if1, &body, 4, 0, sym_primitive, sym_reply, fn->cont, fn->ret)->ast = mast;
    if1_closure(if1, fn, body, 1, &fn);
  }
  Code *send = if1_send1(if1, c, site);
  if1_add_send_arg(if1, send, m->init_fn);
  if1_add_send_result(if1, send, new_sym(site));
}

static void build_import_if1(char *sym, char *as, char *from, PycCompiler &ctx) {
  // str_val from DParser non-terminal (dotted_name) may have trailing whitespace
  if (sym) sym = pyda_trim(sym);
  if (from) from = pyda_trim(from);
  char *mod = (char *)(from ? resolve_relative_module(from, ctx) : (cchar *)sym);
  if (!strcmp(mod, "pyc_compat")) return;
  PycModule *m = get_module(mod, ctx);
  // Mirror build_import_syms' dotted-import fallback: `import os.path`
  // with no `os.path.py` on the search path resolves to the `os`
  // module (see build_import_syms for the rationale).
  if (!m && !from) {
    char *dot = strchr(mod, '.');
    if (dot) {
      char *top = (char *)GC_malloc(dot - mod + 1);
      memcpy(top, mod, dot - mod);
      top[dot - mod] = 0;
      m = get_module(top, ctx);
    }
  }
  // build_import_syms only registers a module if it found <mod>.py on
  // the search path; a missing module (typically an unshimmed stdlib
  // module -- time/random/math/sys/copy/...) left `m` null and this
  // used to abort the whole compiler with assert(m). Importing a
  // module pyc doesn't provide is a user-facing condition, not an
  // internal invariant: emit a clean diagnostic instead of SIGABRT.
  if (!m) fail("error line %d, cannot find module '%s' (no '%s.py' on the search path; "
               "pyc does not yet provide this module)", ctx.lineno, mod, mod);
  // issues/113: `import a.b` needs every module in the chain -- `m` is
  // only the deepest one, and `a` (the package) holds the attribute
  // bindings that reach it. issues/196: and CPython initializes them
  // outermost first, for `from a.b import c` as well: `a`, then `a.b`.
  {
    char *buf = dupstr(mod);
    for (char *d = strchr(buf, '.'); d; d = strchr(d + 1, '.')) {
      char saved = *d;
      *d = 0;
      PycModule *pm = get_module(buf, ctx);
      if (pm && pm != m) build_one_module_if1(pm, ctx);
      *d = saved;
    }
  }
  build_one_module_if1(m, ctx);
  // issues/113: `from PKG import SUB` where SUB is a submodule binds a
  // marker for PKG.SUB (build_import_syms), and that module needs its
  // own IF1 built too -- `m` above is only the package.
  if (from && sym) {
    if (PycModule *sm = get_module(dupstrs(mod, ".", sym), ctx)) build_one_module_if1(sm, ctx);
  }
}

// ifa/issues/031 step 2: is this Sym a module-level *data*
// variable (a mutable global cell)? Reads of these are routed
// through a per-read local temp (see PY_name in build_if1_pyda)
// so each read site gets an EntrySet-contoured, SSU-renamable
// Var instead of the single shared GLOBAL_CONTOUR AVar.
// Excludes everything whose identity downstream passes match on:
// functions (call dispatch), classes/types (instantiation,
// isinstance), modules (attribute resolution), interned symbols,
// constants (True/False/literals), and builtin unique objects
// (None/nil, void, unknown -- `is_external`/`is_builtin`; codegen's
// constant-elision protocol assumes consumers reference these
// directly, so a load temp for them would be declared but never
// defined).
bool is_module_data_var(Sym *s) {
  return s && s->nesting_depth == 0 && s->name && !s->is_fun && !s->is_module && !s->is_symbol && !s->is_constant &&
         !s->constant && !s->type_kind && !s->is_meta_type && !s->is_external && !s->is_builtin;
}

static Code *find_send(Code *c) {
  if (c->kind == Code_SEND) return c;
  assert(c->kind == Code_SUB);
  for (int i = c->sub.n - 1; i >= 0; i--) {
    if (c->sub[i]->kind == Code_SUB) {
      Code *cc = find_send(c->sub[i]);
      if (cc) return cc;
    }
    if (c->sub[i]->kind == Code_SEND) return c->sub[i];
  }
  return 0;
}


// ---- PyDAST (pyda) build_if1 path ----

static Sym *map_pyop_to_operator(int op) {
  switch (op) {
    case PY_OP_ADD: return make_symbol("__add__");
    case PY_OP_SUB: return make_symbol("__sub__");
    case PY_OP_MUL: return make_symbol("__mul__");
    case PY_OP_DIV: return make_symbol("__truediv__");
    case PY_OP_MOD: return make_symbol("__mod__");
    case PY_OP_POW: return make_symbol("__pow__");
    case PY_OP_LSHIFT: return make_symbol("__lshift__");
    case PY_OP_RSHIFT: return make_symbol("__rshift__");
    case PY_OP_BITOR: return make_symbol("__or__");
    case PY_OP_BITXOR: return make_symbol("__xor__");
    case PY_OP_BITAND: return make_symbol("__and__");
    case PY_OP_FLOORDIV: return make_symbol("__floordiv__");
    default: assert(!"unhandled pyop"); return nullptr;
  }
}

static Sym *map_pyop_to_ioperator(int op) {
  switch (op) {
    case PY_OP_ADD: return make_symbol("__iadd__");
    case PY_OP_SUB: return make_symbol("__isub__");
    case PY_OP_MUL: return make_symbol("__imul__");
    case PY_OP_DIV: return make_symbol("__itruediv__");
    case PY_OP_MOD: return make_symbol("__imod__");
    case PY_OP_POW: return make_symbol("__ipow__");
    case PY_OP_LSHIFT: return make_symbol("__ilshift__");
    case PY_OP_RSHIFT: return make_symbol("__irshift__");
    case PY_OP_BITOR: return make_symbol("__ior__");
    case PY_OP_BITXOR: return make_symbol("__ixor__");
    case PY_OP_BITAND: return make_symbol("__iand__");
    case PY_OP_FLOORDIV: return make_symbol("__ifloordiv__");
    default: assert(!"unhandled pyop"); return nullptr;
  }
}

static Sym *map_pyop_to_unary(int op) {
  switch (op) {
    case PY_OP_UADD: return make_symbol("__pos__");
    case PY_OP_USUB: return make_symbol("__neg__");
    case PY_OP_INVERT: return make_symbol("__invert__");
    default: assert(!"unhandled pyop"); return nullptr;
  }
}

static Sym *map_pyop_to_cmp(int op) {
  switch (op) {
    case PY_CMP_EQ: return make_symbol("__eq__");
    case PY_CMP_NE: return make_symbol("__ne__");
    case PY_CMP_LT: return make_symbol("__lt__");
    case PY_CMP_LE: return make_symbol("__le__");
    case PY_CMP_GT: return make_symbol("__gt__");
    case PY_CMP_GE: return make_symbol("__ge__");
    case PY_CMP_IS: return make_symbol("__is__");
    case PY_CMP_IS_NOT: return make_symbol("__nis__");
    case PY_CMP_IN: return make_symbol("__contains__");
    case PY_CMP_NOT_IN: return make_symbol("__ncontains__");
    default: assert(!"unhandled cmpop"); return nullptr;
  }
}

// `__add__` -> `__pyc_r_add__`: the right operand's side of an operator
// (inject_notimplemented, python_ifa_main.cc).
static Sym *reflected_hook(cchar *method) {
  char buf[64];
  snprintf(buf, sizeof(buf), "__pyc_r_%s", method + 2);
  return make_symbol(cannonicalize_string(buf));
}

// `x ** y`: a PY_power whose last child is the exponent, not a trailer.
static bool has_power_operand(PyDAST *n) {
  if (n->kind != PY_power) return false;
  for (int i = 1; i < n->children.n; i++) {
    PyASTKind k = n->children[i]->kind;
    if (k != PY_call && k != PY_attribute && k != PY_subscript) return true;
  }
  return false;
}

void pyc_operator_method_names(PyDAST *n, Vec<cchar *> &out) {
  // issues/228: what emit_operator calls when a method returns NotImplemented.
  if (pyc_uses_notimplemented()) {
    Vec<cchar *> ops;
    if (n->kind == PY_binop) ops.add(map_pyop_to_operator(n->op)->name);
    if (has_power_operand(n)) ops.add(cannonicalize_string("__pow__"));
    if (n->kind == PY_augassign && n->children.n >= 3) ops.add(map_pyop_to_operator(n->children[1]->op)->name);
    if (n->kind == PY_compare)
      for (int i = 1; i + 1 < n->children.n; i += 2)
        if (n->children[i]->op <= PY_CMP_GE && n->children[i]->op != PY_CMP_IS) ops.add(map_pyop_to_cmp(n->children[i]->op)->name);
    for (cchar *m : ops) out.add(reflected_hook(m)->name);
    if (ops.n) {
      out.add(cannonicalize_string("__pyc_unsupported_operands__"));
      out.add(cannonicalize_string("__pyc_unordered_operands__"));
    }
  }
  switch (n->kind) {
    case PY_binop:
      out.add(map_pyop_to_operator(n->op)->name);
      break;
    case PY_unaryop:
      out.add(map_pyop_to_unary(n->op)->name);
      break;
    case PY_power:
      if (has_power_operand(n)) out.add(cannonicalize_string("__pow__"));
      break;
    case PY_augassign:
      if (n->children.n >= 3) {
        out.add(map_pyop_to_ioperator(n->children[1]->op)->name);
        out.add(map_pyop_to_operator(n->children[1]->op)->name);  // an int's __ifloordiv__ calls __floordiv__
      }
      break;
    // issues/175: an item or slice subscript sends one of these, which the
    // trailer's context decides only at build_if1; either can raise.
    case PY_subscript:
      out.add(cannonicalize_string("__getitem__"));
      out.add(cannonicalize_string("__setitem__"));
      out.add(cannonicalize_string("__pyc_getslice__"));
      out.add(cannonicalize_string("__pyc_setslice__"));
      break;
    case PY_compare:
      for (int i = 1; i + 1 < n->children.n; i += 2) {
        int op = n->children[i]->op;
        if (op == PY_CMP_IN || op == PY_CMP_NOT_IN) out.add(cannonicalize_string("__contains__"));
        else if (op != PY_CMP_IS && op != PY_CMP_IS_NOT) out.add(map_pyop_to_cmp(op)->name);
      }
      break;
    default:
      break;
  }
}

// `x in y` / `x not in y` are asymmetric: unlike every other comparison
// operator (where the left operand is always the dispatch receiver), `in`
// calls the *container's* (right operand's) __contains__ with the item
// (left operand) as the argument. There is no real `__ncontains__` dunder
// in Python (map_pyop_to_cmp's PY_CMP_NOT_IN mapping to that name is never
// actually reached — this helper intercepts both PY_CMP_IN/PY_CMP_NOT_IN
// before either comparison call site falls through to map_pyop_to_cmp);
// `not in` is `__contains__` followed by `__not__`, mirroring how `is not`
// is already lowered a few lines up.
static void emit_in_pyda(Code **code, PycAST *ast, Sym *item, Sym *container, int op, Sym *result, PycCompiler &ctx) {
  if (op == PY_CMP_IN) {
    call_method(code, ast, container, make_symbol("__contains__"), result, 1, item);
    emit_exc_check(code, ast, ctx);  // issues/272: an __eq__ or __contains__ can raise
  } else {
    Sym *tmp = new_sym(ast);
    call_method(code, ast, container, make_symbol("__contains__"), tmp, 1, item);
    emit_exc_check(code, ast, ctx);
    if1_send(if1, code, 2, 1, make_symbol("__not__"), tmp, result)->ast = ast;
  }
}

// A 0x/0X/0o/0O/0b/0B-prefixed literal is unconditionally an integer in
// Python -- there is no hex/octal/binary float or imaginary syntax --
// but its hex digits legitimately include 'e'/'E' anywhere (0xEFCDAB89
// starts WITH one), which the naive '.'/'e'/'E'/'j'/'J' float-vs-int
// scan every classifier below does would otherwise misread as a float
// exponent / imaginary marker. Merely skipping the 2-char prefix isn't
// enough (the rest of the digit string can still contain 'e'/'E'); the
// only correct fix is to short-circuit to "definitely int" for any such
// literal before scanning at all.
static bool has_int_literal_base_prefix(const char *s) {
  return s[0] == '0' && (s[1] == 'x' || s[1] == 'X' || s[1] == 'o' || s[1] == 'O' || s[1] == 'b' || s[1] == 'B');
}

// A numeric literal's text without its `_` digit separators (`1_000`,
// `0x_ff`, `1e1_0`); the grammar admits one between digits, as Python 3.
static char *strip_numeric_underscores(const char *s) {
  char *r = (char *)MALLOC(strlen(s) + 1), *o = r;
  for (; *s; s++)
    if (*s != '_') *o++ = *s;
  *o = 0;
  return r;
}

// The value of an integer literal's text. Both readers below used to
// handle only `0x` and a C-style leading-zero octal, so `0b111` and `0o17`
// fell through to base 10, stopped at the `b`/`o`, and were silently 0
// (othello2's `move & 0b111`).
//
// The magnitude is read as uint64 in every base, so a literal past int64
// is detectable: *range is 0 when it fits, 1 when it fits 64 bits but not
// int64 (the value returned is its two's-complement wrap), and 2 when it
// does not fit 64 bits at all. A decimal literal was read by strtoll,
// which SATURATES, so 99999999999999999999 was silently INT64_MAX while
// 0xFFFFFFFFFFFFFFFF was silently -1. `negated` is a literal under a
// folded unary minus, for which 2^63 is INT64_MIN and fits.
static int64 parse_int_literal(const char *text, int *range = nullptr, bool negated = false) {
  const char *s = strip_numeric_underscores(text);
  int base = 10;
  if (s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) base = 16, s += 2;
  else if (s[0] == '0' && (s[1] == 'o' || s[1] == 'O')) base = 8, s += 2;
  else if (s[0] == '0' && (s[1] == 'b' || s[1] == 'B')) base = 2, s += 2;
  else if (s[0] == '0' && s[1] >= '0' && s[1] <= '7') base = 8, s += 1;
  errno = 0;
  uint64 u = strtoull(s, nullptr, base);
  if (range) {
    uint64 limit = negated ? (uint64)INT64_MAX + 1 : (uint64)INT64_MAX;
    *range = errno == ERANGE ? 2 : u > limit ? 1 : 0;
  }
  return (int64)u;
}

// Parse a PY_number PyDAST node as a decimal/hex/octal integer
// literal. Mirrors the int-literal branch of make_num_pyda further
// below: the grammar doesn't reliably populate is_int/int_val (see
// that function's comment), so this re-parses str_val directly.
// Returns false for float/imaginary literals or a non-PY_number
// node.
static bool try_int_literal(PyDAST *n, long *out) {
  if (!n || n->kind != PY_number) return false;
  const char *s = n->str_val;
  if (!s) return false;
  if (!has_int_literal_base_prefix(s))
    for (const char *p = s; *p; p++)
      if (*p == '.' || *p == 'e' || *p == 'E' || *p == 'j' || *p == 'J') return false;
  *out = (long)parse_int_literal(s);
  return true;
}

// issue 025 R1 "tuple concatenation/repetition": tuples are
// fixed-arity structs, so `tup1 + tup2` / `tup * n` have no general
// runtime implementation (each length is a distinct struct type,
// unlike list/str). When every length involved is known at COMPILE
// time -- literal tuples combined via `+` and `*` against an
// integer literal, any nesting depth (chess.py's board-setup
// literal is exactly this shape) -- the whole expression can be
// flattened into a single tuple literal instead, sidestepping the
// missing runtime op entirely.
//
// Collects the flattened element list into `out` and returns true
// when `n` matches this shape; returns false (leaving normal
// __add__/__mul__ dispatch to run and fail as before, e.g. for a
// non-constant repeat count or a tuple + non-tuple) otherwise.
// Element PyDAST* pointers may repeat in `out` -- Python's `expr *
// n` evaluates expr's tuple ONCE and repeats REFERENCES to its
// already-computed elements, it does not re-execute the element
// expressions -- callers must build_if1_pyda each DISTINCT pointer
// exactly once (first-occurrence order) and then reference its rval
// for every position it appears at.
static bool try_fold_tuple_arity(PyDAST *n, Vec<PyDAST *> &out) {
  if (!n) return false;
  if (n->kind == PY_tuple) {
    for (auto c : n->children.values()) out.add(c);
    return true;
  }
  if (n->kind != PY_binop) return false;
  if (n->op == PY_OP_ADD) {
    Vec<PyDAST *> l, r;
    if (!try_fold_tuple_arity(n->children[0], l)) return false;
    if (!try_fold_tuple_arity(n->children[1], r)) return false;
    for (auto c : l.values()) out.add(c);
    for (auto c : r.values()) out.add(c);
    return true;
  }
  if (n->op == PY_OP_MUL) {
    Vec<PyDAST *> base;
    PyDAST *count_side = nullptr;
    if (try_fold_tuple_arity(n->children[0], base)) {
      count_side = n->children[1];
    } else {
      Vec<PyDAST *> base2;
      if (!try_fold_tuple_arity(n->children[1], base2)) return false;
      base = base2;
      count_side = n->children[0];
    }
    long reps;
    if (!try_int_literal(count_side, &reps)) return false;
    if (reps < 0) reps = 0;
    for (long i = 0; i < reps; i++)
      for (auto c : base.values()) out.add(c);
    return true;
  }
  return false;
}

// Make a number constant from a PyDAST PY_number node
// issues/177: an integer literal past int64. CPython's int is exact, so
// wrapping one is an ACCOMMODATION (issues/171): it is what C, and
// shedskin, do with a 64-bit bit pattern such as othello2's
// 0xFFFFFFFFFFFFFFFF board mask. Permissive mode wraps and says so;
// --strict, or PYC_INT_LITERAL_WRAP=0, refuses. A literal that does not
// fit 64 bits has no value to wrap to and is refused in every mode.
static void check_int_literal_range(PyDAST *n, const char *s, int range, bool negated, int64 v, PycCompiler &ctx) {
  if (!range) return;
  const char *sign = negated ? "-" : "";
  if (range == 2)
    fail("error line %d, integer literal %s%s does not fit in 64 bits; pyc's int is int64 (issues/177)", ctx.lineno,
         sign, s);
  static int accept = -1;
  if (accept < 0) {
    cchar *e = getenv("PYC_INT_LITERAL_WRAP");
    accept = runtime_errors && (!e || atoi(e));
  }
  long w = negated ? (long)(0 - (uint64)v) : (long)v;
  if (!accept)
    fail("error line %d, integer literal %s%s exceeds int64; pyc's int is int64, and wrapping it to %ld is accepted "
         "only in permissive mode (issues/177)",
         ctx.lineno, sign, s, w);
  fprintf(stderr,
          "%s:%d: warning: integer literal %s%s exceeds int64 and wraps to %ld, where CPython keeps it exact. "
          "Permissive, refused under --strict (issues/177)\n",
          n->filename ? n->filename : ctx.filename, ctx.lineno, sign, s, w);
}

static Sym *make_num_pyda(PyDAST *n, PycCompiler &ctx, bool negated = false) {
  // Parse str_val since is_int/int_val/float_val may not be set from grammar
  const char *s = n->str_val;
  if (!s) s = "0";
  // Determine type: float if contains '.', 'e' or 'E'.
  // has_int_literal_base_prefix: a hex literal's digits legitimately
  // include 'e'/'E' anywhere (0xEFCDAB89 starts with one) -- scanning
  // unconditionally misclassified it as float, silently routing
  // `n & mask`-style code through strtod and turning that one call's
  // argument into a float64 (sha.py's `_long2bytesBigEndian(self.H4, 4)`
  // where H4 = 0xC3D2E1F0; minimal repro: `def foo(n): return n &
  // 0xFFFFFFFF; foo(0xEFCDAB89)`). Python has no hex/octal/binary float
  // or imaginary literal syntax, so such a prefix means "definitely
  // int" -- skip the scan entirely rather than try to skip past just
  // the prefix (the digits after it can still contain 'e'/'E').
  bool is_float = false;
  if (!has_int_literal_base_prefix(s)) {
    for (const char *p = s; *p; p++) {
      if (*p == '.' || *p == 'e' || *p == 'E') { is_float = true; break; }
    }
    // issues/231: `2j` was read as the float 2.0, so `1j * 1j` was 1.0.
    size_t len = strlen(s);
    if (len && (s[len - 1] == 'j' || s[len - 1] == 'J'))
      fail("error %s:%d: the complex literal '%s' is not supported: pyc has no complex type (issues/231)",
           n->filename ? n->filename : "<input>", n->line, s);
  }
  if (n->is_int) {
    Immediate imm;
    imm.v_int64 = (int64)n->int_val;
    char buf[80];
    sprintf(buf, "%ld", n->int_val);
    return if1_const(if1, sym_int64, buf, &imm);
  } else if (!is_float) {
    int range = 0;
    int64 v = parse_int_literal(s, &range, negated);
    check_int_literal_range(n, s, range, negated, v, ctx);
    Immediate imm;
    imm.v_int64 = v;
    char buf[80];
    sprintf(buf, "%ld", (long)v);
    return if1_const(if1, sym_int64, buf, &imm);
  } else {
    Immediate imm;
    imm.v_float64 = strtod(strip_numeric_underscores(s), nullptr);
    char buf[80];
    sprintf(buf, "%g", imm.v_float64);
    return if1_const(if1, sym_float64, buf, &imm);
  }
}

// Parse a Python string literal into its actual string value (pure C, no CPython runtime needed)
// Skip a string-literal prefix (any combination of r/R/b/B/u/U/f/F) and
// classify it. Returns a pointer to the opening quote character. Python's
// grammar never combines b/B with f/F (no such thing as a byte f-string),
// so is_bytes and is_fstring are mutually exclusive in practice.
static const char *skip_string_prefix(const char *s, bool *is_raw, bool *is_fstring, bool *is_bytes) {
  *is_raw = false;
  *is_fstring = false;
  *is_bytes = false;
  while (*s && (*s == 'r' || *s == 'R' || *s == 'b' || *s == 'B' ||
                *s == 'u' || *s == 'U' || *s == 'f' || *s == 'F')) {
    if (*s == 'r' || *s == 'R') *is_raw = true;
    if (*s == 'f' || *s == 'F') *is_fstring = true;
    if (*s == 'b' || *s == 'B') *is_bytes = true;
    s++;
  }
  return s;
}

// Decode escape sequences in [s, end) (or copy verbatim if is_raw). Shared
// by plain string literals and by each literal run between `{expr}`
// interpolations in an f-string.
// `out_len`, if non-null, receives the TRUE decoded byte length --
// callers that only use the returned char* via strlen() silently
// truncate at an embedded NUL produced by a \x00/\0 escape
// (ifa/issues/070); this out-param is how make_string/make_bytes now
// thread the real length through to interning/codegen instead.
static char *decode_string_content(const char *s, const char *end, bool is_raw, int *out_len = nullptr) {
  int content_len = (int)(end - s);
  char *out = (char *)MALLOC(content_len + 1);
  if (is_raw) {
    memcpy(out, s, content_len);
    out[content_len] = 0;
    if (out_len) *out_len = content_len;
    return out;
  }
  char *op = out;
  for (const char *p = s; p < end; ) {
    if (*p != '\\') { *op++ = *p++; continue; }
    p++;  // skip backslash
    if (p >= end) break;
    switch (*p) {
      case '\\': *op++ = '\\'; p++; break;
      case '\'': *op++ = '\''; p++; break;
      case '"':  *op++ = '"';  p++; break;
      case 'n':  *op++ = '\n'; p++; break;
      case 't':  *op++ = '\t'; p++; break;
      case 'r':  *op++ = '\r'; p++; break;
      case 'b':  *op++ = '\b'; p++; break;
      case 'f':  *op++ = '\f'; p++; break;
      case 'v':  *op++ = '\v'; p++; break;
      case 'a':  *op++ = '\a'; p++; break;
      // A backslash before a newline is a line continuation inside the
      // literal: both vanish (sokoban's `level = """\` + newline). It was
      // kept verbatim, so the level gained a "\" first row and every row
      // index moved down by one.
      case '\n': p++; break;
      case '\r': p++; if (p < end && *p == '\n') p++; break;
      // `\0` is the octal escape with one digit; the default case reads up
      // to three (`\012` is "\n"), which a separate `case '0'` cut short.
      case 'x': {
        p++;
        int v = 0;
        for (int i = 0; i < 2 && p < end && isxdigit((unsigned char)*p); i++, p++) {
          v = v * 16 + (isdigit((unsigned char)*p) ? *p - '0' : tolower((unsigned char)*p) - 'a' + 10);
        }
        *op++ = (char)v; break;
      }
      case 'u': case 'U': {
        int ndigits = (*p == 'u') ? 4 : 8;
        p++;
        int v = 0;
        for (int i = 0; i < ndigits && p < end && isxdigit((unsigned char)*p); i++, p++)
          v = v * 16 + (isdigit((unsigned char)*p) ? *p - '0' : tolower((unsigned char)*p) - 'a' + 10);
        // Encode as UTF-8
        if (v < 0x80) { *op++ = (char)v; }
        else if (v < 0x800) { *op++ = (char)(0xC0 | (v >> 6)); *op++ = (char)(0x80 | (v & 0x3F)); }
        else if (v < 0x10000) { *op++ = (char)(0xE0 | (v >> 12)); *op++ = (char)(0x80 | ((v >> 6) & 0x3F)); *op++ = (char)(0x80 | (v & 0x3F)); }
        else { *op++ = (char)(0xF0 | (v >> 18)); *op++ = (char)(0x80 | ((v >> 12) & 0x3F)); *op++ = (char)(0x80 | ((v >> 6) & 0x3F)); *op++ = (char)(0x80 | (v & 0x3F)); }
        break;
      }
      case 'N': { // \N{name} — skip name, output replacement char
        if (p[1] == '{') { while (p < end && *p != '}') p++; if (p < end) p++; }
        *op++ = '?'; break;
      }
      default:
        // Octal or unknown: \ooo
        if (*p >= '0' && *p <= '7') {
          int v = 0;
          for (int i = 0; i < 3 && p < end && *p >= '0' && *p <= '7'; i++, p++)
            v = v * 8 + (*p - '0');
          *op++ = (char)v;
        } else {
          *op++ = '\\'; *op++ = *p++;  // keep literal backslash
        }
        break;
    }
  }
  *op = 0;
  if (out_len) *out_len = (int)(op - out);
  return out;
}

// issues/117: scan exactly ONE string literal beginning at `s` (its own
// prefix included). Fills the content range [*cstart, *cend) and that
// fragment's prefix flags, and returns a pointer just past its closing
// quote -- or null if `s` does not begin a literal.
//
// The end scan honours backslash escapes. Stopping at the first quote
// character, as this used to, silently truncated any literal containing
// an escaped one (`len('a\'b')` was 1, not 3) -- and left the remainder
// of the token looking like the start of another literal, which the
// adjacent-fragment loops below would then misread. Escapes suppress
// the closing quote even in a RAW string: `r'a\'b'` is one literal, four
// characters long. What raw-ness changes is how the CONTENT is decoded,
// which is decode_string_content's job, not this scan's.
static const char *scan_string_literal(const char *s, const char **cstart, const char **cend, bool *is_raw,
                                       bool *is_fstring, bool *is_bytes) {
  const char *p = skip_string_prefix(s, is_raw, is_fstring, is_bytes);
  char q = *p;
  if (q != '\'' && q != '"') return nullptr;
  p++;
  bool triple = (p[0] == q && p[1] == q);
  if (triple) p += 2;
  const char *end = p;
  while (*end) {
    if (*end == '\\' && end[1]) {
      end += 2;
      continue;
    }
    if (triple) {
      if (end[0] == q && end[1] == q && end[2] == q) break;
    } else if (*end == q || *end == '\n')
      break;
    end++;
  }
  *cstart = p;
  *cend = end;
  if (!*end) return end;  // unterminated (the grammar shouldn't produce one)
  if (triple) return end + 3;
  return (*end == q) ? end + 1 : end;
}

// issues/117: skip whatever sits BETWEEN two adjacent string literals --
// spaces, newlines, backslash line-continuations and comments. The
// grammar's `STRING+` (python.g's atom) hands this code the raw source
// span covering every fragment, so all of that is part of the text.
static const char *skip_between_string_literals(const char *p) {
  for (;;) {
    while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n' || *p == '\f' || *p == '\v') p++;
    if (*p == '\\' && (p[1] == '\n' || (p[1] == '\r' && p[2] == '\n'))) {
      p += (p[1] == '\r') ? 3 : 2;
      continue;
    }
    if (*p == '#') {
      while (*p && *p != '\n') p++;
      continue;
    }
    return p;
  }
}

// issues/117: implicit concatenation of adjacent string literals
// (`'ab' 'cd'`, and the parenthesized multi-line form Python code uses
// for long text) is ordinary Python, and the grammar already accepts it
// -- `STRING+`. But only the FIRST fragment was ever decoded and the
// rest were dropped in silence. sunfish's board is written that way, so
// its 120-character `initial` came out 10 characters long and every
// board scan found nothing; nothing warned.
//
// Folded here at compile time rather than lowered to `__add__` sends:
// every fragment is a literal, so the result is one constant.
// The value of a string literal, every adjacent fragment decoded and
// concatenated into `buf`. False if it has no fragment at all.
static bool decode_string_literal(const char *s, Vec<char> &buf, bool *any_bytes, bool *any_fstring) {
  bool any = false;
  *any_bytes = *any_fstring = false;
  for (const char *p = s; *p;) {
    const char *cstart, *cend;
    bool is_raw, is_fstring, is_bytes;
    const char *next = scan_string_literal(p, &cstart, &cend, &is_raw, &is_fstring, &is_bytes);
    if (!next) break;
    any = true;
    *any_bytes = *any_bytes || is_bytes;
    *any_fstring = *any_fstring || is_fstring;
    int len;
    char *decoded = decode_string_content(cstart, cend, is_raw, &len);
    for (int i = 0; i < len; i++) buf.add(decoded[i]);
    p = skip_between_string_literals(next);
  }
  return any;
}

static Sym *eval_string_pyda(PyDAST *n, PycCompiler &ctx) {
  const char *s = n->str_val;
  if (!s || !*s) return make_string("");
  Vec<char> buf;
  bool any_bytes, any_fstring;
  if (!decode_string_literal(s, buf, &any_bytes, &any_fstring)) return make_string(s);  // shouldn't happen
  // CPython rejects mixing bytes and str fragments; being permissive
  // here (any `b` prefix wins) keeps this from inventing a new error
  // class for input the grammar already accepted.
  cchar *data = buf.n ? buf.v : "";
  return any_bytes ? make_bytes(data, buf.n) : make_string(data, buf.n);
}

// Append `piece` (a string-typed Sym) to the running f-string concatenation
// `*result`, emitting a `__add__` send into `ast->code` when there's a prior
// piece to concatenate with.
static void fstring_append_piece(PycAST *ast, PycCompiler &ctx, Sym **result, Sym *piece) {
  if (!*result) { *result = piece; return; }
  Sym *next = new_sym(ast);
  call_method(&ast->code, ast, *result, make_symbol("__add__"), next, 1, piece);
  *result = next;
}

// Parse `src` (raw Python expression source, e.g. the text of an f-string's
// `{expr}` field) as a standalone expression, build its symbols/IF1 code at
// the CURRENT scope (ctx.scope_stack), and return its PycAST. Wraps `src` in
// parens so it parses as one `file_input` -> `expr_stmt` -> expression.
static PycAST *build_fstring_subexpr_pyda(const char *src, int lineno, PycCompiler &ctx) {
  int len = (int)strlen(src);
  char *buf = (char *)MALLOC(len + 3);
  buf[0] = '(';
  memcpy(buf + 1, src, len);
  buf[len + 1] = ')';
  buf[len + 2] = '\n';
  PyDAST *mod = dparse_python_buf_to_ast("<fstring>", buf, len + 3);
  if (!mod || mod->kind != PY_module || mod->children.n != 1 ||
      mod->children[0]->kind != PY_expr_stmt || mod->children[0]->children.n != 1)
    fail("error line %d, invalid expression in f-string field: '%s'", lineno, src);
  PyDAST *expr = mod->children[0]->children[0];
  build_syms_pyda(expr, ctx);
  build_if1_pyda(expr, ctx);
  return getAST(expr, ctx);
}

// Scan one `{...}` replacement field starting just after the opening `{`
// (i.e. *p is the first character of the field). On return, `*p` points
// just past the field's closing `}`. Splits off an optional `!s`/`!r`/`!a`
// conversion and an optional `:spec` format spec, both recognized only at
// nesting depth 0 relative to the field (bracket/paren/brace nesting and
// quoted sub-strings are skipped over so slices, dict/set literals, and
// lambdas inside the field don't confuse the scan).
static void scan_fstring_field(const char **pp, const char *end, int lineno,
                                char **out_expr, char *out_conv, char **out_spec) {
  const char *start = *pp;
  const char *p = *pp;
  const char *expr_end = nullptr;
  *out_conv = 0;
  *out_spec = nullptr;
  int depth = 0;
  while (p < end) {
    char c = *p;
    if (c == '\'' || c == '"') {
      char qc = c;
      p++;
      while (p < end && *p != qc) { if (*p == '\\' && p + 1 < end) p++; p++; }
      if (p < end) p++;
      continue;
    }
    if (c == '(' || c == '[' || c == '{') { depth++; p++; continue; }
    if (c == ')' || c == ']') { depth--; p++; continue; }
    if (c == '}') {
      if (depth == 0) { if (!expr_end) expr_end = p; p++; break; }
      depth--; p++; continue;
    }
    if (depth == 0 && c == '!' && p + 1 < end &&
        (p[1] == 's' || p[1] == 'r' || p[1] == 'a') &&
        p + 2 < end && (p[2] == ':' || p[2] == '}')) {
      if (!expr_end) expr_end = p;
      *out_conv = p[1];
      p += 2;
      continue;
    }
    if (depth == 0 && c == ':' && !*out_spec) {
      if (!expr_end) expr_end = p;
      const char *spec_start = p + 1;
      // Consume the rest of the field as the format spec (nested `{`/`}` in
      // a dynamic format spec, e.g. `{x:{width}}`, aren't unpacked here).
      int sdepth = 0;
      p++;
      while (p < end) {
        if (*p == '{') sdepth++;
        else if (*p == '}') { if (sdepth == 0) break; sdepth--; }
        p++;
      }
      int slen = (int)(p - spec_start);
      char *spec = (char *)MALLOC(slen + 1);
      memcpy(spec, spec_start, slen);
      spec[slen] = 0;
      *out_spec = spec;
      continue;
    }
    p++;
  }
  if (!expr_end) fail("error line %d, unterminated '{' in f-string", lineno);
  int elen = (int)(expr_end - start);
  char *expr = (char *)MALLOC(elen + 1);
  memcpy(expr, start, elen);
  expr[elen] = 0;
  *out_expr = expr;
  *pp = p;
}

// One replacement field, `{value!conv:spec}`, as a str: str() for no or
// `!s` conversion, repr() for `!r`, ascii() for `!a`, and `__format__(spec)` for a non-empty spec, applied to the
// already-converted string when there is also a conversion, in CPython's
// order. Shared by f-strings and a literal's str.format.
static Sym *emit_format_field(PycAST *ast, PycCompiler &ctx, Sym *value, char conv, cchar *spec) {
  Sym *str_piece = new_sym(ast);
  if (!conv && !(spec && *spec) && pyc_user_format_method) {  // f"{v}" is format(v, ""), str(v) unless overridden
    call_method(&ast->code, ast, value, make_symbol("__format__"), str_piece, 1, make_string(""));
    emit_text_check(&ast->code, ast, ctx);
    return str_piece;
  }
  cchar *method_name = conv == 'r' ? "__repr__" : conv == 'a' ? "__pyc_ascii__" : "__str__";
  if (spec && *spec) {
    Sym *spec_sym = make_string(spec);
    if (conv) {
      Sym *converted = new_sym(ast);
      call_method(&ast->code, ast, value, make_symbol(method_name), converted, 0);
      emit_text_check(&ast->code, ast, ctx);
      call_method(&ast->code, ast, converted, make_symbol("__format__"), str_piece, 1, spec_sym);
    } else {
      call_method(&ast->code, ast, value, make_symbol("__format__"), str_piece, 1, spec_sym);
    }
  } else {
    call_method(&ast->code, ast, value, make_symbol(method_name), str_piece, 0);
  }
  emit_text_check(&ast->code, ast, ctx);
  return str_piece;
}

// Has the literal, or one adjacent to it, an `f` prefix?
bool pyc_is_fstring(PyDAST *n) {
  for (const char *p = n->str_val; p && *p;) {
    const char *b, *e;
    bool raw, f, bytes;
    p = scan_string_literal(p, &b, &e, &raw, &f, &bytes);
    if (p && f) return true;
    if (p) p = skip_between_string_literals(p);
  }
  return false;
}

// f-strings (PEP 498). Splits the (already prefix/quote-stripped) content
// into literal runs and `{expr}` fields, decodes each literal run through
// decode_string_content (with `{{`/`}}` collapsed to a literal brace first),
// lowers each field's expression via build_fstring_subexpr_pyda, stringifies
// it (str() for no/`!s` conversion, repr() for `!r`; `!a` also uses repr()
// since no separate ascii-escaping is implemented), and concatenates every
// piece left-to-right with `__add__`. A non-empty format spec (`{x:spec}`)
// dispatches to `__format__` (mirroring CPython's `format(x, spec)`):
// if a conversion (`!r`/`!s`/`!a`) was also given, the spec formats the
// already-converted *string*, not the original value, matching CPython's
// order of operations.
// issues/117: iterates the SAME adjacent-fragment sequence
// eval_string_pyda folds, because `f'a={a}' ' plain'` is one expression
// and either half may be the f-string. A non-f fragment contributes a
// plain literal piece; an f fragment is scanned for `{expr}` fields as
// before. Fragment flags (raw-ness especially) are per fragment.
static void build_fstring_pyda(PyDAST *n, PycAST *ast, PycCompiler &ctx) {
  Sym *result = nullptr;
  const char *frag = n->str_val;
  if (!frag) { ast->rval = make_string(""); return; }
  while (*frag) {
    const char *s, *end;
    bool is_raw, is_fstring, is_bytes;
    const char *after = scan_string_literal(frag, &s, &end, &is_raw, &is_fstring, &is_bytes);
    if (!after) break;
    if (!is_fstring) {
      int len;
      char *decoded = decode_string_content(s, end, is_raw, &len);
      fstring_append_piece(ast, ctx, &result, make_string(decoded, len));
      frag = skip_between_string_literals(after);
      continue;
    }
    Vec<char> lit;
    const char *p = s;
    auto flush_literal = [&]() {
      if (!lit.n) return;
      int len;
      char *decoded = decode_string_content(lit.v, lit.v + lit.n, is_raw, &len);
      fstring_append_piece(ast, ctx, &result, make_string(decoded, len));
      lit.clear();
    };
    while (p < end) {
      if (*p == '{' && p + 1 < end && p[1] == '{') { lit.add('{'); p += 2; continue; }
      if (*p == '}' && p + 1 < end && p[1] == '}') { lit.add('}'); p += 2; continue; }
      if (*p == '{') {
        flush_literal();
        p++;
        char *expr_src; char conv; char *spec;
        scan_fstring_field(&p, end, ctx.lineno, &expr_src, &conv, &spec);
        PycAST *e_ast = build_fstring_subexpr_pyda(expr_src, ctx.lineno, ctx);
        if1_gen(if1, &ast->code, e_ast->code);
        fstring_append_piece(ast, ctx, &result, emit_format_field(ast, ctx, e_ast->rval, conv, spec));
        continue;
      }
      lit.add(*p);
      p++;
    }
    flush_literal();
    frag = skip_between_string_literals(after);
  }
  ast->rval = result ? result : make_string("");
}

// issues/200: the argument of one conversion of a constant %-format, turned
// into the value that conversion prints: text for %s %r %a %c, a number for
// the rest. Dispatched on the argument (__pyc_any_type__, 00_runtime.py), so
// one that does not fit raises CPython's TypeError.
static Sym *convert_format_arg(PycAST *ast, PycCompiler &ctx, Sym *av, char c, Code **code = nullptr) {
  if (!code) code = &ast->code;
  cchar *m = c == 's'                      ? "__str__"
             : c == 'r'                    ? "__repr__"
             : c == 'a'                    ? "__pyc_ascii__"
             : c == 'c'                    ? "__pyc_fmtchar__"
             : strchr("diu", c)            ? "__pyc_fmtint__"
             : strchr("xXo", c)            ? "__pyc_fmtindex__"
                                           : "__pyc_fmtfloat__";
  Sym *sv = new_sym(ast);
  if (strchr("diuxXo", c)) {
    char cs[2] = {c, 0};
    call_method(code, ast, av, make_symbol(m), sv, 1, make_string(cs));
  } else
    call_method(code, ast, av, make_symbol(m), sv, 0);
  if (!strchr("sra", c)) emit_exc_check(code, ast, ctx);
  else emit_text_check(code, ast, ctx);
  return sv;
}

// issues/196: `"literal".format(args)`, lowered at compile time like an
// f-string: the format string is a constant, so its fields and the
// argument each one names are known here, and each argument keeps its own
// type (a run-time str.format would see every argument through one
// `*args` tuple). Returns false, leaving the call to the run-time
// str.format, for anything CPython resolves or rejects only at run time:
// an attribute or index in a field name (`{0.x}`, `{a[1]}`), a nested
// field in a spec, auto and manual numbering mixed, a stray brace, or a
// field with no argument -- CPython's ValueError, IndexError or KeyError
// then comes from the run-time method. Arguments are already evaluated,
// in order, once each, as CPython evaluates them; extra ones are ignored,
// as CPython ignores them.
static bool lower_literal_format(PyDAST *lit, Vec<PyDAST *> &pos_args, Vec<PyDAST *> &kw_keys,
                                 Vec<PyDAST *> &kw_vals, PycAST *ast, PycCompiler &ctx) {
  if (!lit || lit->kind != PY_string || !lit->str_val) return false;
  Vec<char> buf;
  bool any_bytes, any_fstring;
  if (!decode_string_literal(lit->str_val, buf, &any_bytes, &any_fstring) || any_bytes || any_fstring)
    return false;
  const char *p = buf.v, *end = buf.v + buf.n;
  struct Piece {
    const char *lit;
    int lit_len;
    Sym *value;
    char conv;
    cchar *spec;
  };
  Vec<Piece> pieces;
  Vec<char> run;
  auto flush = [&]() {
    if (!run.n) return;
    char *t = (char *)MALLOC(run.n + 1);
    memcpy(t, run.v, run.n);
    t[run.n] = 0;
    pieces.add(Piece{t, run.n, nullptr, 0, nullptr});
    run.clear();
  };
  int auto_next = 0;
  bool used_auto = false, used_manual = false;
  while (p < end) {
    char c = *p;
    if (c == '}') {
      if (p + 1 < end && p[1] == '}') { run.add('}'); p += 2; continue; }
      return false;  // Single '}' encountered
    }
    if (c != '{') { run.add(c); p++; continue; }
    if (p + 1 < end && p[1] == '{') { run.add('{'); p += 2; continue; }
    p++;
    const char *name = p;
    while (p < end && *p != '}' && *p != '!' && *p != ':') {
      if (*p == '.' || *p == '[' || *p == '{') return false;
      p++;
    }
    int name_len = (int)(p - name);
    char conv = 0;
    if (p < end && *p == '!') {
      if (p + 1 >= end || !strchr("rsa", p[1])) return false;
      conv = p[1];
      p += 2;
      if (p < end && *p != ':' && *p != '}') return false;
    }
    cchar *spec = nullptr;
    if (p < end && *p == ':') {
      const char *sp = ++p;
      while (p < end && *p != '}') {
        if (*p == '{') return false;  // a nested field in the spec
        p++;
      }
      char *t = (char *)MALLOC(p - sp + 1);
      memcpy(t, sp, p - sp);
      t[p - sp] = 0;
      spec = t;
    }
    if (p >= end || *p != '}') return false;
    p++;
    Sym *value = nullptr;
    if (!name_len) {
      if (used_manual || auto_next >= pos_args.n) return false;
      used_auto = true;
      value = getAST(pos_args[auto_next++], ctx)->rval;
    } else if (isdigit((unsigned char)*name)) {
      int k = 0;
      for (int j = 0; j < name_len; j++) {
        if (!isdigit((unsigned char)name[j]) || k > 100000) return false;
        k = k * 10 + (name[j] - '0');
      }
      if (used_auto || k >= pos_args.n) return false;
      used_manual = true;
      value = getAST(pos_args[k], ctx)->rval;
    } else {
      cchar *key = cannonicalize_string(std::string(name, name_len).c_str());
      for (int j = 0; j < kw_keys.n && !value; j++)
        if (cannonicalize_string(kw_keys[j]->str_val) == key) value = getAST(kw_vals[j], ctx)->rval;
      if (!value) return false;
    }
    flush();
    pieces.add(Piece{nullptr, 0, value, conv, spec});
  }
  flush();
  Sym *result = nullptr;
  for (auto &pc : pieces) {
    Sym *piece = pc.value ? emit_format_field(ast, ctx, pc.value, pc.conv, pc.spec) : make_string(pc.lit, pc.lit_len);
    fstring_append_piece(ast, ctx, &result, piece);
  }
  ast->rval = result ? result : make_string("");
  return true;
}

static Sym *emit_make_dict(PycCompiler &ctx, PycAST *ast, Code **code, Sym *dict_cls_sym) {
  Sym *dict_inst = new_sym(ast);
  Sym *proto = dict_cls_sym->self;
  if (getenv("PYC_DBG_DICT"))
    fprintf(stderr, "EMIT_MAKE_DICT: ast=%p dict_cls_sym=%p (%s) proto=%p\n",
            ast, dict_cls_sym, dict_cls_sym ? dict_cls_sym->name : "?", proto);
  if1_send(if1, code, 3, 1, sym_primitive, sym_clone, proto, dict_inst)->ast = ast;

  Sym *keys_inst = new_sym(ast);
  Code *k_send = if1_send1(if1, code, ast);
  if1_add_send_arg(if1, k_send, sym_primitive);
  if1_add_send_arg(if1, k_send, sym_make);
  if1_add_send_arg(if1, k_send, sym_list);
  if1_add_send_result(if1, k_send, keys_inst);
  if1_send(if1, code, 5, 1, sym_operator, dict_inst, sym_setter, if1_make_symbol(if1, "_keys"), keys_inst, new_sym(ast))->ast = ast;

  Sym *vals_inst = new_sym(ast);
  Code *v_send = if1_send1(if1, code, ast);
  if1_add_send_arg(if1, v_send, sym_primitive);
  if1_add_send_arg(if1, v_send, sym_make);
  if1_add_send_arg(if1, v_send, sym_list);
  if1_add_send_result(if1, v_send, vals_inst);
  if1_send(if1, code, 5, 1, sym_operator, dict_inst, sym_setter, if1_make_symbol(if1, "_vals"), vals_inst, new_sym(ast))->ast = ast;

  Immediate imm;
  imm.v_int64 = 0;
  Sym *zero_sym = if1_const(if1, sym_int64, "0", &imm);
  if1_send(if1, code, 5, 1, sym_operator, dict_inst, sym_setter, if1_make_symbol(if1, "_len"), zero_sym, new_sym(ast))->ast = ast;

  // issues/118: the hash index, as dict.__init__ makes it.
  Sym *index_inst = new_sym(ast);
  Code *x_send = if1_send1(if1, code, ast);
  if1_add_send_arg(if1, x_send, sym_primitive);
  if1_add_send_arg(if1, x_send, sym_make);
  if1_add_send_arg(if1, x_send, sym_list);
  if1_add_send_result(if1, x_send, index_inst);
  if1_send(if1, code, 5, 1, sym_operator, dict_inst, sym_setter, if1_make_symbol(if1, "_index"), index_inst, new_sym(ast))->ast = ast;
  if1_send(if1, code, 5, 1, sym_operator, dict_inst, sym_setter, if1_make_symbol(if1, "_mask"), zero_sym, new_sym(ast))->ast = ast;

  return dict_inst;
}

static Sym *emit_make_set(PycCompiler &ctx, PycAST *ast, Code **code, Sym *set_cls_sym) {
  Sym *set_inst = new_sym(ast);
  Sym *proto = set_cls_sym->self;
  if1_send(if1, code, 3, 1, sym_primitive, sym_clone, proto, set_inst)->ast = ast;

  Sym *items_inst = new_sym(ast);
  Code *i_send = if1_send1(if1, code, ast);
  if1_add_send_arg(if1, i_send, sym_primitive);
  if1_add_send_arg(if1, i_send, sym_make);
  if1_add_send_arg(if1, i_send, sym_list);
  if1_add_send_result(if1, i_send, items_inst);
  if1_send(if1, code, 5, 1, sym_operator, set_inst, sym_setter, if1_make_symbol(if1, "_items"), items_inst, new_sym(ast))->ast = ast;

  Immediate imm;
  imm.v_int64 = 0;
  Sym *zero_sym = if1_const(if1, sym_int64, "0", &imm);
  if1_send(if1, code, 5, 1, sym_operator, set_inst, sym_setter, if1_make_symbol(if1, "_len"), zero_sym, new_sym(ast))->ast = ast;

  // issues/118: the hash index, as set.__init__ makes it -- empty, and
  // `_mask` 0 meaning "not built yet".
  Sym *index_inst = new_sym(ast);
  Code *x_send = if1_send1(if1, code, ast);
  if1_add_send_arg(if1, x_send, sym_primitive);
  if1_add_send_arg(if1, x_send, sym_make);
  if1_add_send_arg(if1, x_send, sym_list);
  if1_add_send_result(if1, x_send, index_inst);
  if1_send(if1, code, 5, 1, sym_operator, set_inst, sym_setter, if1_make_symbol(if1, "_index"), index_inst, new_sym(ast))->ast = ast;
  if1_send(if1, code, 5, 1, sym_operator, set_inst, sym_setter, if1_make_symbol(if1, "_mask"), zero_sym, new_sym(ast))->ast = ast;

  return set_inst;
}

// Check for and handle builtin function calls (super, __pyc_symbol__, etc.)
// The struct module's own function `name`, by symbol identity -- what
// `from struct import name` binds. Null when struct was never imported.
static Sym *struct_module_function(cchar *name, PycCompiler &ctx) {
  PycModule *m = get_module("struct", ctx);
  if (!m || !m->ctx || !m->pymod) return nullptr;
  PycScope *ms = m->ctx->saved_scopes.get(m->pymod);
  PycSymbol *y = ms ? ms->map.get(cannonicalize_string(name)) : nullptr;
  return y ? y->sym : nullptr;
}

// struct.pack / unpack / unpack_from with a CONSTANT format, lowered to
// one call per field of pyc_lib/struct.py's readers and writers, so every
// position has its own type (issues/214):
//   unpack_from('<If8s', data, off)
//     -> b = _unpack_base(data, off, 16, True)
//        (_unpack_int(data, b, 0, 4, False, True),
//         _unpack_float(data, b, 4, 4, True),
//         _unpack_bytes(data, b, 8, 8))
//   pack('<If', n, x) -> _cat(_pack_int(n, "I", 4, False, True), _pack_float(x, 4, True))
// The loop versions in struct.py pass every value through one list, which
// holds one type: a float or bytes field beside an integer one would be a
// union with no representation. shedskin rewrites struct.unpack the same
// way (graph.py, struct_unpack); the result is CPython's exactly. Returns 0
// (not lowered; the call proceeds to the loop version, which raises
// CPython's struct.error) for a format it cannot read here: not a literal,
// an escape in it, or a bad code or count. `f` is the callee by symbol
// identity, for both `pack(...)` after `from struct import pack` and
// `struct.pack(...)`.
struct StructField {
  char code;
  int at, size;  // size: bytes of one item; for 's'/'p' the count
};

static bool parse_struct_format(PyDAST *fa, Vec<StructField> &fields, int &total, bool &little) {
  if (fa->kind != PY_string || !fa->str_val) return false;
  bool is_raw, is_fstring, is_bytes;
  const char *p = skip_string_prefix(fa->str_val, &is_raw, &is_fstring, &is_bytes);
  char q = *p;
  if (is_fstring || (q != '\'' && q != '"')) return false;
  p++;
  const char *end = strchr(p, q);
  if (!end || memchr(p, '\\', end - p)) return false;
  bool native = true;
  little = true;
  if (p < end && strchr("<>!=@", *p)) {
    native = *p == '@';
    little = *p != '>' && *p != '!';
    p++;
  }
  int at = 0, count = -1;
  for (; p < end; p++) {
    char c = *p;
    if (c >= '0' && c <= '9') {
      count = (count < 0 ? 0 : count) * 10 + (c - '0');
      if (count > (1 << 20)) return false;
      continue;
    }
    if (strchr(" \t\n\r\v\f", c)) {
      if (count >= 0) return false;
      continue;
    }
    int n = count < 0 ? 1 : count;
    count = -1;
    int size = strchr("xcbB?sp", c) ? 1 : strchr("hHe", c) ? 2 : strchr("iIf", c) ? 4
             : strchr("lL", c) ? (native ? 8 : 4) : strchr("qQd", c) ? 8 : (strchr("nNP", c) && native) ? 8 : 0;
    if (!size) return false;
    if (native && size > 1) at = (at + size - 1) / size * size;
    if (c == 's' || c == 'p') {
      fields.add(StructField{c, at, n});
      at += n;
      continue;
    }
    if (c == 'x') {
      at += n;
      continue;
    }
    for (int k = 0; k < n; k++, at += size) fields.add(StructField{c, at, size});
  }
  if (count >= 0) return false;
  total = at;
  return true;
}

// A call of a struct.py function, followed by the pending-exception check
// every plain call gets: the writers raise CPython's struct.error.
static Sym *struct_send(PycAST *ast, PycCompiler &ctx, Sym *fn, std::initializer_list<Sym *> args) {
  Code *send = if1_send1(if1, &ast->code, ast);
  if1_add_send_arg(if1, send, fn);
  for (Sym *a : args) if1_add_send_arg(if1, send, a);
  Sym *v = new_sym(ast);
  if1_add_send_result(if1, send, v);
  emit_exc_check(&ast->code, ast, ctx, resolve_plain_callee(fn, ctx));
  return v;
}

// `array('f', ...)` / `array('d', ...)` with a CONSTANT float typecode
// builds pyc_lib/array.py's `_floatarray`, whose list holds floats; the
// integer typecodes keep `array`. CPython's array is one C buffer whatever
// the typecode, but here the element type is part of the class, and the
// typecode is the only thing that says which (issues/214). `f` is the
// callee by symbol identity: the class `from array import array` binds or
// `array.array`. Returns the class to call instead, or null.
static Sym *float_array_class(Sym *f, Vec<PyDAST *> &pos_args, PycCompiler &ctx) {
  if (!f || !pos_args.n) return nullptr;
  PycModule *m = get_module("array", ctx);
  if (!m || !m->ctx || !m->pymod) return nullptr;
  PycScope *ms = m->ctx->saved_scopes.get(m->pymod);
  PycSymbol *cls = ms ? ms->map.get(cannonicalize_string("array")) : nullptr;
  PycSymbol *fcls = ms ? ms->map.get(cannonicalize_string("_floatarray")) : nullptr;
  if (!cls || !fcls || cls->sym != f) return nullptr;
  PyDAST *tc = pos_args[0];
  if (tc->kind != PY_string || !tc->str_val) return nullptr;
  bool is_raw, is_fstring, is_bytes;
  const char *p = skip_string_prefix(tc->str_val, &is_raw, &is_fstring, &is_bytes);
  if (is_fstring || is_bytes || (*p != '\'' && *p != '"')) return nullptr;
  if ((p[1] != 'f' && p[1] != 'd') || p[2] != p[0]) return nullptr;
  return fcls->sym;
}

// issues/219: the identifier a plain string literal spells ('name' or
// "name", no prefix, no escapes), canonicalized; null for anything else.
static cchar *literal_identifier(PyDAST *n) {
  if (!n || n->kind != PY_string || !n->str_val) return nullptr;
  bool is_raw, is_fstring, is_bytes;
  const char *p = skip_string_prefix(n->str_val, &is_raw, &is_fstring, &is_bytes);
  if (is_fstring || is_bytes || p != n->str_val || (*p != '\'' && *p != '"')) return nullptr;
  char q = *p++;
  const char *e = p;
  if (!(isalpha((unsigned char)*e) || *e == '_')) return nullptr;
  while (isalnum((unsigned char)*e) || *e == '_') e++;
  if (*e != q || e[1]) return nullptr;
  return cannonicalize_string(std::string(p, e - p).c_str());
}

// issues/219: the selector of `getattr(o, name)` / `hasattr(o, name)`: the
// member symbol for a literal identifier, else `to_symbol(name)`, which the
// analysis resolves per contour.
// Can `hasattr(o, "NAME")` or `getattr(o, "NAME"[, d])`, called by name in
// user code, raise? A property's getter may (emit_attr_test), and so may the
// read of an attribute of None (issues/262).
bool pyc_attr_call_may_raise(PyDAST *n) {
  if (n->kind != PY_power || n->children.n < 2 || n->children[0]->kind != PY_name || !n->children[0]->str_val ||
      n->children[1]->kind != PY_call || !n->children[1]->children.n)
    return false;
  bool get = !strcmp(n->children[0]->str_val, "getattr");
  if (!get && strcmp(n->children[0]->str_val, "hasattr")) return false;
  PyDAST *args = n->children[1]->children[0];
  if (args->children.n < 2) return false;
  if (get && args->children.n == 2 && pyc_program_catches) return true;
  cchar *name = literal_identifier(args->children[1]);
  return name && pyc_is_property_name(name);
}

static Sym *attr_selector(PyDAST *name_arg, PycAST *ast, PycCompiler &ctx) {
  if (cchar *member = literal_identifier(name_arg)) return make_symbol(member);
  PycAST *name_ast = getAST(name_arg, ctx);
  Sym *sel = new_sym(ast);
  if1_send(if1, &ast->code, 3, 1, sym_primitive, make_symbol("to_symbol"), name_ast->rval, sel)->ast = ast;
  return sel;
}


static int lower_struct_call(Sym *f, Vec<PyDAST *> &pos_args, Vec<PyDAST *> &kw_keys, PycAST *ast,
                             PycCompiler &ctx) {
  if (!f || kw_keys.n || !pos_args.n) return 0;
  bool is_pack = f == struct_module_function("pack", ctx);
  bool is_from = !is_pack && f == struct_module_function("unpack_from", ctx);
  bool is_plain = !is_pack && !is_from && f == struct_module_function("unpack", ctx);
  if (!is_pack && !is_from && !is_plain) return 0;
  if (is_plain && pos_args.n != 2) return 0;
  if (is_from && pos_args.n != 2 && pos_args.n != 3) return 0;
  Vec<StructField> fields;
  int total = 0;
  bool little = true;
  if (!parse_struct_format(pos_args[0], fields, total, little)) return 0;
  auto fn = [&](cchar *name) {
    Sym *s = struct_module_function(name, ctx);
    if (!s) fail("error line %d: struct.%s is missing from pyc_lib/struct.py", ctx.lineno, name);
    return s;
  };
  Sym *t_little = little ? sym_true : sym_false;
  if (is_pack) {
    int nargs = pos_args.n - 1;
    if (nargs != fields.n) {
      ast->rval = struct_send(ast, ctx, fn("_pack_count_error"), {int64_constant(fields.n), int64_constant(nargs)});
      return 1;
    }
    Sym *acc = nullptr;
    int at = 0;
    for (int k = 0; k < fields.n; k++) {
      StructField &fd = fields[k];
      Sym *v = getAST(pos_args[k + 1], ctx)->rval;
      Sym *piece;
      char c = fd.code;
      if (c == 's') piece = struct_send(ast, ctx, fn("_pack_bytes"), {v, int64_constant(fd.size)});
      else if (c == 'p') piece = struct_send(ast, ctx, fn("_pack_pascal"), {v, int64_constant(fd.size)});
      else if (c == 'c') piece = struct_send(ast, ctx, fn("_pack_char"), {v});
      else if (c == '?') piece = struct_send(ast, ctx, fn("_pack_bool"), {v});
      else if (c == 'e' || c == 'f' || c == 'd') piece = struct_send(ast, ctx, fn("_pack_float"), {v, int64_constant(fd.size), t_little});
      else {
        char code[2] = {c, 0};
        bool sgn = strchr("bhilqn", c) != nullptr;
        piece = struct_send(ast, ctx, fn("_pack_int"), {v, make_string(cannonicalize_string(code)), int64_constant(fd.size),
                                                   sgn ? sym_true : sym_false, t_little});
      }
      if (fd.at > at) {
        Sym *pad = struct_send(ast, ctx, fn("_pad"), {int64_constant(fd.at - at)});
        acc = acc ? struct_send(ast, ctx, fn("_cat"), {acc, pad}) : pad;
      }
      acc = acc ? struct_send(ast, ctx, fn("_cat"), {acc, piece}) : piece;
      at = fd.at + fd.size;
    }
    if (total > at) {
      Sym *pad = struct_send(ast, ctx, fn("_pad"), {int64_constant(total - at)});
      acc = acc ? struct_send(ast, ctx, fn("_cat"), {acc, pad}) : pad;
    }
    if (!acc) acc = struct_send(ast, ctx, fn("_pad"), {int64_constant(0)});
    ast->rval = acc;
    return 1;
  }
  Sym *buf = getAST(pos_args[1], ctx)->rval;
  Sym *off = pos_args.n == 3 ? getAST(pos_args[2], ctx)->rval : int64_constant(0);
  Sym *base = struct_send(ast, ctx, fn("_unpack_base"), {buf, off, int64_constant(total), is_from ? sym_true : sym_false});
  Vec<Sym *> vals;
  for (StructField &fd : fields) {
    char c = fd.code;
    Sym *at = int64_constant(fd.at);
    Sym *v;
    if (c == 's') v = struct_send(ast, ctx, fn("_unpack_bytes"), {buf, base, at, int64_constant(fd.size)});
    else if (c == 'c') v = struct_send(ast, ctx, fn("_unpack_bytes"), {buf, base, at, int64_constant(1)});
    else if (c == 'p') v = struct_send(ast, ctx, fn("_unpack_pascal"), {buf, base, at, int64_constant(fd.size)});
    else if (c == '?') v = struct_send(ast, ctx, fn("_unpack_bool"), {buf, base, at});
    else if (c == 'e' || c == 'f' || c == 'd') v = struct_send(ast, ctx, fn("_unpack_float"), {buf, base, at, int64_constant(fd.size), t_little});
    else {
      bool sgn = strchr("bhilqn", c) != nullptr;
      v = struct_send(ast, ctx, fn("_unpack_int"), {buf, base, at, int64_constant(fd.size), sgn ? sym_true : sym_false, t_little});
    }
    vals.add(v);
  }
  Code *send = if1_send1(if1, &ast->code, ast);
  if1_add_send_arg(if1, send, sym_primitive);
  if1_add_send_arg(if1, send, sym_make);
  if1_add_send_arg(if1, send, sym_tuple);
  for (Sym *v : vals) if1_add_send_arg(if1, send, v);
  ast->rval = new_sym(ast);
  if1_add_send_result(if1, send, ast->rval);
  return 1;
}

static Sym *find_class_method_fn(Sym *cls, cchar *name);

// issues/173: `C.ATTR` for a class attribute with accessors
// (lower_class_attributes), C a class by name. Null when C's own field is it.
static Sym *class_attr_accessor(Sym *cls, cchar *attr, cchar *kind) {
  if (!cls || !cls->self || cls->type_kind != Type_RECORD || !attr || !pyc_is_class_attr_name(attr)) return nullptr;
  char acc[512], cown[512];
  snprintf(acc, sizeof(acc), "__pyc_cls_%s_%s__", kind, attr);
  snprintf(cown, sizeof(cown), "__pyc_cown_%s__", attr);
  bool own = false, own_flag = false;
  for (Sym *m : cls->has)
    if (m && m->name && m->in == cls) {
      own = own || !strcmp(m->name, acc);
      own_flag = own_flag || !strcmp(m->name, cown);
    }
  if (own && !own_flag) return nullptr;
  return find_class_method_fn(cls, acc);
}

// `getattr(o, "ATTR")`: the read of `o.ATTR`, through its accessor when the
// name has one.
static void emit_getattr(Code **code, PycAST *ast, PycCompiler &ctx, Sym *obj, Sym *sel, Sym *result) {
  if (!ctx.is_builtin() && sel->is_symbol && sel->name && strncmp(sel->name, "__", 2) && pyc_program_catches &&
      !(obj->self && obj->type_kind))
    emit_none_attribute_check(code, ast, ctx, obj, sel->name);
  if (sel->is_symbol && sel->name && pyc_is_property_name(sel->name)) {
    if (Sym *get = class_attr_accessor(obj, sel->name, "get")) {
      if1_send(if1, code, 1, 1, get, result)->ast = ast;
      return;
    }
    if (!(obj->self && obj->type_kind == Type_RECORD)) {
      char acc[512];
      snprintf(acc, sizeof(acc), "__pyc_get_%s__", sel->name);
      call_method(code, ast, obj, make_symbol(acc), result, 0);
      emit_exc_check(code, ast, ctx);
      return;
    }
  }
  emit_member_read(code, ast, ctx, obj, sel, result);
}

// issues/263: the test of `hasattr(o, "P")`, and of `getattr(o, "P", d)`, for a
// property P: go to `yes` with the value in `value` when o's class has a
// member P and, for a property, its getter does not raise AttributeError.
static void emit_attr_test(Code **code, PycAST *ast, PycCompiler &ctx, Sym *obj, Sym *sel, Sym *value, bool wants_value,
                           Label *yes, Label *no) {
  Sym *has = new_sym(ast);
  if1_send(if1, code, 4, 1, sym_primitive, make_symbol("has_attr"), obj, sel, has)->ast = ast;
  Label *get = if1_alloc_label(if1);
  Code *ifc = if1_if_goto(if1, code, has, ast);
  if1_if_label_true(if1, ifc, get, ast);
  if1_if_label_false(if1, ifc, no, ast);
  if1_label(if1, code, ast, get);
  char acc[512];
  snprintf(acc, sizeof(acc), wants_value ? "__pyc_get_%s__" : "__pyc_try_%s__", sel->name);
  call_method(code, ast, obj, make_symbol(acc), value, 0);
  Label *target = pyc_program_has_raise && !ctx.is_builtin() ? exc_transfer_target(ctx) : nullptr;
  if (target) {  // as emit_exc_check, but an AttributeError means no
    Sym *t = new_sym(ast), *none = new_sym(ast), *attr = new_sym(ast);
    if1_move(if1, code, exc_slot(ctx), t, ast);
    if1_send(if1, code, 4, 1, sym_primitive, make_symbol("isinstance"), t, sym_nil_type, none)->ast = ast;
    Code *chk = if1_if_goto(if1, code, none, ast);
    chk->exc_check = 1;
    Label *pending = if1_alloc_label(if1), *clear = if1_alloc_label(if1), *propagate = if1_alloc_label(if1);
    if1_if_label_false(if1, chk, pending, ast);
    if1_if_label_true(if1, chk, yes, ast);
    if1_label(if1, code, ast, pending);
    if1_send(if1, code, 4, 1, sym_primitive, make_symbol("isinstance"), t, resolve_global_class("AttributeError", ctx),
             attr)->ast = ast;
    Code *which = if1_if_goto(if1, code, attr, ast);
    if1_if_label_true(if1, which, clear, ast);
    if1_if_label_false(if1, which, propagate, ast);
    if1_label(if1, code, ast, propagate);
    goto_exc_target(code, ast, ctx, target);
    if1_label(if1, code, ast, clear);
    if1_move(if1, code, sym_nil, exc_slot(ctx), ast);
    if1_goto(if1, code, no)->ast = ast;
  } else
    if1_goto(if1, code, yes)->ast = ast;
}

static int build_builtin_call_pyda(PycAST *atom_ast, PyDAST *call_trailer, PycAST *ast, PycCompiler &ctx) {
  Sym *f = atom_ast->sym;
  // Collect positional and keyword args from the call trailer
  Vec<PyDAST *> pos_args;
  Vec<PyDAST *> kw_keys, kw_vals;
  if (call_trailer && call_trailer->children.n > 0) {
    PyDAST *arglist = call_trailer->children[0];
    for (auto arg : arglist->children.values()) {
      if (arg->kind == PY_keyword_arg) {
        kw_keys.add(arg->children[0]);
        kw_vals.add(arg->children[1]);
      } else if (arg->kind == PY_star_arg || arg->kind == PY_dstar_arg) {
        // issues/182: unpacking is bound by the callee's signature, which a
        // compiler-level builtin does not have.
        if (f && builtin_functions.set_in(f))
          fail("error line %d: '*' and '**' unpacking in a call of the builtin '%s' is not supported (issues/182)",
               ctx.lineno, f->name ? f->name : "?");
        return 0;
      } else
        pos_args.add(arg);
    }
  }
  // issues/020: str(x) -- unlike print/super/etc., `str` is a real class
  // (__pyc__/01_str.py), not a compiler-level builtin Sym, so it isn't in
  // builtin_functions and must be resolved by name here (same pattern as
  // PY_dict/PY_set resolving "dict"/"set" in build_syms_pyda). `class str`
  // has no __init__ that accepts a value to convert, so a 1-arg call would
  // otherwise fall through to the generic constructor-call path and silently
  // fail to consume its argument.
  if (f && pos_args.n == 1 && f->name && !strcmp(f->name, "str")) {
    PycSymbol *str_cls = make_PycSymbol(ctx, "str", PYC_USE);
    if (str_cls && f == str_cls->sym) {
      PycAST *a0 = getAST(pos_args[0], ctx);
      ast->rval = new_sym(ast);
      call_method(&ast->code, ast, a0->rval, sym___str__, ast->rval, 0);
      emit_text_check(&ast->code, ast, ctx);
      return 1;
    }
  }
  // bytes(x): same shape as str(x) above -- `bytes` (__pyc__/01b_bytes.py,
  // backed by the sym_bytes primitive registered in ifa/if1/ast.cc) has
  // no __init__ that accepts a value to convert, so a 1-arg call would
  // otherwise fall through to the generic constructor path and silently
  // drop its argument. Dispatches to __pyc_tobytes__, defined on bytes
  // (identity), str (latin-1-safe encode), and list (0-255 byte values)
  // -- mirrors list(x)'s __pyc_tolist__ dispatch just below.
  if (f && pos_args.n == 1 && f->name && !strcmp(f->name, "bytes")) {
    PycSymbol *bytes_cls = make_PycSymbol(ctx, "bytes", PYC_USE);
    if (bytes_cls && f == bytes_cls->sym) {
      PycAST *a0 = getAST(pos_args[0], ctx);
      ast->rval = new_sym(ast);
      call_method(&ast->code, ast, a0->rval, make_symbol("__pyc_tobytes__"), ast->rval, 0);
      return 1;
    }
  }
  // bytearray(x): the same dispatch. bytearray is a @vector class whose
  // trailing array is sized by its constructor argument, so the raw
  // constructor takes only a length; `bytearray(some_bytes)` (sokoban's
  // `bytearray(data)`) had no conversion. x.__pyc_tobytearray__() does it:
  // int allocates n zero bytes, bytes/bytearray/list copy. Builtin-module
  // code keeps the raw constructor -- those methods call `bytearray(n)`
  // themselves, and rewriting that would recurse.
  if (f && pos_args.n == 1 && f->name && !strcmp(f->name, "bytearray") && !ctx.is_builtin()) {
    PycSymbol *ba_cls = make_PycSymbol(ctx, "bytearray", PYC_USE);
    if (ba_cls && f == ba_cls->sym) {
      PycAST *a0 = getAST(pos_args[0], ctx);
      ast->rval = new_sym(ast);
      call_method(&ast->code, ast, a0->rval, make_symbol("__pyc_tobytearray__"), ast->rval, 0);
      return 1;
    }
  }
  // ifa/issues/025 Case 2 (cross-referenced from ifa/issues/030):
  // isinstance(obj, cls) used to always route through
  // __pyc__/05_builtins.py's one-line Python wrapper
  // (`__pyc_primitive__(__pyc_symbol__("isinstance"), obj,
  // __pyc_clone_constants__(ci))`), which suffers the exact
  // clone-sharing risk PY_try_stmt's except-clause dispatch (below)
  // already avoids: once a program checks TWO different classes
  // anywhere, FA can generalize both calls into ONE shared clone
  // taking a runtime class value instead of a separate monomorphic
  // clone per distinct class argument -- confirmed via a concrete
  // repro (ifa/issues/025) that this shared clone gets mis-folded to
  // an unconditional `return 0`, so `isinstance(a, Dog)` and
  // `isinstance(a, Cat)` both silently returned False for a
  // union-typed `a` (e.g. iterating a heterogeneous list), even
  // against a genuine Dog/Cat instance. Fixed the same way every
  // OTHER isinstance check in this file already works around it (see
  // the raw-send comment on the except-clause case below, and the `x
  // is None`/match-case/yield-from StopIteration sites): build the
  // `sym_primitive`/"isinstance" send directly at THIS call site
  // instead of going through the shared wrapper -- each call site
  // then gets its own genuinely monomorphic send with a compile-time-
  // constant class operand, nothing left to merge across call sites.
  // issues/219: `getattr(o, "name")` with a literal identifier is the member
  // read `o.name`, a bound method included. With a computed name it is
  // `o.<to_symbol(name)>`: the analysis resolves the name per contour,
  // splitting until each knows it, and the selector is replaced by that
  // symbol after cloning (resolve_computed_selectors, ifa.cc).
  if (f && pos_args.n == 2 && !kw_keys.n && f->name && !strcmp(f->name, "getattr")) {
    PycSymbol *getattr_sym = make_PycSymbol(ctx, "getattr", PYC_USE);
    if (getattr_sym && f == getattr_sym->sym) {
      PycAST *obj_ast = getAST(pos_args[0], ctx);
      Sym *sel = attr_selector(pos_args[1], ast, ctx);
      ast->rval = new_sym(ast);
      emit_getattr(&ast->code, ast, ctx, obj_ast->rval, sel, ast->rval);
      return 1;
    }
  }
  // issues/219: `hasattr(o, "name")` with a literal identifier is the
  // has_attr primitive, which FA answers per receiver class and which
  // narrows `o` on the branches of an `if` it decides. `getattr(o, "name",
  // d)` is `o.name if has_attr(o, name) else d`: the read is analysed only
  // for the receivers that may have the attribute. `d` is evaluated first,
  // as CPython evaluates every argument.
  if (f && f->name && !kw_keys.n &&
      ((pos_args.n == 2 && !strcmp(f->name, "hasattr")) || (pos_args.n == 3 && !strcmp(f->name, "getattr")))) {
    PycSymbol *fn_sym = make_PycSymbol(ctx, f->name, PYC_USE);
    if (fn_sym && f == fn_sym->sym) {
      PycAST *obj_ast = getAST(pos_args[0], ctx);
      Sym *sel = attr_selector(pos_args[1], ast, ctx);
      if (sel->is_symbol && sel->name && pyc_is_real_property_name(sel->name) &&
          !(obj_ast->rval->self && obj_ast->rval->type_kind)) {
        Sym *value = new_sym(ast);
        Label *yes = if1_alloc_label(if1), *no = if1_alloc_label(if1), *end = if1_alloc_label(if1);
        Sym *dflt = pos_args.n == 3 ? getAST(pos_args[2], ctx)->rval : sym_false;
        emit_attr_test(&ast->code, ast, ctx, obj_ast->rval, sel, value, pos_args.n == 3, yes, no);
        ast->rval = new_sym(ast);
        if (pos_args.n == 2) {
          ast->test_code = ast->code;
          ast->test_yes = yes;
          ast->test_no = no;
          ast->code = nullptr;
          if1_gen(if1, &ast->code, ast->test_code);
          ctx.bool_vals.set_add(ast->rval);
        }
        if1_label(if1, &ast->code, ast, yes);
        if1_move(if1, &ast->code, pos_args.n == 3 ? value : sym_true, ast->rval, ast);
        if1_goto(if1, &ast->code, end)->ast = ast;
        if1_label(if1, &ast->code, ast, no);
        if1_move(if1, &ast->code, dflt, ast->rval, ast);
        if1_label(if1, &ast->code, ast, end);
        return 1;
      }
      Sym *has = new_sym(ast);
      if1_send(if1, &ast->code, 4, 1, sym_primitive, make_symbol("has_attr"), obj_ast->rval, sel, has)->ast = ast;
      if (pos_args.n == 2) {
        ast->rval = has;
        return 1;
      }
      PycAST *dflt_ast = getAST(pos_args[2], ctx);
      ast->rval = new_sym(ast);
      Code *then_code = nullptr;
      Sym *then_val = new_sym(ast);
      emit_getattr(&then_code, ast, ctx, obj_ast->rval, sel, then_val);
      if1_if(if1, &ast->code, nullptr, has, then_code, then_val, nullptr, dflt_ast->rval, ast->rval, ast);
      return 1;
    }
  }
  // issues/219: `type(x)`, for the same reason: one typeof send per site,
  // so each keeps its own argument's type instead of a shared wrapper's union.
  if (f && pos_args.n == 1 && f->name && !strcmp(f->name, "type")) {
    PycSymbol *type_sym = make_PycSymbol(ctx, "type", PYC_USE);
    if (type_sym && f == type_sym->sym) {
      PycAST *obj_ast = getAST(pos_args[0], ctx);
      ast->rval = new_sym(ast);
      if1_send(if1, &ast->code, 3, 1, sym_primitive, make_symbol("typeof"), obj_ast->rval, ast->rval)->ast = ast;
      return 1;
    }
  }
  // issues/234: issubclass, one send per site for the same reason.
  if (f && pos_args.n == 2 && f->name && !strcmp(f->name, "issubclass")) {
    PycSymbol *issubclass_sym = make_PycSymbol(ctx, "issubclass", PYC_USE);
    if (issubclass_sym && f == issubclass_sym->sym) {
      PycAST *c_ast = getAST(pos_args[0], ctx);
      ast->rval = new_sym(ast);
      if1_send(if1, &ast->code, 4, 1, sym_primitive, make_symbol("issubclass"), c_ast->rval,
               getAST(pos_args[1], ctx)->rval, ast->rval)->ast = ast;
      ctx.bool_vals.set_add(ast->rval);
      return 1;
    }
  }
  if (f && pos_args.n == 2 && f->name && !strcmp(f->name, "isinstance")) {
    PycSymbol *isinstance_sym = make_PycSymbol(ctx, "isinstance", PYC_USE);
    if (isinstance_sym && f == isinstance_sym->sym) {
      PycAST *obj_ast = getAST(pos_args[0], ctx);
      // issues/224: `isinstance(x, (A, B))` is "x is an A or a B" (CPython
      // flattens nested tuples too). With a literal tuple each class gets its
      // own send, so each folds per contour like the one-class form. The
      // primitive, given the tuple itself, tested the tuple's sym as a class
      // and answered False for every x.
      Vec<PyDAST *> classes;
      auto flatten = [&](auto &self, PyDAST *c) -> void {
        if (c && c->kind == PY_tuple)
          for (PyDAST *e : c->children.values()) self(self, e);
        else
          classes.add(c);
      };
      flatten(flatten, pos_args[1]);
      if (pos_args[1]->kind == PY_tuple && classes.n != 1) {
        Vec<Sym *> tests;
        for (PyDAST *c : classes) {
          Sym *b = new_sym(ast);
          if1_send(if1, &ast->code, 4, 1, sym_primitive, make_symbol("isinstance"), obj_ast->rval,
                   getAST(c, ctx)->rval, b)->ast = ast;
          tests.add(b);
        }
        if (!tests.n) {  // isinstance(x, ()) is False
          ast->rval = new_sym(ast);
          if1_move(if1, &ast->code, sym_false, ast->rval, ast);
          return 1;
        }
        Sym *acc = tests.last();
        for (int i = tests.n - 2; i >= 0; i--) {
          Sym *r = new_sym(ast);
          if1_if(if1, &ast->code, nullptr, tests[i], nullptr, tests[i], nullptr, acc, r, ast);
          acc = r;
        }
        ast->rval = acc;
        ctx.bool_vals.set_add(ast->rval);
        return 1;
      }
      PycAST *cls_ast = getAST(classes.n == 1 ? classes[0] : pos_args[1], ctx);
      ast->rval = new_sym(ast);
      if1_send(if1, &ast->code, 4, 1, sym_primitive, make_symbol("isinstance"), obj_ast->rval, cls_ast->rval,
                ast->rval)->ast = ast;
      ctx.bool_vals.set_add(ast->rval);
      return 1;
    }
  }
  // open(path, mode) with a LITERAL, non-fstring mode string containing
  // 'b': lower to open_binary(path, mode) instead (__pyc__/07_file.py),
  // so `.read()` yields bytes -- matching CPython's real mode-dependent
  // open() typing. Resolved here, from the literal AST, rather than
  // inside a shared open()/__pyc_file__.read() body: FA doesn't split
  // calls to one function by a string CONSTANT's *value* (only by
  // type -- see the isinstance-in-except-clause comment above on
  // clone_for_constants' documented unreliability for exactly this
  // shape of problem), so a runtime `if 'b' in mode:` inside open()
  // would thread a str|bytes union into every caller instead of a
  // clean per-call-site type -- the exact bug class this whole bytes
  // effort exists to fix. A non-literal mode falls back to ordinary
  // open() (str); every real corpus open(...,'rb'/'wb') call site uses
  // a literal, so this covers all actual usage.
  if (f && f->name && !strcmp(f->name, "open")) {
    PycSymbol *open_sym = make_PycSymbol(ctx, "open", PYC_USE);
    if (open_sym && f == open_sym->sym) {
      PyDAST *mode_arg = nullptr;
      if (pos_args.n >= 2)
        mode_arg = pos_args[1];
      else
        for (int ki = 0; ki < kw_keys.n; ki++)
          if (kw_keys[ki]->str_val && !strcmp(kw_keys[ki]->str_val, "mode")) mode_arg = kw_vals[ki];
      bool is_binary = false;
      if (mode_arg && mode_arg->kind == PY_string && mode_arg->str_val) {
        bool is_raw, is_fstring, is_bytes;
        const char *s = skip_string_prefix(mode_arg->str_val, &is_raw, &is_fstring, &is_bytes);
        char q = *s;
        if (!is_fstring && (q == '\'' || q == '"')) {
          s++;
          const char *end = strchr(s, q);
          if (end)
            for (const char *p = s; p < end; p++)
              if (*p == 'b') { is_binary = true; break; }
        }
      }
      if (is_binary) {
        PycSymbol *open_bin_sym = make_PycSymbol(ctx, "open_binary", PYC_USE);
        if (!open_bin_sym) fail("'open_binary' not found (is __pyc__/07_file.py loaded?)");
        Code *send = if1_send1(if1, &ast->code, ast);
        if1_add_send_arg(if1, send, open_bin_sym->sym);
        for (auto a : pos_args.values()) if1_add_send_arg(if1, send, getAST(a, ctx)->rval);
        for (int ki = 0; ki < kw_vals.n; ki++)
          if1_add_send_arg(if1, send, getAST(kw_vals[ki], ctx)->rval, cannonicalize_string(kw_keys[ki]->str_val));
        ast->rval = new_sym(ast);
        if1_add_send_result(if1, send, ast->rval);
        // open_binary raises on a failed open, like open(). This intercept
        // returns before the ordinary call path's exception check, so
        // `open(path, 'rb')` inside a try never reached its handler. The
        // callee is resolved as that path resolves it: can_raise lives on
        // the def's internal fn Sym, not on the scope symbol bound to its
        // name (passing that one read can_raise = 0 and skipped the check).
        emit_exc_check(&ast->code, ast, ctx, resolve_plain_callee(open_bin_sym->sym, ctx));
        return 1;
      }
    }
  }
  // issue 025 "has no type" bucket: list(iterable) -- `list` is a
  // builtin primitive type with no __init__ that accepts an
  // iterable, so `list(range(n))` (collatz's first statement) fell
  // through to the generic constructor path and produced nothing.
  // Same shape as the str(x) intercept above: dispatch to a
  // __pyc_tolist__ method on the argument (defined on range / list /
  // tuple / str in the builtin module).
  if (f && pos_args.n == 1 && f->name && !strcmp(f->name, "list")) {
    PycSymbol *list_cls = make_PycSymbol(ctx, "list", PYC_USE);
    if (list_cls && f == list_cls->sym) {
      PycAST *a0 = getAST(pos_args[0], ctx);
      ast->rval = new_sym(ast);
      call_method(&ast->code, ast, a0->rval, make_symbol("__pyc_tolist__"), ast->rval, 0);
      // list(x) runs x's iteration, which can raise (a generator's body, a
      // user __next__), so it gets the check a call gets. Without it
      // `try: list(gen()) except ValueError:` returned the items before the
      // raise and reported the exception as unhandled later (issues/207).
      // The post-FA fold removes it where x cannot raise.
      emit_exc_check(&ast->code, ast, ctx);
      return 1;
    }
  }
  // tuple(iterable): a dynamic-length tuple cannot be a real pyc
  // tuple (fixed-arity structs -- the same constraint behind the
  // literal-only tuple +/* folding, issues/025 R1 item 4), so it
  // returns a LIST via the same __pyc_tolist__ dispatch as list().
  // Established compromise: zip/map/filter/enumerate/reversed
  // already return lists; indexing/iteration/len are identical,
  // printing/hashing differ. First users: genetic2's
  // `node.args = tuple([TreeNode() ...])`, chess's
  // `tuple(range(...))` board lines. (`tuple` resolves to the
  // ifa-core sym_tuple directly, unlike list's scoped class sym.)
  if (f == sym_tuple && pos_args.n == 1) {
    // issues/110: `tuple(iterable)` yields a real TUPLE via make_seq --
    // a tuple CreationSet with no fixed arity whose element comes from
    // the source. It used to call __pyc_tolist__ and return a LIST,
    // because a dynamic-length tuple was not representable before
    // ifa/issues/109 gave tuples an element sym.
    PycAST *a0 = getAST(pos_args[0], ctx);
    ast->rval = new_sym(ast);
    // make_seq is the default (issues/110); PYC_MAKESEQ=0 restores the
    // historical __pyc_tolist__ lowering, which returned a LIST -- a
    // deviation from CPython in every mode. Referenced by NAME, like
    // isinstance/merge_in and the other non-builtin-symbol primitives --
    // builtin_symbols.h entries must be bound from the builtin AST,
    // which a pyc-only primitive is not.
    static int makeseq = -1;
    if (makeseq < 0) {
      const char *v = getenv("PYC_MAKESEQ");
      makeseq = v ? atoi(v) : 1;
    }
    if (makeseq) {
      // Feed make_seq the list __pyc_seq_source__ yields rather than the
      // raw iterable: its constraint reads the source CreationSets'
      // per-index vars and generic element, which describes a list and
      // nothing else, so a string/set/dict/range source contributed
      // nothing and tuple("abc") silently yielded ().
      Sym *as_list = new_sym(ast);
      call_method(&ast->code, ast, a0->rval, make_symbol("__pyc_seq_source__"), as_list, 0);
      if1_send(if1, &ast->code, 4, 1, sym_primitive, make_symbol("make_seq"), sym_tuple, as_list, ast->rval)->ast =
          ast;
    }
    else
      call_method(&ast->code, ast, a0->rval, make_symbol("__pyc_tolist__"), ast->rval, 0);
    emit_exc_check(&ast->code, ast, ctx);  // as list(x) above
    return 1;
  }


  if (f && f->name && !strcmp(f->name, "set")) {
    PycSymbol *set_cls = make_PycSymbol(ctx, "set", PYC_USE);
    if (set_cls && f == set_cls->sym) {
      if (pos_args.n == 0) {
        ast->rval = emit_make_set(ctx, ast, &ast->code, set_cls->sym);
        return 1;
      }
      if (pos_args.n == 1) {
        PycAST *a0 = getAST(pos_args[0], ctx);
        PycSymbol *from_iter_fn = make_PycSymbol(ctx, "__pyc_set_from_iterable__", PYC_USE);
        if (!from_iter_fn) fail("'__pyc_set_from_iterable__' not found (is __pyc__/08_set.py loaded?)");
        Sym *set_inst = emit_make_set(ctx, ast, &ast->code, set_cls->sym);
        ast->rval = set_inst;
        Code *send = if1_send1(if1, &ast->code, ast);
        if1_add_send_arg(if1, send, from_iter_fn->sym);
        if1_add_send_arg(if1, send, set_inst);
        if1_add_send_arg(if1, send, a0->rval);
        Sym *ret = new_sym(ast);
        if1_add_send_result(if1, send, ret);
        emit_exc_check(&ast->code, ast, ctx);  // issues/272: as list(x)
        return 1;
      }
    }
  }
  if (f && f->name && !strcmp(f->name, "dict")) {
    PycSymbol *dict_cls = make_PycSymbol(ctx, "dict", PYC_USE);
    if (dict_cls && f == dict_cls->sym) {
      // issues/242: `dict(a=1)` and `dict(xs, a=1)` dropped the keywords.
      auto add_keywords = [&](Sym *d) {
        for (int i = 0; i < kw_keys.n; i++)
          call_method(&ast->code, ast, d, sym___setitem__, new_sym(ast), 2, make_string(kw_keys[i]->str_val),
                      getAST(kw_vals[i], ctx)->rval);
      };
      if (pos_args.n == 0) {
        ast->rval = emit_make_dict(ctx, ast, &ast->code, dict_cls->sym);
        add_keywords(ast->rval);
        return 1;
      }
      if (pos_args.n == 1) {
        PycAST *a0 = getAST(pos_args[0], ctx);
        PycSymbol *from_iter_fn = make_PycSymbol(ctx, "__pyc_dict_from_iterable__", PYC_USE);
        if (!from_iter_fn) fail("'__pyc_dict_from_iterable__' not found (is __pyc__/07_dict.py loaded?)");
        Sym *dict_inst = emit_make_dict(ctx, ast, &ast->code, dict_cls->sym);
        ast->rval = dict_inst;
        Code *send = if1_send1(if1, &ast->code, ast);
        if1_add_send_arg(if1, send, from_iter_fn->sym);
        if1_add_send_arg(if1, send, dict_inst);
        if1_add_send_arg(if1, send, a0->rval);
        Sym *ret = new_sym(ast);
        if1_add_send_result(if1, send, ret);
        emit_exc_check(&ast->code, ast, ctx);  // issues/272: as list(x)
        add_keywords(dict_inst);
        return 1;
      }
    }
  }
  // issues/022: zero-arg builtin-type constructor calls (int(), float(),
  // bool(), str(), list(), tuple()) all fail identically. Root cause: the
  // generic class-instantiation lowering (clone prototype + call __init__,
  // gen_class_pyda in python_ifa_build_syms.cc) only synthesizes a __new__
  // wrapper when `is_record` -- i.e. cls->type_kind == Type_RECORD. None of
  // these six qualify: int/float are Type_ALIAS (aliased to int64/float64,
  // see python_ifa_sym.cc), bool/list/tuple are ifa-core builtin primitive
  // types (new_builtin_primitive_type, ifa/if1/ast.cc), so none of them ever
  // get a __new__ candidate to dispatch a zero-arg call to. int/float
  // additionally get a __coerce__-based 1-arg conversion path (num_kind !=
  // IF1_NUM_KIND_NONE, same file), which is why e.g. int(5) already works
  // but int() doesn't. Confirmed dict()/set() (real Type_RECORD classes
  // with an explicit __init__, see issue 017) already work fine -- this is
  // specific to non-record builtin value/container types.
  //
  // Fix: synthesize each type's zero value directly here, reusing the exact
  // codegen an equivalent literal already produces (empty `[]`/`()` use the
  // "make" primitive with no element args -- reused as-is here rather than
  // returning a shared sym_empty_list/sym_empty_tuple singleton, which would
  // alias mutations across every `list()`/`tuple()` call site, the same
  // footgun issue 017 fixed for dict/set).
  if (f && pos_args.n == 0) {
    // int/float: unlike bool/list/tuple, `atom_ast->sym` for these names
    // does not resolve to the fixed ifa-core sym_int/sym_float globals --
    // class int/float get their own Sym via normal scope resolution when
    // __pyc__/02_numeric.py's `class int:`/`class float:` are processed, so
    // these need the same by-name lookup as str, not a direct pointer
    // comparison.
    if (f->name && !strcmp(f->name, "int")) {
      PycSymbol *int_cls = make_PycSymbol(ctx, "int", PYC_USE);
      if (int_cls && f == int_cls->sym) {
        Immediate imm;
        imm.v_int64 = 0;
        ast->rval = if1_const(if1, sym_int64, "0", &imm);
        return 1;
      }
    }
  }
  // int(x, base): a direct 2-arg call, e.g. int(hexStr, 16). Like the
  // zero-arg forms above, int is Type_ALIAS (not Type_RECORD, see the
  // comment above this function's `if (f && pos_args.n == 0)` block) so
  // it never gets a __new__/__init__ dispatch target. Dispatched on the
  // ARGUMENT, `x.__pyc_int_base__(base)`, so str and bytes each declare
  // their own C call: CPython accepts both, and a fixed `str` declaration
  // refused msp_ss's `int(l[1:3], 16)` on a bytes line (as ord(bytes) was,
  // 3fea46ac).
  // bool(x) is truthiness -- __bool__, else __len__ -- the protocol `if x:`
  // already lowers to (__pyc_to_bool__). It used to fall through to the
  // `__coerce__` conversion every numeric-kind class gets, a C cast, which
  // is right for numbers and None and wrong for everything else: bool([]),
  // bool({}) and bool(()) were True (a non-null pointer), bool("x") False,
  // and a user __bool__ / __len__ was never called. softrender's clipper
  // returns `bool(vertices)` and then indexed an empty list.
  if (f == sym_bool && pos_args.n == 1) {
    PycAST *a0 = getAST(pos_args[0], ctx);
    ast->rval = new_sym(ast);
    call_method(&ast->code, ast, a0->rval, sym___pyc_to_bool__, ast->rval, 0);
    emit_truth_check(&ast->code, ast, ctx);
    return 1;
  }
  if (f && f->name && !strcmp(f->name, "int") && pos_args.n == 2) {
    PycSymbol *int_cls = make_PycSymbol(ctx, "int", PYC_USE);
    if (int_cls && f == int_cls->sym) {
      PycAST *a0 = getAST(pos_args[0], ctx);
      PycAST *a1 = getAST(pos_args[1], ctx);
      ast->rval = new_sym(ast);
      call_method(&ast->code, ast, a0->rval, make_symbol("__pyc_int_base__"), ast->rval, 1, a1->rval);
      // issues/176: __pyc_int_base__ raises ValueError on an invalid
      // literal, and a builtin shortcut returns before the generic call
      // path's check (issues/175's gap, for this send).
      emit_exc_check(&ast->code, ast, ctx);
      return 1;
    }
  }
  if (f && pos_args.n == 0) {
    if (f->name && !strcmp(f->name, "float")) {
      PycSymbol *float_cls = make_PycSymbol(ctx, "float", PYC_USE);
      if (float_cls && f == float_cls->sym) {
        Immediate imm;
        imm.v_float64 = 0.0;
        ast->rval = if1_const(if1, sym_float64, "0", &imm);
        return 1;
      }
    }
    if (f == sym_bool) {
      ast->rval = sym_false;
      return 1;
    }
    if (f == sym_list) {
      ast->rval = new_sym(ast);
      if1_send(if1, &ast->code, 3, 1, sym_primitive, sym_make, sym_list, ast->rval)->ast = ast;
      return 1;
    }
    if (f == sym_tuple) {
      ast->rval = new_sym(ast);
      if1_send(if1, &ast->code, 3, 1, sym_primitive, sym_make, sym_tuple, ast->rval)->ast = ast;
      return 1;
    }
    if (f->name && !strcmp(f->name, "str")) {
      PycSymbol *str_cls = make_PycSymbol(ctx, "str", PYC_USE);
      if (str_cls && f == str_cls->sym) {
        ast->rval = make_string("");
        return 1;
      }
    }
  }
  if (!f || !builtin_functions.set_in(f)) return 0;
  if (f == sym_super) {
    if (!ctx.fun()) fail("super outside of function");
    PycAST *fun_ast = (PycAST *)ctx.fun()->ast;
    Vec<Sym *> fun_has;
    if (fun_ast->xpyd) {
      PyDAST *funcnode = fun_ast->xpyd;
      PyDAST *varargsl = nullptr;
      if (funcnode->kind == PY_funcdef && funcnode->children.n >= 2) {
        PyDAST *params = funcnode->children[1];
        if (params->children.n > 0) varargsl = params->children[0];
      }
      get_syms_args_pyda(fun_ast, varargsl, fun_has, ctx);
    }
    if (fun_has.n < 1 || !ctx.fun()->in || ctx.fun()->in->is_fun) fail("super outside of method");
    int n = pos_args.n;
    if (!n) {
      ast->rval = new_sym(ast);
      ast->rval->aspect = ctx.cls();
      super_aspect_syms.add(ast->rval);
      if (ctx.fun()->is_class_method) super_class_aspect_syms.add(ast->rval);
      // issues/193: `super()` is `super(__class__, <first argument>)`.
      // `ctx.fun()->self` is not that: it is null in an ordinary method.
      if1_move(if1, &ast->code, fun_has[0], ast->rval);
    } else if (n == 1) {
      PycAST *cls_ast = getAST(pos_args[0], ctx);
      if (!cls_ast->sym || cls_ast->sym->type_kind != Type_RECORD) fail("non-constant super() class");
      ast->rval = new_sym(ast);
      ast->rval->aspect = cls_ast->sym;
      super_aspect_syms.add(ast->rval);
      if (ctx.fun()->is_class_method) super_class_aspect_syms.add(ast->rval);
      if1_move(if1, &ast->code, fun_has[0], ast->rval);
    } else {
      if (n > 2) fail("bad number of arguments to builtin function 'super'");
      PycAST *a0 = getAST(pos_args[0], ctx);
      PycAST *a1 = getAST(pos_args[1], ctx);
      if (!a0->sym || a0->sym->type_kind != Type_RECORD) fail("non-constant super() class");
      ast->rval = new_sym(ast);
      ast->rval->aspect = a0->sym;
      super_aspect_syms.add(ast->rval);
      if (ctx.fun()->is_class_method) super_class_aspect_syms.add(ast->rval);
      if1_move(if1, &ast->code, a1->rval, ast->rval);
    }
  } else if (f == sym___pyc_symbol__) {
    if (pos_args.n != 1) fail("bad number of arguments to builtin function %s", f->name);
    PycAST *a0 = getAST(pos_args[0], ctx);
    if (a0->rval->type != sym_string || !a0->rval->constant)
      fail("string argument required for builtin function %s", f->name);
    ast->rval = make_symbol(a0->rval->constant);
  } else if (f == sym___pyc_clone_constants__) {
    if (pos_args.n != 1) fail("bad number of arguments to builtin function %s", f->name);
    PycAST *a0 = getAST(pos_args[0], ctx);
    ast->rval = a0->rval;
    // ifa/134: the single origin of the frontend's FORCED-SPLIT opt-in.
    // Marking a formal here sets Sym::clone_for_constants, which in turn
    // sets clone_methods_per_cs on the class, the __new__ wrapper and
    // __init__ (python_ifa_build_syms.cc), and those two flags gate 20
    // sites in fa.cc. PYC_NO_FORCED_SPLIT=1 turns the whole opt-in off in
    // one place, so what it buys can be measured -- the first step of
    // making these splits demand-driven instead of annotation-driven.
    static int off = -1;
    if (off < 0) off = getenv("PYC_NO_FORCED_SPLIT") ? atoi(getenv("PYC_NO_FORCED_SPLIT")) : 0;
    if (!off) ast->rval->clone_for_constants = 1;
  } else if (f == sym___pyc_new_instance__) {
    // __pyc_new_instance__(C): a new instance of the class C, without calling
    // C -- the clone of its prototype that C's __new__ wrapper starts from,
    // with no __init__. For library code whose class replaces its own call
    // with a meta __call__ (pyc_lib/enum.py), and so has no other way to
    // make an instance. C must name a class, statically.
    if (pos_args.n != 1) fail("bad number of arguments to builtin function %s", f->name);
    PycAST *a0 = getAST(pos_args[0], ctx);
    Sym *c = a0->sym;
    if (!c || c->type_kind != Type_RECORD || !c->self || c->is_vector)
      fail("error line %d: __pyc_new_instance__ takes a class, by name", ctx.lineno);
    ast->rval = new_sym(ast);
    Vec<cchar *> abstract;
    PyDAST *cdef = c->self->ast ? ((PycAST *)c->self->ast)->xpyd : nullptr;  // made at the class statement
    if (cdef && cdef->kind == PY_classdef) {
      // An abstract class raises what its constructor would (issues/256).
      Vec<Sym *> mro;
      c3_mro(c, mro);
      if (!mro.n) mro.add(c);
      pyc_abstract_methods(cdef, c, mro, abstract);
    }
    if (abstract.n) {
      PycSymbol *raiser = make_PycSymbol(ctx, "__pyc_abstract_instantiation__", PYC_USE);
      if1_send(if1, &ast->code, 2, 1, raiser->sym, make_string(pyc_abstract_message(c, abstract).c_str()), new_sym(ast))->ast = ast;
      emit_exc_check(&ast->code, ast, ctx);
    }
    if1_send(if1, &ast->code, 3, 1, sym_primitive, sym_clone, c->self, ast->rval)->ast = ast;
  } else if (f == sym___pyc_c_call__) {
    Code *send = if1_send1(if1, &ast->code, ast);
    if1_add_send_arg(if1, send, sym_primitive);
    if1_add_send_arg(if1, send, atom_ast->rval);
    for (auto a : pos_args.values()) if1_add_send_arg(if1, send, getAST(a, ctx)->rval);
    ast->rval = new_sym(ast);
    if1_add_send_result(if1, send, ast->rval);
    send->rvals.v[2]->is_fake = 1;
  } else if (f == sym___pyc_c_code__) {
    if (pos_args.n != 1) fail("bad number of arguments to builtin function %s", f->name);
    PycAST *a0 = getAST(pos_args[0], ctx);
    if (a0->rval->type != sym_string || !a0->rval->constant)
      fail("string argument required for builtin function %s", f->name);
    ctx.c_code.add(a0->rval->constant);
  } else if (f == sym___pyc_insert_c_code__ || f == sym___pyc_insert_c_header__ ||
             f == sym___pyc_include_c_header__) {
    if (pos_args.n != 1) fail("bad number of arguments to builtin function %s", f->name);
    PycAST *a0 = getAST(pos_args[0], ctx);
    if (a0->rval->type != sym_string || !a0->rval->constant)
      fail("string argument required for builtin function %s", f->name);
    cchar *file = a0->rval->constant;
    cchar *prefix = strrchr(ctx.mod->filename, '/');
    char path[PATH_MAX];
    cchar *pathname = 0;
    if (file[0] == '/' || !prefix)
      pathname = file;
    else {
      strcpy(path, ctx.mod->filename);
      strcpy(path + (prefix - ctx.mod->filename + 1), file);
      pathname = path;
    }
    if (f == sym___pyc_insert_c_code__)
      ctx.c_code.add((char *)read_file_to_string(pathname));
    else if (f == sym___pyc_insert_c_header__) {
      char code[PATH_MAX + 100];
      sprintf(code, "#include \"%s\"\n", pathname);
      ctx.c_code.add(strdup(code));
    } else {
      char cmd[PATH_MAX + 100];
      sprintf(cmd, "gcc -E %s", pathname);
      FILE *fp = popen(cmd, "r");
      if (!fp) fail("unable to include '%s'", pathname);
      pclose(fp);
      sprintf(cmd, "#include \"%s\"\n", pathname);
    }
  } else if (f == sym_print) {
    // Python 3 print(*args, sep=' ', end='\n', file=None, flush=False).
    //
    // The keyword arguments used to be DROPPED -- this branch only ever
    // looked at pos_args -- so `print(x, file=f)` wrote x to STDOUT and
    // left the file empty, silently and with no warning.
    // shedskin_examples/hq2x writes its entire PPM that way: its output
    // went to the terminal (1.4MB of it) and randam2.ppm came out empty,
    // while the compile reported nothing at all.
    //
    // The caller has already built AND gen'd every positional and keyword
    // value, in source order, so the rvals can be read straight off.
    PyDAST *sep_node = nullptr, *end_node = nullptr, *file_node = nullptr;
    for (int ki = 0; ki < kw_keys.n; ki++) {
      cchar *k = kw_keys[ki]->str_val;
      if (!k) continue;
      if (!strcmp(k, "sep")) sep_node = kw_vals[ki];
      else if (!strcmp(k, "end")) end_node = kw_vals[ki];
      else if (!strcmp(k, "file")) file_node = kw_vals[ki];
      else if (!strcmp(k, "flush")) continue;  // nothing is buffered to flush
      else fail("error line %d: print() got an unexpected keyword argument '%s'", ctx.lineno, k);
    }
    Sym *sep = sep_node ? getAST(sep_node, ctx)->rval : make_string(" ");
    Sym *fileval = file_node ? getAST(file_node, ctx)->rval : nullptr;
    // One emitter for both destinations: the primitive `write` for
    // stdout, `file.write(s)` for an explicit file= (__pyc__/07_file.py
    // gives every file object a write method).
    auto emit_write = [&](Sym *v) {
      if (fileval)
        call_method(&ast->code, ast, fileval, make_symbol("write"), new_sym(ast), 1, v);
      else
        if1_send(if1, &ast->code, 3, 1, sym_primitive, sym_write, v, new_sym(ast))->ast = ast;
    };
    for (int i = 0; i < pos_args.n; i++) {
      PycAST *a = getAST(pos_args[i], ctx);
      if (i) emit_write(sep);
      Sym *t = new_sym(ast);
      call_method(&ast->code, ast, a->rval, sym___str__, t, 0);
      emit_text_check(&ast->code, ast, ctx);
      emit_write(t);
    }
    if (end_node)
      emit_write(getAST(end_node, ctx)->rval);
    else if (fileval)
      emit_write(make_string("\n"));
    else
      if1_send(if1, &ast->code, 2, 1, sym_primitive, sym_writeln, new_sym(ast))->ast = ast;
    ast->rval = sym_nil;
  } else
    fail("unimplemented builtin '%s'", f->name);
  return 1;
}

// issues/182: the dict a `**kw` formal receives, built in a signature
// wrapper (python_ifa_sym.cc) from the keywords no formal is named for.
Sym *emit_kwargs_dict(PycCompiler &ctx, PycAST *ast, Code **code, Vec<cchar *> &names, Vec<Sym *> &vals) {
  if (!ctx.kwargs_dict_cls) fail("'dict' type not found for a **kwargs parameter (is __pyc__/07_dict.py loaded?)");
  Sym *d = emit_make_dict(ctx, ast, code, ctx.kwargs_dict_cls);
  for (int i = 0; i < names.n; i++)
    call_method(code, ast, d, sym___setitem__, new_sym(ast), 2, make_string(names[i]), vals[i]);
  return d;
}

// Like call_method, but takes a runtime-determined argument list rather
// than a fixed C varargs count -- needed because a dict comprehension's
// accumulator call (__setitem__) takes two produced values (key, value)
// where a list/set comprehension's (append/add) takes one.
static void call_method_v(Code **code, PycAST *ast, Sym *o, Sym *m, Sym *r, Vec<Sym *> &args) {
  Sym *t = new_sym(ast);
  Code *method = if1_send(if1, code, 4, 1, sym_operator, o, sym_period, m, t);
  method->ast = ast;
  method->partial = Partial_OK;
  Code *send = if1_send(if1, code, 1, 1, t, r);
  send->ast = ast;
  for (Sym *v : args.values()) if1_add_send_arg(if1, send, v ? v : sym_nil);
}

static bool in_boolean_context(PyDAST *nn) {
  for (PyDAST *p = nn->parent; p; nn = p, p = p->parent) {
    if ((p->kind == PY_if_stmt || p->kind == PY_while_stmt || p->kind == PY_elif_clause ||
         p->kind == PY_list_if || p->kind == PY_comp_if || p->kind == PY_assert_stmt) &&
        p->children.n && p->children[0] == nn)
      return true;
    if (p->kind == PY_case_guard && p->children.n && p->children.last() == nn)
      return true;
    if (p->kind == PY_ternary && p->children.n >= 2 && p->children[1] == nn)
      return true;
    if (p->kind == PY_bool_not) return true;
    if (p->kind == PY_bool_and || p->kind == PY_bool_or) continue;
    return false;
  }
  return false;
}

// Is this expression's VALUE already a real bool, so the
// `__pyc_to_bool__` coercion at a branch is redundant? Only answer yes
// when the LOWERING below provably yields one for any operand -- a
// wrong yes feeds a non-bool straight to `if1_if_goto`, which requires
// a real bool, and the program stops typing.
//
// `PY_compare` is NOT such a case in general, though it reads like one.
// CPython lets `__eq__`/`__lt__`/`__contains__` return anything, and
// `if a == b:` then truth-tests whatever came back -- a class whose
// `__eq__` returns `self.v - o.v` is legal, and pyc used to compile it
// and print CPython's answer. Claiming every comparison is boolean
// rejected it with "illegal primitive argument type expression
// illegal: int64". So only the ops whose lowering in `PY_compare`
// below bypasses the user's method entirely qualify:
//
//   - `is` / `is not`         -> prim_is (+ `__not__`), never a method
//   - `== None` / `!= None`   -> prim_isinstance against nil_type
//
// Everything else -- ordering, `==`/`!=` between two objects, `in` /
// `not in` (a `__contains__` dispatch), and any CHAINED comparison,
// whose result is the last link's raw value -- keeps its coercion.
static bool compare_is_provably_bool(PyDAST *n) {
  if (n->children.n != 3) return false;  // chained: result is the last link's value
  PyDAST *op = n->children[1];
  if (!op) return false;
  if (op->op == PY_CMP_IS || op->op == PY_CMP_IS_NOT) return true;
  if (op->op == PY_CMP_EQ || op->op == PY_CMP_NE) {
    // The None-literal lowering only fires when exactly one side is None.
    auto is_none = [](PyDAST *c) { return c && c->kind == PY_name && c->str_val && !strcmp(c->str_val, "None"); };
    bool l = is_none(n->children[0]), r = is_none(n->children[2]);
    return l != r;
  }
  return false;
}

static bool is_boolean_expr(PyDAST *n) {
  if (!n) return false;
  if (n->kind == PY_bool_not) return true;  // lowers to __not__, always bool
  if (n->kind == PY_compare) return compare_is_provably_bool(n);
  if (n->kind == PY_bool_and || n->kind == PY_bool_or) {
    // In boolean context the and/or lowering itself produces a bool:
    // every operand it keeps goes through this same predicate or through
    // __pyc_to_bool__, and each short-circuit arm moves sym_true/false.
    return in_boolean_context(n);
  }
  if (n->kind == PY_name && n->str_val) {
    // True/False are keywords in Python 3, so no user binding can shadow
    // them -- this is matching the language, not analysing by name.
    if (!strcmp(n->str_val, "True") || !strcmp(n->str_val, "False")) return true;
  }
  return false;
}

// Whether the built expression `n` holds a bool already, so a test on it needs
// no `__pyc_to_bool__`: by its form, or because what built it said so
// (ctx.bool_vals). The call is not only wasted. `bool.__pyc_to_bool__` is one
// contour for the program until it splits per constant, so a test on the
// constant False came back `bool`, and the body CPython never runs was
// analysed for the first passes (ifa/224).
static bool holds_bool(PyDAST *n, PycCompiler &ctx) {
  return is_boolean_expr(n) || (n && ctx.bool_vals.set_in(getAST(n, ctx)->rval));
}

// Build list/set/dict comprehension for pyda path. `elts` holds the
// expression(s) produced each iteration: one (the element) for list/set
// comprehensions, two (key, value) for dict comprehensions. `accum_method`
// is the method called on `ast->rval` (the already-created accumulator
// instance) with `elts`' values as arguments: sym_append for a list
// comprehension, "add" for a set comprehension, "__setitem__" for a dict
// comprehension. Defaults to sym_append so the existing PY_listcomp call
// site doesn't need to change.
static void build_list_comp_pyda(PyDAST *list_for, Vec<PyDAST *> &elts, PycAST *ast, Code **code, PycCompiler &ctx,
                                  Sym *accum_method = sym_append);

static void build_test_pyda(PyDAST *n, PycAST *ast, Code **code, Label *yes, Label *no, PycCompiler &ctx);

static void build_list_comp_inner_pyda(PyDAST *iter_node, Vec<PyDAST *> &elts, PycAST *ast, Code **code,
                                        PycCompiler &ctx, Sym *accum_method) {
  if (!iter_node) {
    // Base case: emit the produced value(s) and accumulate them.
    Vec<Sym *> args;
    for (auto elt : elts.values()) {
      build_if1_pyda(elt, ctx);
      PycAST *elt_ast = getAST(elt, ctx);
      if1_gen(if1, code, elt_ast->code);
      args.add(elt_ast->rval);
    }
    Sym *new_val = new_sym(ast);
    call_method_v(code, ast, ast->rval, accum_method, new_val, args);
    if (accum_method != sym_append) emit_hash_check(code, ast, ctx);
    // Feed the accumulator method's RESULT back into the accumulator.
    //
    // At runtime this is a no-op: `_CG_list_resize_internal` always
    // `return l1` after rewriting l1's header in place, and `set.add` /
    // `dict.__setitem__` both `return self`. Its whole job is to be a
    // DURABLE flow edge for the analysis (ifa notes on snapshot-vs-edge
    // constraints) -- `append`'s own `merge_in(self, self)` only reaches
    // the result through `flow_vars`, which is not enough on the final
    // pass.
    //
    // Removing it was tried and reverted. It severs one of the two paths
    // by which a MERGED element channel reaches an accumulator (the
    // return; the other is the element write through the shared receiver
    // CS), so it silenced `plcfrs`' Terminal-in-chart union -- but that
    // is the symptom, not the confluence. The confluence is that every
    // comprehension accumulator shares ONE `list.append` EntrySet (see
    // fa.cc's csdefsplit "1 group: every creation point on the same
    // assign sets" note), and the fix for that is to SPLIT it, which is
    // what `PYC_ESBLOCK` does. Without this edge `sudoku2` loses the
    // constraint that keeps its `__starttime` field from surfacing as a
    // temporal {int64, float64}, and stops compiling.
    if1_move(if1, code, new_val, ast->rval, ast);
    return;
  }
  if (iter_node->kind == PY_list_for || iter_node->kind == PY_comp_for) {
    build_list_comp_pyda(iter_node, elts, ast, code, ctx, accum_method);
  } else if (iter_node->kind == PY_list_if || iter_node->kind == PY_comp_if) {
    // PY_list_if / PY_comp_if: children = [test, list_iter?]
    Label *keep = if1_alloc_label(if1), *short_circuit = if1_alloc_label(if1);
    build_test_pyda(iter_node->children[0], ast, code, keep, short_circuit, ctx);
    if1_label(if1, code, ast, keep);
    PyDAST *next_iter = (iter_node->children.n > 1) ? iter_node->children[1] : nullptr;
    build_list_comp_inner_pyda(next_iter, elts, ast, code, ctx, accum_method);
    if1_label(if1, code, ast, short_circuit);
  }
}

static void build_list_comp_pyda(PyDAST *list_for, Vec<PyDAST *> &elts, PycAST *ast, Code **code, PycCompiler &ctx,
                                  Sym *accum_method) {
  // list_for/comp_for: children = [target_exprlist, iter_testlist, list_iter?]
  PyDAST *target = list_for->children[0];
  PyDAST *iter_expr = list_for->children[1];
  PyDAST *next_iter = (list_for->children.n > 2) ? list_for->children[2] : nullptr;
  // Get target AST from build_syms
  PycAST *t = getAST(target, ctx);
  build_if1_pyda(iter_expr, ctx);
  PycAST *i_ast = getAST(iter_expr, ctx);
  Code *before = 0, *cond = 0, *body = 0, *next = 0;
  Sym *iter = new_sym(ast), *cond_var = new_sym(ast), *tmp = new_sym(ast);
  if1_gen(if1, &before, i_ast->code);
  if1_send(if1, &before, 2, 1, sym___iter__, i_ast->rval, iter)->ast = ast;
  emit_exc_check(&before, ast, ctx);
  // issues/116: an iterator advance is a CALL, so it needs the same
  // post-call pending-exception check every other call site gets.
  // Without these two, ANY exception raised while advancing an
  // iterator is silently swallowed by the loop: a generator body that
  // raises reported "Unhandled exception" instead of reaching the
  // enclosing `try` (pre-existing, independent of this issue), and a
  // __pyc_iterator__-bridged class whose __next__ raises something
  // other than StopIteration looped forever re-serving its last
  // peeked value. Both calls need one -- the bridge propagates out of
  // __pyc_more__, a generator out of __next__.
  call_method(&cond, ast, iter, sym___pyc_more__, cond_var, 0);
  emit_exc_check(&cond, ast, ctx);
  call_method(&body, ast, iter, sym___next__, tmp, 0);
  emit_exc_check(&body, ast, ctx);
  // General target path: handles `[... for (i, c) in zip(...)]`
  // tuple unpacking, same as PY_for_stmt (issue 025 "has no type"
  // bucket -- collatz line 39). The old raw move into t->sym was
  // null for tuple targets; the old `if1_gen(t->code)` for a tuple
  // target emitted a spurious make-tuple over unbound names (the
  // non-tuple branch of emit_assign_to_target still gens a->code).
  (void)t;
  emit_assign_to_target(target, tmp, &body, ast, ctx);
  build_list_comp_inner_pyda(next_iter, elts, ast, &body, ctx, accum_method);
  if1_loop(if1, code, if1_alloc_label(if1), if1_alloc_label(if1), cond_var, before, cond, next, body, ast);
}

// The statements of a suite, in order; their code goes to `code` if given.
static void build_if1_statements(PyDAST *suite, PycCompiler &ctx, Code **code = nullptr) {
  for (int i = 0; i < suite->children.n; i++) {
    build_if1_pyda(suite->children[i], ctx);
    if (code) if1_gen(if1, code, getAST(suite->children[i], ctx)->code);
    pyc_reuse_field_loads_after(suite, i, ctx);
  }
}
// Helper: build IF1 code for a suite-or-statement child.
// The grammar's 'suite' alternative may be a PY_suite node (multi-statement)
// or a direct statement node (single-statement, e.g. "if x: break").
static void build_if1_suite_pyda(PyDAST *node, Code **code, PycCompiler &ctx) {
  if (node->kind == PY_suite) {
    build_if1_statements(node, ctx, code);
  } else {
    build_if1_pyda(node, ctx);
    if1_gen(if1, code, getAST(node, ctx)->code);
  }
}

// Re-enter function scope (used in build_if1 pass for funcdef/classdef)
static void reenter_scope_pyda(PyDAST *n, PycCompiler &ctx) {
  ctx.node = n;
  PycScope *c = ctx.saved_scopes.get(n);
  assert(c);
  ctx.scope_stack.add(c);
  TEST_SCOPE printf("enter scope level %d\n", ctx.scope_stack.n);
}

// Helper: build if-else chain for PY_if_stmt
// ifa/177: REUSE A GUARD'S LOAD OF A MODULE VARIABLE IN ITS TRUE BRANCH.
//
// A module-level data variable is a memory cell: each read loads it into a
// fresh temp (ifa/issues/031). FA narrows the operand of an `isinstance` /
// `is None` guard, which is the temp the guard loaded, so a later read in
// the branch loaded the unnarrowed cell again. `if isinstance(x, A):
// x.f = 4` then wrote `f` on `{A, B}` and gave `B` a field it never has.
// A function local has one SSU name and narrows fine.
//
// So reuse the guard's load in the branch. That is plain redundant-load
// elimination, sound whenever nothing can store the cell in between:
//   - the load must run whenever the condition does: not under the right
//     operand of `and` / `or`, a ternary, or a later link of a chained
//     comparison;
//   - no function may declare the variable `global` (a call could then
//     store it, and almost anything is a call);
//   - nothing in the condition or the branch may store or delete it. Any
//     node that mentions the name other than a plain read of this variable
//     counts, which over-approximates (an attribute named `x` kills too)
//     and so is safe. Loops make a whole-branch scan necessary: a store
//     late in a loop body reaches an earlier read on the next iteration.
// A module-attribute store (`m.x = v`) could only reach the module's own
// top-level code through a circular import.
static void unconditional_module_loads(PyDAST *n, PycCompiler &ctx, Vec<PyDAST *> &out) {
  if (!n) return;
  switch (n->kind) {
    case PY_name: {
      PycAST *a = getAST(n, ctx);
      if (n->ctx == PY_LOAD && a->sym && a->rval && a->rval != a->sym && is_module_data_var(a->sym)) out.add(n);
      return;
    }
    case PY_bool_and:
    case PY_bool_or:
      if (n->children.n) unconditional_module_loads(n->children[0], ctx, out);
      return;
    case PY_compare:
      if (n->children.n >= 3) {
        unconditional_module_loads(n->children[0], ctx, out);
        unconditional_module_loads(n->children[2], ctx, out);
      }
      return;
    case PY_bool_not:
    case PY_power:
    case PY_call:
    case PY_arglist:
    case PY_keyword_arg:
    case PY_binop:
    case PY_testlist:
      for (auto c : n->children.values()) unconditional_module_loads(c, ctx, out);
      return;
    default:
      return;  // anything else may not evaluate every operand
  }
}
static bool mentions_other_than_read(PyDAST *n, Sym *var, cchar *name, PycCompiler &ctx) {
  if (!n) return false;
  if (n->str_val && name && !strcmp(n->str_val, name)) {
    PycAST *a = n->kind == PY_name && n->ctx == PY_LOAD ? getAST(n, ctx) : nullptr;
    if (!a || a->sym != var) return true;
  }
  for (auto c : n->children.values())
    if (mentions_other_than_read(c, var, name, ctx)) return true;
  return false;
}
// After `src` is lowered and before the code in `region` is: push reuses of
// src's unconditional loads for the reads in `region`. Returns how many were
// pushed, for guard_reuse_end. `region` is an `if`'s branch (ifa/177) or the
// later operands of a short-circuit `and` / `or` (ifa/216).
static int reuse_loads_begin(PyDAST *src, Vec<PyDAST *> &region, PycCompiler &ctx) {
  static int enabled = -1;
  if (enabled < 0) { const char *v = getenv("PYC_GUARDREUSE"); enabled = v ? atoi(v) : 1; }
  if (!enabled) return 0;
  Vec<PyDAST *> loads;
  unconditional_module_loads(src, ctx, loads);
  int pushed = 0;
  Vec<Sym *> done;
  for (PyDAST *ln : loads) {
    PycAST *a = getAST(ln, ctx);
    Sym *var = a->sym;
    if (done.set_in(var)) continue;
    done.set_add(var);
    if (ctx.globals_declared_in_functions.set_in(var)) continue;
    bool killed = false;
    for (PyDAST *r : region)
      if (mentions_other_than_read(r, var, ln->str_val, ctx)) killed = true;
    if (killed) continue;
    // ...and a store inside `src` itself, after the load (`:=`).
    bool src_store = false;
    std::function<void(PyDAST *)> scan = [&](PyDAST *c) {
      if (!c || src_store) return;
      if (c->kind == PY_name && c->ctx != PY_LOAD && c->str_val && !strcmp(c->str_val, ln->str_val)) src_store = true;
      for (auto cc : c->children.values()) scan(cc);
    };
    scan(src);
    if (src_store) continue;
    ctx.reuse_var.add(var);
    ctx.reuse_temp.add(a->rval);
    ctx.reuse_scope.add(ctx.scope_stack.last());
    ++pushed;
  }
  return pushed;
}
static int guard_reuse_begin(PyDAST *cond, PyDAST *suite, PycCompiler &ctx) {
  Vec<PyDAST *> region;
  region.add(suite);
  pyc_reuse_field_loads(cond, true, region, false, ctx);
  return reuse_loads_begin(cond, region, ctx);
}
static void guard_reuse_end(int pushed, PycCompiler &ctx) {
  ctx.reuse_var.n -= pushed;
  ctx.reuse_temp.n -= pushed;
  ctx.reuse_scope.n -= pushed;
}

// Lower `n` as a test: go to `yes` when it is true and to `no` when it is
// false. An `and` / `or` branches at each operand, as CPython compiles it.
// Merging the operands into one bool and testing that loses what each operand
// established about its variable: after `while isinstance(x, A) and p:` the
// body saw every class x can hold. `not` over an `and` / `or` swaps the
// targets; any other `not` is a leaf, whose __not__ the analysis sees through.
// `hasattr(o, "P")` with a property name P branches too (emit_attr_test).
static bool is_property_test(PyDAST *n) {
  if (n->kind != PY_power || n->children.n != 2 || n->children[0]->kind != PY_name || !n->children[0]->str_val ||
      strcmp(n->children[0]->str_val, "hasattr") || n->children[1]->kind != PY_call || !n->children[1]->children.n)
    return false;
  PyDAST *args = n->children[1]->children[0];
  if (args->children.n != 2 || args->children[1]->kind == PY_keyword_arg) return false;
  return true;
}
static bool is_short_circuit(PyDAST *n) {
  while (n->kind == PY_bool_not && n->children.n) n = n->children[0];
  if (is_property_test(n)) return true;
  return n->kind == PY_bool_and || n->kind == PY_bool_or;
}
static void build_test_pyda(PyDAST *n, PycAST *ast, Code **code, Label *yes, Label *no, PycCompiler &ctx) {
  if (is_short_circuit(n) && n->kind != PY_power) {
    if (n->kind == PY_bool_not) return build_test_pyda(n->children[0], ast, code, no, yes, ctx);
    bool is_and = n->kind == PY_bool_and;
    int reused = 0, nc = n->children.n;
    for (int i = 0; i < nc - 1; i++) {
      Label *next = if1_alloc_label(if1);
      build_test_pyda(n->children[i], ast, code, is_and ? next : yes, is_and ? no : next, ctx);
      if1_label(if1, code, ast, next);
      Vec<PyDAST *> later;  // ifa/216: a later operand reuses this one's loads
      for (int j = i + 1; j < nc; j++) later.add(n->children[j]);
      reused += reuse_loads_begin(n->children[i], later, ctx);
      pyc_reuse_field_loads(n->children[i], is_and, later, true, ctx);
    }
    build_test_pyda(n->children[nc - 1], ast, code, yes, no, ctx);
    guard_reuse_end(reused, ctx);
    return;
  }
  build_if1_pyda(n, ctx);
  PycAST *v = getAST(n, ctx);
  if (v->test_code) {
    if1_gen(if1, code, v->test_code);
    if1_label(if1, code, ast, v->test_yes);
    if1_goto(if1, code, yes)->ast = ast;
    if1_label(if1, code, ast, v->test_no);
    if1_goto(if1, code, no)->ast = ast;
    return;
  }
  if1_gen(if1, code, v->code);
  Sym *t = v->rval;
  if (!holds_bool(n, ctx)) {
    t = new_sym(ast);
    call_method(code, ast, v->rval, sym___pyc_to_bool__, t, 0);
    emit_truth_check(code, ast, ctx);
  }
  Code *ifcode = if1_if_goto(if1, code, t, ast);
  if1_if_label_true(if1, ifcode, yes);
  if1_if_label_false(if1, ifcode, no);
}

// `if cond: suite` / `else: chain`, appended to `code`.
static void build_if_arm_pyda(PyDAST *cond, PyDAST *suite, Code *chain, PycAST *ast, Code **code, PycCompiler &ctx) {
  Label *yes = if1_alloc_label(if1), *no = if1_alloc_label(if1);
  build_test_pyda(cond, ast, code, yes, no, ctx);
  if1_label(if1, code, ast, yes);
  int reuse = guard_reuse_begin(cond, suite, ctx);
  build_if1_suite_pyda(suite, code, ctx);
  guard_reuse_end(reuse, ctx);
  Code *skip = chain ? if1_goto(if1, code) : nullptr;
  if (skip) skip->ast = ast;
  if1_label(if1, code, ast, no);
  if (chain) {
    if1_gen(if1, code, chain);
    if1_set_goto(if1, skip, if1_label(if1, code, ast));
  }
}

static void build_if_pyda(PyDAST *n, PycAST *ast, PycCompiler &ctx) {
  // n is PY_if_stmt: children = [cond, suite, elif1, elif2, ..., else?]
  // Build elif/else chain inside-out: process from innermost (last) to outermost.
  // This ensures each elif's internal goto jumps past the entire remaining chain.

  // Find else_clause (last child if it's PY_else_clause)
  int last = n->children.n - 1;
  Code *chain = 0;  // the accumulated else chain (starts with innermost else)
  if (last >= 2 && n->children[last]->kind == PY_else_clause) {
    build_if1_suite_pyda(n->children[last]->children[0], &chain, ctx);
    last--;
  }
  // Wrap elifs around chain from innermost to outermost
  for (int i = last; i >= 2; i--) {
    PyDAST *child = n->children[i];
    if (child->kind != PY_elif_clause) continue;
    PycAST *elif_ast = getAST(child, ctx);
    PyDAST *elif_cond = child->children[0];
    PyDAST *elif_suite = child->children[1];
    Code *elif_chain = 0;
    build_if_arm_pyda(elif_cond, elif_suite, chain, elif_ast, &elif_chain, ctx);
    chain = elif_chain;
  }
  // Build outer if
  build_if_arm_pyda(n->children[0], n->children[1], chain, ast, &ast->code, ctx);
}

// Flatten a left-folded PY_binop('|') tree (python.g's
// build_binop_list produces `((1 | 2) | 3)` for `1 | 2 | 3`) into
// its leaf patterns, in source (left-to-right) order.
static void flatten_or_pattern(PyDAST *n, Vec<PyDAST *> &out) {
  if (n->kind == PY_binop && n->op == PY_OP_BITOR) {
    flatten_or_pattern(n->children[0], out);
    flatten_or_pattern(n->children[1], out);
  } else {
    out.add(n);
  }
}

// A case_block's optional guard (`case PATTERN if test:`) shows up
// as a PY_case_guard child somewhere among CASE_KW/pattern/suite --
// found by kind, not position, since this codebase's PyDAST child
// indexing for case_block is already order-fragile (see the
// children.n == 3 / >= 4 / else dance in build_match_pyda) and a
// guard shifts child counts around further.
static PyDAST *find_case_guard(PyDAST *case_block) {
  for (auto c : case_block->children.values())
    if (c && c->kind == PY_case_guard) return c;
  return nullptr;
}

// Evaluate a case_guard's `if test` condition (python.g:
// `case_guard: 'if' test`) into a boolean Sym, appending its code
// to *code. Returns nullptr if there's no guard, so callers can
// treat "no guard" and "guard present" uniformly by just checking
// the return value.
static Sym *eval_case_guard(PyDAST *guard, Code **code, PycAST *case_ast, PycCompiler &ctx) {
  if (!guard || !guard->children.n) return nullptr;
  PyDAST *cond = guard->children[guard->children.n - 1];
  build_if1_pyda(cond, ctx);
  PycAST *cond_ast = getAST(cond, ctx);
  if1_gen(if1, code, cond_ast->code);
  Sym *guard_bool;
  if (holds_bool(cond, ctx)) {
    guard_bool = cond_ast->rval;
  } else {
    guard_bool = new_sym(case_ast);
    call_method(code, case_ast, cond_ast->rval, sym___pyc_to_bool__, guard_bool, 0);
    emit_truth_check(code, case_ast, ctx);
  }
  return guard_bool;
}

// Classify a PY_number pattern node as int or float, mirroring
// make_num_pyda's own classification exactly (duplicated rather than
// factored out: make_num_pyda returns an already-built Sym, not a
// yes/no answer, and this needs the answer before deciding whether to
// build an isinstance narrowing around the literal-pattern comparison
// at all). A literal pattern needs to know which builtin class
// ("int" vs "float") to narrow the subject to -- see the literal
// fallback's comment in build_pattern_match.
static bool number_pattern_is_float(PyDAST *n) {
  if (n->is_int) return false;
  cchar *s = n->str_val ? n->str_val : "0";
  if (has_int_literal_base_prefix(s)) return false;
  for (cchar *p = s; *p; p++)
    if (*p == '.' || *p == 'e' || *p == 'E' || *p == 'j' || *p == 'J') return true;
  return false;
}

// Resolve a global name (a builtin class like "list"/"tuple") the
// same way an ordinary PY_name reference to it would -- via the
// normal scope-lookup machinery (find_PycSymbol, via
// make_PycSymbol's PYC_USE path), just invoked directly by string
// instead of parsing a PY_name node. Needed by sequence-pattern
// matching, which has to reference `list`'s class Sym for an
// isinstance check with no corresponding source-text token to hang
// a real AST node off of.
static Sym *resolve_global_class(cchar *name, PycCompiler &ctx) {
  PycSymbol *s = make_PycSymbol(ctx, name, PYC_USE);
  if (!s) fail("error line %d: cannot resolve builtin '%s' needed for pattern matching", ctx.lineno, name);
  return s->sym;
}

// Raw `sym_primitive` isinstance send -- the same shape issue 011
// uses for `except X:` clause dispatch (see the "Raw sym_primitive
// isinstance send" comment further down in this file), NOT the
// ordinary-call form that routes through __pyc__/05_builtins.py's
// `isinstance()` wrapper. That wrapper form was tried first here and
// found to reproduce issue 011's bug class: once a match statement
// checks more than one distinct class this way, FA generalizes the
// shared wrapper into ONE polymorphic clone taking a runtime class
// value, rather than a separate monomorphic clone per call site --
// silently corrupting which class is even being asked about (see
// ifa/issues/060-none-branch-dropped-mixed-with-literal-bool-sequence.md
// for the full trace). The raw form keeps the class arg a genuine
// compile-time constant at this exact call site, never shared with
// any other isinstance check in the program, matching cg.cc's/
// cg_emit_llvm.cc's isinstance codegen (which reads the class arg's
// Sym identity directly, not its runtime value). Verified this also
// composes fine with bool.__and__/__or__ (sequence-pattern matching's
// `isinstance(x, list) or isinstance(x, tuple)`, including with
// actual tuple subjects) despite an earlier, now-stale comment here
// claiming the raw form broke that composition with "illegal call
// argument" FA errors -- not reproduced.
static Sym *build_isinstance_call(Sym *obj, Sym *cls, Code **code, PycAST *case_ast, PycCompiler &ctx) {
  Sym *result = new_sym(case_ast);
  if1_send(if1, code, 4, 1, sym_primitive, make_symbol("isinstance"), obj, cls, result)->ast = case_ast;
  return result;
}

// ---- issue 011: exception handling (option C) ----
//
// The whole mechanism is expressed in ordinary IF1 -- a
// builtin-module global slot (`__pyc_exc__`, __pyc__/08_exception.py)
// plus labels/gotos/isinstance -- so FA, SSU, the splitter, and BOTH
// backends handle it with no new IR concept or emitter change.
// `raise` stores the exception object into the slot and jumps; every
// user call is followed (only when pyc_program_has_raise) by
// `if __pyc_exc__ is not None: goto <transfer>`, which is how an
// exception unwinds through intermediate frames: the raising callee
// returns via its return label WITHOUT touching its return variable,
// and each caller's post-call check re-routes before the dead result
// is used.

static Sym *exc_slot(PycCompiler &ctx) {
  PycSymbol *g = make_PycSymbol(ctx, "__pyc_exc__", PYC_USE);
  if (!g) fail("error line %d, builtin __pyc_exc__ not found", ctx.lineno);
  return g->sym;
}

// Where a pending exception transfers to from this lexical point:
// the innermost same-function try's dispatch block, else the
// function's return label (the caller's post-call check continues
// the unwind), else the module's lazily-created unhandled block.
// Null => no legal goto target (class body, lambda): callers skip
// the check or fail.
static Label *exc_transfer_target(PycCompiler &ctx) {
  if (ctx.try_stack.n && ctx.try_stack.last().fun == ctx.fun()) return ctx.try_stack.last().dispatch;
  if (ctx.fun()) return ctx.lreturn();
  if (ctx.code_scope() == ctx.scope_stack[0]) {  // module toplevel (issues/272: or a comprehension there)
    if (!ctx.module_unhandled) ctx.module_unhandled = if1_alloc_label(if1);
    return ctx.module_unhandled;
  }
  return nullptr;
}

// Jump to an exception-transfer target. fn->ret is left UNDEFINED on
// this edge when it targets this function's own return label AND
// the function has (so far, in build order) at least one explicit
// `return`: the escaping value is dead regardless (every caller
// checks the slot before ever reading a returned value), and adding
// a def here would manufacture a real {result, nil} union that FA
// dutifully propagates -- a caller's own `print(f())`-style use can
// then fail to find a live dispatch match (why this isn't
// unconditional). But `reply` reads fn->ret unconditionally right
// after the label, so a function whose ENTIRE body raises (no
// `return` ANYWHERE, e.g. __pyc_assert_fail__) leaves fn->ret with
// ZERO reaching defs when this is left undefined too -- an
// untraceable "expression has no type" FA violation (no other def
// exists to make it a union with, so the sym_nil move here is safe:
// it's not an ADDED arm, it's the function's ONLY possible type,
// exactly matching what gen_fun_pyda's own dead fall-through tail
// would have produced had anything actually reached it).
// fun_returns_value is a build-order flag (set by PY_return_stmt,
// python_ifa_build_if1.cc): a raise built BEFORE the function's only
// return statement still sees it false and takes the move, same
// remaining imprecision as any single-pass frontend decision.
static void goto_exc_target(Code **code, PycAST *ast, PycCompiler &ctx, Label *target) {
  if (ctx.fun() && target == ctx.lreturn() && !ctx.fun()->fun_returns_value && !ctx.fun()->is_generator)
    if1_move(if1, code, sym_nil, ctx.fun()->ret, ast);
  Code *g = if1_goto(if1, code, target);
  g->ast = ast;
  // ifa/issues/049: leaving the function with an exception pending is the
  // EXCEPTIONAL exit, which produces no value. Marked so FA does not count
  // it as reaching the exit: a function that can only raise then never
  // returns, and its result is never read. A generator or coroutine
  // returns its handle whatever its body does, so it is left alone.
  if (ctx.fun() && target == ctx.lreturn() && !ctx.fun()->is_generator && !ctx.fun()->is_async) g->exc_exit = 1;
}

// issue 011 (per-callee can-raise gating): given the VALUE Sym used
// as a plain call's callee (`cur_val` at that call site -- NOT valid
// for method dispatch, where the callee is resolved dynamically via
// sym_period), resolve it to the same internal Fun Sym
// compute_can_raise's collect_can_raise attributes raise/assert and
// call edges to. A plain def's PUBLIC name Sym and its INTERNAL
// closure Sym are different objects (see build_syms_pyda's
// PY_funcdef case) linked via ctx.def_internal_fn EXCEPT for a
// recursive self-call, where build_if1's PY_name case already swaps
// `cur_val` to the internal Sym (or its ->self for a capturing
// nested def) directly -- is_fun catches that case here. Returns
// null (unresolvable -- conservative, caller must still check) for
// anything else: a class value (constructor call), a variable
// holding a callable, or any Sym compute_can_raise's own resolution
// wouldn't have recognized either.
static Sym *resolve_plain_callee(Sym *cur_val, PycCompiler &ctx) {
  if (!cur_val) return nullptr;
  if (cur_val->is_fun) return cur_val;
  Sym *ifn = ctx.def_internal_fn.get(cur_val);
  return ifn;
}

// Emit `if __pyc_exc__ is not None: goto <transfer>` -- the
// post-call pending-exception check. The slot read mirrors the
// module-data-var load shape (cell -> fresh temp, ifa/issues/031);
// the not-None test is the raw prim_isinstance-vs-nil form the
// `x is None` lowering uses, sitting directly in if-condition
// position as FA's narrowing machinery expects.
//
// `known_callee`, when non-null and PROVEN unable to raise
// (compute_can_raise, run before any build_if1 -- see
// python_ifa_main.cc), skips emitting ANYTHING: true zero overhead
// for a call whose entire transitive subtree never raises, not just
// "the whole program never raises" (pyc_program_has_raise's
// granularity). Left null (or unresolved/can-raise) for every other
// call site, this behaves exactly as before -- the whole-program
// gate remains the fallback for anything this pass can't prove safe.
static void emit_exc_check(Code **code, PycAST *ast, PycCompiler &ctx, Sym *known_callee) {
  // Library code is checked as user code is (issues/272; it was not, and
  // `map(f, xs)` went on calling an f that had raised). Its IF1 is built
  // before any user module is seen, when pyc_program_has_raise is not known,
  // so it always has the checks; the analysis removes them in each contour
  // whose callee cannot raise.
  if (!ctx.is_builtin() && !pyc_program_has_raise) return;
  if (known_callee && !known_callee->can_raise) return;
  // Calling an `async def` only CREATES the coroutine; its body, and any
  // exception from it, runs at the `await`. A check here is wrong in
  // CPython's terms and broke coroutine codegen: once open() raised, an
  // async function calling it became can_raise, and the check split the
  // coroutine value across a copy that lost its coroutine type
  // (tests/test_async_read.py: `co_await` on a `_CG_string`). Note that
  // `await` itself has no check yet, so an exception inside a coroutine
  // body still does not propagate through it -- a separate, older gap.
  if (known_callee && known_callee->is_async) return;
  Label *target = exc_transfer_target(ctx);
  if (!target) return;
  Sym *t = new_sym(ast);
  if1_move(if1, code, exc_slot(ctx), t, ast);
  Sym *cond = new_sym(ast);
  if1_send(if1, code, 4, 1, sym_primitive, make_symbol("isinstance"), t, sym_nil_type, cond)->ast = ast;
  Code *ifc = if1_if_goto(if1, code, cond, ast);
  ifc->exc_check = 1;  // ifa/issues/049: see add_pnode_constraints' Code_IF
  Label *Lprop = if1_alloc_label(if1);
  Label *Lfollow = if1_alloc_label(if1);
  if1_if_label_false(if1, ifc, Lprop, ast);    // pending -> propagate stub
  if1_if_label_true(if1, ifc, Lfollow, ast);   // None -> fall through
  if1_label(if1, code, ast, Lprop);
  goto_exc_target(code, ast, ctx, target);
  if1_label(if1, code, ast, Lfollow);
}

// issues/228: the builtin module's NotImplemented, its class, and the two
// functions that raise CPython's TypeError. Found once, while the builtin
// module (which has operators of its own) is built, so a program's variable
// of the same name is not taken for it.
struct NotImplementedSyms {
  Sym *value = nullptr, *type = nullptr, *unsupported = nullptr, *unordered = nullptr;
};
static NotImplementedSyms &notimplemented_syms(PycCompiler &ctx) {
  static NotImplementedSyms s;
  if (!s.value) {
    s.value = resolve_global_class("NotImplemented", ctx);
    s.type = resolve_global_class("__pyc_NotImplementedType__", ctx);
    s.unsupported = resolve_global_class("__pyc_unsupported_operands__", ctx);
    s.unordered = resolve_global_class("__pyc_unordered_operands__", ctx);
  }
  return s;
}

Sym *pyc_notimplemented_value(PycCompiler &ctx) { return notimplemented_syms(ctx).value; }

static void emit_is_notimplemented(Code **code, PycAST *ast, PycCompiler &ctx, Sym *v, Sym *result) {
  if1_send(if1, code, 4, 1, sym_primitive, make_symbol("isinstance"), v, notimplemented_syms(ctx).type, result)->ast = ast;
}

static cchar *operator_text(cchar *method, bool in_place) {
  static const struct { cchar *method, *text, *aug; } t[] = {
      {"__add__", "+", "+="}, {"__sub__", "-", "-="}, {"__mul__", "*", "*="}, {"__truediv__", "/", "/="},
      {"__floordiv__", "//", "//="}, {"__mod__", "%", "%="}, {"__pow__", "** or pow()", "**="},
      {"__lshift__", "<<", "<<="}, {"__rshift__", ">>", ">>="}, {"__and__", "&", "&="}, {"__or__", "|", "|="},
      {"__xor__", "^", "^="}, {"__lt__", "<", ""}, {"__le__", "<=", ""}, {"__gt__", ">", ""}, {"__ge__", ">=", ""}};
  for (auto &e : t)
    if (!strcmp(e.method, method)) return in_place ? e.aug : e.text;
  return nullptr;  // `==` and `!=`, which never raise
}

// `l OP r` into `result`, with its exception check. Where the program
// mentions NotImplemented, the method's result is tested for it, then the
// right operand's reflected method's; `==` and `!=` end with an identity
// test and the others with a TypeError. The tests fold away where the
// analysis knows the method returns a value.
static void emit_operator(Code **code, PycAST *ast, PycCompiler &ctx, Sym *method, Sym *l, Sym *r, Sym *result,
                          bool in_place = false) {
  if (!pyc_uses_notimplemented()) {
    if1_send(if1, code, 3, 1, method, l, r, result)->ast = ast;
    emit_exc_check(code, ast, ctx);  // issues/175: an operator method can raise
    return;
  }
  Sym *t = new_sym(ast), *t_ni = new_sym(ast), *u = new_sym(ast), *u_ni = new_sym(ast);
  if1_send(if1, code, 3, 1, method, l, r, t)->ast = ast;
  emit_exc_check(code, ast, ctx);
  emit_is_notimplemented(code, ast, ctx, t, t_ni);
  Code *reflect = nullptr, *neither = nullptr;
  if1_send(if1, &reflect, 3, 1, reflected_hook(method->name), r, l, u)->ast = ast;
  emit_exc_check(&reflect, ast, ctx);
  emit_is_notimplemented(&reflect, ast, ctx, u, u_ni);
  cchar *text = operator_text(method->name, in_place);
  Sym *last = new_sym(ast);
  if (text) {
    bool ordering = strchr("<>", text[0]) && text[1] != text[0];
    Sym *f = ordering ? notimplemented_syms(ctx).unordered : notimplemented_syms(ctx).unsupported;
    Sym *op = if1_const(if1, sym_string, text, nullptr, nullptr, (int)strlen(text));
    if1_send(if1, &neither, 4, 1, f, op, l, r, last)->ast = ast;
    emit_exc_check(&neither, ast, ctx);
  } else {
    bool ne = !strcmp(method->name, "__ne__");
    Sym *is = ne ? new_sym(ast) : last;
    if1_send(if1, &neither, 4, 1, sym_primitive, make_symbol("is"), l, r, is)->ast = ast;
    if (ne) if1_send(if1, &neither, 2, 1, make_symbol("__not__"), is, last)->ast = ast;
  }
  Sym *reflected = new_sym(ast);
  if1_if(if1, &reflect, nullptr, u_ni, neither, last, nullptr, u, reflected, ast);
  if1_if(if1, code, nullptr, t_ni, reflect, reflected, nullptr, t, result, ast);
}

// `l OP= r`: the in-place method, then the plain operator.
static void emit_inplace_operator(Code **code, PycAST *ast, PycCompiler &ctx, int op, Sym *l, Sym *r, Sym *result) {
  if (!pyc_uses_notimplemented()) {
    if1_send(if1, code, 3, 1, map_pyop_to_ioperator(op), l, r, result)->ast = ast;
    emit_exc_check(code, ast, ctx);  // issues/175
    return;
  }
  Sym *t = new_sym(ast), *t_ni = new_sym(ast), *u = new_sym(ast);
  if1_send(if1, code, 3, 1, map_pyop_to_ioperator(op), l, r, t)->ast = ast;
  emit_exc_check(code, ast, ctx);
  emit_is_notimplemented(code, ast, ctx, t, t_ni);
  Code *plain = nullptr;
  emit_operator(&plain, ast, ctx, map_pyop_to_operator(op), l, r, u, true);
  if1_if(if1, code, nullptr, t_ni, plain, u, nullptr, t, result, ast);
}

// Does a method need no argument but `self`?
static bool callable_with_self_alone(Sym *method) {
  PyDAST *def = method->ast ? ((PycAST *)method->ast)->xpyd : nullptr;
  if (def && def->kind == PY_decorated) def = def->children.last();
  if (!def || def->kind != PY_funcdef || !def->children[1]->children.n) return true;
  int required = 0;
  for (PyDAST *p : def->children[1]->children[0]->children)
    if (p->kind == PY_star_arg)
      break;
    else if (p->kind != PY_arg_default && p->kind != PY_dstar_arg)
      required++;
  return required <= 1;
}

// A parameter default is evaluated when the `def` (or `lambda`) runs, in
// the ENCLOSING scope: build_syms resolves it there, and gen_fun_pyda /
// gen_lambda_pyda emit its code into the enclosing scope's code. Build it
// with that scope on top too. Built inside the new function's scope, an
// exception check in it (a raising call, and since issues/175 any
// operator) jumped to the NEW function's return label from the enclosing
// function's code: a goto across functions, which crashed SSU liveness
// (sudoku2's `vals=9 * [True]`; `def f(x=g())` with a raising g, before).
static void build_default_exprs(PyDAST *varargsl, PycCompiler &ctx) {
  if (!varargsl) return;
  PycScope *inner = ctx.scope_stack.pop();
  for (auto c : varargsl->children.values())
    if (c->kind == PY_arg_default) build_if1_pyda(c->children[1], ctx);
  ctx.scope_stack.add(inner);
}

// issues/226: a yield stores its value, and the fact that it was reached,
// in the generator's own object (its hidden `retcell` formal, gen_retcell),
// as `return X` stores `retval` and send(v) `sendval`. So the value channel
// is typed by the yields that are live, per generator object. A generator
// whose yields are all proven dead (it loops over an always-empty list)
// leaves `yielded` the constant False, and __pyc_more__ folds with it.
//
// Until 2026-12-22 the type travelled through the body's return type
// (issues/114), which left the coroutine handle with no type at all in
// that case. The body now returns the handle and nothing else.
static void gen_yield_store(Sym *yval, PycAST *ast, PycCompiler &ctx) {
  if (!ctx.fun() || !ctx.fun()->is_generator) return;
  Sym *cell = ctx.gen_retcell.get(ctx.fun());
  if (!cell)
    fail("error line %d, internal: a yield has no generator object to store its value in (issues/226)", ctx.lineno);
  if1_send(if1, &ast->code, 5, 1, sym_operator, cell, sym_setter, if1_make_symbol(if1, "nextval"), yval,
           new_sym(ast))->ast = ast;
  if1_send(if1, &ast->code, 5, 1, sym_operator, cell, sym_setter, if1_make_symbol(if1, "yielded"), sym_true,
           new_sym(ast))->ast = ast;
}

// Suspend at a yield, and on resuming raise what `throw(e)` left in the
// generator's object, if it did. That field is typed per generator, as
// `sendval` is: one nothing is thrown into has the constant None there, and
// the test and the raise fold away. A `yield from` passes *thrown and raises
// nothing itself: the exception goes to its sub-generator first.
static void gen_suspend(Sym *yval, PycAST *ast, PycCompiler &ctx, Sym **thrown = nullptr, Label **Lthrown = nullptr) {
  if1_send(if1, &ast->code, 3, 1, sym_primitive, make_symbol("yield"), yval, new_sym(ast))->ast = ast;
  Sym *cell = ctx.fun() && ctx.fun()->is_generator ? ctx.gen_retcell.get(ctx.fun()) : nullptr;
  if (!cell) return;
  Sym *t = new_sym(ast), *none = new_sym(ast);
  if1_send(if1, &ast->code, 4, 1, sym_operator, cell, sym_period, if1_make_symbol(if1, "thrown"), t)->ast = ast;
  if1_send(if1, &ast->code, 4, 1, sym_primitive, make_symbol("isinstance"), t, sym_nil_type, none)->ast = ast;
  Code *ifc = if1_if_goto(if1, &ast->code, none, ast);
  Label *Lraise = if1_alloc_label(if1), *Lresume = if1_alloc_label(if1);
  if1_if_label_true(if1, ifc, Lresume, ast);
  if1_if_label_false(if1, ifc, Lraise, ast);
  if1_label(if1, &ast->code, ast, Lraise);
  if1_send(if1, &ast->code, 5, 1, sym_operator, cell, sym_setter, if1_make_symbol(if1, "thrown"), sym_nil,
           new_sym(ast))->ast = ast;
  if (thrown) {
    *thrown = t;
    *Lthrown = if1_alloc_label(if1);
    if1_goto(if1, &ast->code, *Lthrown)->ast = ast;
  } else {
    if1_move(if1, &ast->code, t, exc_slot(ctx), ast);
    goto_exc_target(&ast->code, ast, ctx, exc_transfer_target(ctx));
  }
  if1_label(if1, &ast->code, ast, Lresume);
}

// Read `obj.attr`'s value -- the exact "period" operator send
// PY_power's own PY_attribute trailer handling emits when flushing a
// pending member access (see build_if1_pyda's PY_power case), just
// synthesized directly by string instead of walking a real
// PY_attribute AST node. Needed by class-pattern matching to read
// each keyword sub-pattern's target attribute (`Point(x=0, y=0)`
// reads `.x` and `.y` off the subject) with no source-text token to
// hang a real AST node off of -- same rationale as
// resolve_global_class/build_isinstance_call above.
static Sym *build_attribute_get(Sym *obj, cchar *attr, Code **code, PycAST *case_ast, PycCompiler &ctx) {
  Sym *result = new_sym(case_ast);
  if (pyc_is_property_name(attr)) {  // the getter, as for `obj.attr`
    char acc[512];
    snprintf(acc, sizeof(acc), "__pyc_get_%s__", attr);
    call_method(code, case_ast, obj, make_symbol(acc), result, 0);
    emit_exc_check(code, case_ast, ctx);
    return result;
  }
  Code *mem = if1_send(if1, code, 4, 1, sym_operator, obj, sym_period, make_symbol(attr), result);
  mem->ast = case_ast;
  mem->partial = Partial_OK;
  return result;
}

// Build `if cond: result = build_then(&then_code) else: result =
// sym_false`, appending the whole if1_if into *code and returning
// the fresh `result` Sym.
//
// This is NOT the same as combine_bool's flat AND-fold, and the
// difference matters: FA analyzes the WHOLE program statically, not
// per-runtime-branch. A check that's unconditionally *emitted* --
// even if its result only ever gets AND-folded and effectively
// ignored once a prior check already failed -- still has to
// type-check against the subject's full, unnarrowed static type.
// Concretely: if `subject`'s type at this match arm is a union like
// `list | int` (because some OTHER case in the same match statement
// only matches when subject is an int), unconditionally emitting
// `subject.__len__()` fails FA type checking for the int member,
// even though that call's result is only ever ANDed into a boolean
// that's never read when the preceding isinstance check is false.
// Gating it behind a REAL if1_if narrows `subject`'s type within
// the "then" branch (the same narrowing mechanism `x is None`
// relies on -- see resolve_global_class's comment), so __len__/
// __getitem__ only ever need to type-check against the narrowed
// list/tuple type, not the full union. Used for every structural
// pattern (sequence pattern today; mapping/class patterns will need
// the identical shape).
static Sym *guarded_bool(Sym *cond, Code **code, PycAST *case_ast,
                          const std::function<Sym *(Code **)> &build_then) {
  Sym *result = new_sym(case_ast);
  Code *then_code = 0;
  Sym *then_val = build_then(&then_code);
  if1_move(if1, &then_code, then_val, result, case_ast);
  Code *else_code = 0;
  if1_move(if1, &else_code, sym_false, result, case_ast);
  if1_if(if1, code, 0, cond, then_code, 0, else_code, 0, 0, case_ast);
  return result;
}

// Combine two boolean Syms with a bool method (__and__/__or__),
// producing a fresh result Sym. Small helper since build_pattern_match
// folds several of these per pattern kind.
//
// `sym_true` (the canonical always-matches sentinel build_pattern_match
// returns for wildcard/capture patterns, matching build_match_pyda's
// own pointer-comparison short-circuit) is NOT a properly-typed
// runtime bool instance -- it's a compile-time marker. Calling
// .__and__/.__or__ ON it directly fails FA type checking ("illegal
// call argument"). Short-circuit around it algebraically instead
// (X and True == X; X or True == True) so it's never used as a
// method-dispatch receiver or argument -- this is exactly why
// build_pattern_match returns sym_true in the first place, so every
// caller that folds multiple sub-results together needs to respect
// it, not just the top-level build_match_pyda caller.
static Sym *combine_bool(Sym *a, Sym *b, cchar *method_name, Code **code, PycAST *case_ast) {
  bool is_and = !strcmp(method_name, "__and__");
  if (a == sym_true) return is_and ? b : sym_true;
  if (b == sym_true) return is_and ? a : sym_true;
  Sym *r = new_sym(case_ast);
  call_method(code, case_ast, a, make_symbol(method_name), r, 1, b);
  return r;
}

// -------------------------------------------------------------
// Recursive pattern matcher (PEP 634's match/case).
//
// Returns a boolean Sym: does `pattern` match `subject`? Any
// bindings the pattern introduces (captures; sequence-pattern
// element captures) are emitted as MOVEs into *code as a side
// effect, targeting whatever PYC_LOCAL symbol build_syms_pyda's
// mark_pattern_captures already created for each bare name in the
// pattern (see PY_case_block's symbol-building case).
//
// The canonical `sym_true` Sym is returned directly (not a freshly
// computed boolean) for wildcard and capture patterns, so callers
// can special-case "irrefutable, no check needed at all" by
// pointer-comparing the result against sym_true rather than
// emitting a redundant `if1_if` on a value that's always true.
//
// Every pattern kind this function doesn't recognize as a
// structural pattern (sequence: PY_list/PY_tuple; or-pattern:
// PY_binop '|') falls through to literal-pattern handling: build it
// as an ordinary expression and compare via __eq__ -- PEP 634's own
// rule for literal/value patterns.
//
// `then`, when non-null, is what is left to do once this pattern has
// matched: the next sub-pattern, and last the bindings and the guard. It
// is emitted once, inside the branch where the match is established, and
// its value is the result. So a later comparison, a binding or a guard
// runs only when all before it matched, as in CPython (issues/273), and
// the names a pattern binds are set where the guard reads them.
//
// A capture only records (name, subject) in `binds`: a pattern that fails
// binds nothing.
// -------------------------------------------------------------
typedef std::function<Sym *(Code **)> PatThen;
typedef std::vector<std::pair<PyDAST *, Sym *>> PatBinds;

// The names a pattern binds (mark_pattern_captures made them stores).
static void collect_captures(PyDAST *n, Vec<PyDAST *> &names) {
  if (n->kind == PY_name && n->ctx == PY_STORE) names.add(n);
  for (PyDAST *c : n->children.values())
    if (c) collect_captures(c, names);
}

// The value recorded for the name `n` stands for.
static Sym *find_bind(PatBinds &binds, PyDAST *n) {
  for (auto &b : binds)
    if (!strcmp(b.first->str_val, n->str_val)) return b.second;
  return nullptr;
}

// Does this pattern match anything: a capture, `_`, or one of these `as` a name?
static bool is_irrefutable(PyDAST *n) {
  if (n->kind == PY_as_pattern) return is_irrefutable(n->children[0]);
  return n->kind == PY_name && (n->ctx == PY_STORE || !strcmp(n->str_val, "_"));
}

// `matched`, then what is left to do.
static Sym *match_then(Sym *matched, Code **code, PycAST *case_ast, const PatThen *then) {
  if (!then) return matched;
  if (matched == sym_true) return (*then)(code);
  return guarded_bool(matched, code, case_ast, *then);
}

static Sym *build_pattern_match(PyDAST *pattern, Sym *subject, Code **code, PycAST *case_ast, PycCompiler &ctx,
                                PatBinds &binds, const PatThen *then = nullptr);

// items[j] matches pats[j], for every j from `at` on, in order.
static Sym *build_patterns_match(Vec<PyDAST *> &pats, Vec<Sym *> &items, int at, Code **code, PycAST *case_ast,
                                 PycCompiler &ctx, PatBinds &binds, const PatThen *then) {
  if (at == pats.n) return match_then(sym_true, code, case_ast, then);
  if (at == pats.n - 1) return build_pattern_match(pats[at], items[at], code, case_ast, ctx, binds, then);
  PatThen rest = [&](Code **c) { return build_patterns_match(pats, items, at + 1, c, case_ast, ctx, binds, then); };
  return build_pattern_match(pats[at], items[at], code, case_ast, ctx, binds, &rest);
}

static Sym *build_pattern_match(PyDAST *pattern, Sym *subject, Code **code, PycAST *case_ast, PycCompiler &ctx,
                                PatBinds &binds, const PatThen *then) {
  if (pattern->kind == PY_name && !strcmp(pattern->str_val, "_")) {
    // Wildcard: always matches, no binding.
    return match_then(sym_true, code, case_ast, then);
  }
  if (pattern->kind == PY_name && strcmp(pattern->str_val, "None") && strcmp(pattern->str_val, "True") &&
      strcmp(pattern->str_val, "False")) {
    // Capture pattern: always matches (irrefutable), binds subject.
    // build_syms_pyda's mark_pattern_captures already marked this
    // node PY_STORE, so getAST(pattern)->sym is a freshly created
    // PYC_LOCAL rather than an existing binding; bind_captures moves
    // the subject into it.
    //
    // `None`/`True`/`False` are excluded here even though they parse
    // as bare PY_name too (they're ordinary global constants, not
    // syntax keywords in this grammar) -- PEP 634 treats them as
    // literal/singleton patterns, not captures: `case None:` must
    // only match when the subject actually IS None, not bind a new
    // local named "None" and match unconditionally. Falls through to
    // the literal-pattern handling below.
    binds.push_back({pattern, subject});
    return match_then(sym_true, code, case_ast, then);
  }
  if (pattern->kind == PY_as_pattern) {
    binds.push_back({pattern->children[1], subject});
    return build_pattern_match(pattern->children[0], subject, code, case_ast, ctx, binds, then);
  }
  if (pattern->kind == PY_binop && pattern->op == PY_OP_BITOR) {
    // Or-pattern (PEP 634): `1 | 2 | 3` matches if the subject
    // matches ANY alternative. Without this, the pattern parses as
    // an ordinary expression -- `1 | 2` evaluates to the integer 3
    // via bitwise-OR, then gets compared against the subject via
    // __eq__ like a single literal ("match if subject equals 3,"
    // not "match if subject equals 1 or 2") -- a silent wrong-
    // answer miscompile, not a crash or a diagnostic.
    Vec<PyDAST *> alts;
    flatten_or_pattern(pattern, alts);
    // Each alternative binds the same names; the one that matched leaves
    // their values in `bound`.
    PatBinds bound;
    for (int j = 0; j < alts.n; j++) {
      Vec<PyDAST *> names;
      collect_captures(alts[j], names);
      if (j < alts.n - 1 && is_irrefutable(alts[j]))
        fail("error line %d: this alternative makes the remaining patterns unreachable", ctx.lineno);
      if (!j)
        for (PyDAST *n : names.values()) bound.push_back({n, new_sym(case_ast)});
      bool same = names.n == (int)bound.size();
      for (PyDAST *n : names.values()) same = same && find_bind(bound, n);
      if (!same) fail("error line %d: alternative patterns bind different names", ctx.lineno);
    }
    // An alternative is tried only when the ones before it did not match.
    std::function<Sym *(int, Code **)> from = [&](int j, Code **c) -> Sym * {
      PatBinds mine;
      PatThen keep = [&](Code **k) -> Sym * {
        for (auto &b : mine) if1_move(if1, k, b.second, find_bind(bound, b.first), case_ast);
        return sym_true;
      };
      Sym *m = build_pattern_match(alts[j], subject, c, case_ast, ctx, mine, bound.empty() ? nullptr : &keep);
      if (j == alts.n - 1 || m == sym_true) return m;
      Sym *result = new_sym(case_ast);
      Code *yes = 0, *no = 0;
      if1_move(if1, &yes, sym_true, result, case_ast);
      Sym *other = from(j + 1, &no);
      if1_move(if1, &no, other, result, case_ast);
      if1_if(if1, c, 0, m, yes, 0, no, 0, 0, case_ast);
      return result;
    };
    Sym *matched = from(0, code);
    binds.insert(binds.end(), bound.begin(), bound.end());
    return match_then(matched, code, case_ast, then);
  }
  if (pattern->kind == PY_list || pattern->kind == PY_tuple) {
    // Sequence pattern (PEP 634): `[a, b]` / `(a, b)` matches any
    // list or tuple of the same length, binding each element to its
    // sub-pattern (which may itself be any pattern kind, including
    // a nested sequence pattern -- this recurses).
    //
    // Star capture (`case [a, *rest]:`, issues/023) reuses the same
    // star_expr/PY_star_expr grammar node issue 024's assignment-
    // target unpacking built -- listmaker/testlist_comp now accept it
    // too (see python.g). Real Python restricts a star element to a
    // bare name or `_` (never a further sub-pattern -- confirmed via
    // `ast.parse`: `case [*[1,2]]:` is itself a SyntaxError), so
    // there's no recursive pattern to match against the star capture,
    // just a bind-or-discard, same as any other capture/wildcard.
    int star_idx = -1;
    for (int j = 0; j < pattern->children.n; j++) {
      if (pattern->children[j]->kind != PY_star_expr) continue;
      if (star_idx >= 0)
        fail("error line %d: multiple starred names in sequence pattern", ctx.lineno);
      star_idx = j;
    }
    if (star_idx >= 0 && pattern->children[star_idx]->children[0]->kind != PY_name)
      fail("error line %d: sequence pattern's starred element must be a plain name or '_'", ctx.lineno);
    int n_elts = pattern->children.n;
    int n_leading = star_idx >= 0 ? star_idx : n_elts;
    int n_trailing = star_idx >= 0 ? n_elts - star_idx - 1 : 0;

    // isinstance(subject, list) or isinstance(subject, tuple) --
    // sequence patterns match list/tuple-like values, NOT str/bytes
    // (which also support __len__/__getitem__ but PEP 634
    // explicitly excludes them: `case [a, b]:` must not match the
    // 2-character string "hi").
    Sym *list_cls = resolve_global_class("list", ctx);
    Sym *tuple_cls = resolve_global_class("tuple", ctx);
    Sym *is_list = build_isinstance_call(subject, list_cls, code, case_ast, ctx);
    Sym *is_tuple = build_isinstance_call(subject, tuple_cls, code, case_ast, ctx);
    Sym *is_seq = combine_bool(is_list, is_tuple, "__or__", code, case_ast);

    // The length check and per-element __getitem__/recursive match
    // all go inside guarded_bool's "then" branch: subject's type is
    // only narrowed to list/tuple WITHIN a branch actually gated on
    // is_seq (a real if1_if, not a flat AND-fold) -- see
    // guarded_bool's comment for why that distinction is required,
    // not just a style preference. isinstance() itself doesn't need
    // this gating (it's polymorphic over any subject type, unlike
    // __len__/__getitem__), so is_list/is_tuple/is_seq above stay
    // unconditional.
    return guarded_bool(is_seq, code, case_ast, [&](Code **then_code) -> Sym * {
      // No star: len(subject) == n_elts, exactly as before. With a
      // star: len(subject) >= n_leading + n_trailing -- the star
      // itself can consume zero or more elements, so equality would
      // wrongly reject a longer-than-minimum subject.
      Sym *len_result = new_sym(case_ast);
      call_method(then_code, case_ast, subject, make_symbol("__len__"), len_result, 0);
      Sym *len_eq = new_sym(case_ast);
      if (star_idx < 0)
        call_method(then_code, case_ast, len_result, sym___eq__, len_eq, 1, int64_constant(n_elts));
      else
        call_method(then_code, case_ast, len_result, make_symbol("__ge__"), len_eq, 1,
                    int64_constant(n_leading + n_trailing));
      Sym *len_bool = new_sym(case_ast);
      call_method(then_code, case_ast, len_eq, sym___pyc_to_bool__, len_bool, 0);
      emit_truth_check(then_code, case_ast, ctx);

      // Per-element recursive match, ALSO nested inside its own
      // guarded_bool -- subject[j] must not be emitted unconditionally
      // either, for the identical reason the length check needed
      // gating (an element sub-pattern can itself be a further
      // sequence pattern needing its own subject to be narrowed).
      return guarded_bool(len_bool, then_code, case_ast, [&](Code **elems_code) -> Sym * {
        Vec<PyDAST *> pats;
        Vec<Sym *> items;
        auto match_one = [&](PyDAST *elt, Sym *item) { pats.add(elt), items.add(item); };
        for (int j = 0; j < n_leading; j++) {
          Sym *item = new_sym(case_ast);
          call_method(elems_code, case_ast, subject, sym___getitem__, item, 1, int64_constant(j));
          match_one(pattern->children[j], item);
        }
        if (star_idx >= 0) {
          // rest = a NEW list of subject[n_leading : len(subject) -
          // n_trailing] -- mirrors emit_assign_to_target's star-target
          // loop for ordinary assignment (issues/024) exactly: `idx =
          // n_leading; while idx < limit: rest.append(subject[idx]);
          // idx += 1`.
          Sym *limit = new_sym(case_ast);
          call_method(elems_code, case_ast, len_result, make_symbol("__sub__"), limit, 1, int64_constant(n_trailing));
          Sym *star_list = new_sym(case_ast);
          if1_send(if1, elems_code, 3, 1, sym_primitive, sym_make, sym_list, star_list)->ast = case_ast;
          Sym *idx = new_sym(case_ast);
          Code *before = 0, *cond = 0, *body = 0;
          if1_move(if1, &before, int64_constant(n_leading), idx, case_ast);
          Sym *cond_var = new_sym(case_ast);
          call_method(&cond, case_ast, idx, make_symbol("__lt__"), cond_var, 1, limit);
          Sym *item = new_sym(case_ast);
          call_method(&body, case_ast, subject, sym___getitem__, item, 1, idx);
          Sym *append_result = new_sym(case_ast);
          call_method(&body, case_ast, star_list, sym_append, append_result, 1, item);
          Sym *next_idx = new_sym(case_ast);
          call_method(&body, case_ast, idx, make_symbol("__add__"), next_idx, 1, int64_constant(1));
          if1_move(if1, &body, next_idx, idx, case_ast);
          if1_loop(if1, elems_code, if1_alloc_label(if1), if1_alloc_label(if1), cond_var, before, cond, 0, body,
                    case_ast);
          match_one(pattern->children[star_idx]->children[0], star_list);
          for (int k = 0; k < n_trailing; k++) {
            Sym *tidx = new_sym(case_ast);
            call_method(elems_code, case_ast, limit, make_symbol("__add__"), tidx, 1, int64_constant(k));
            Sym *titem = new_sym(case_ast);
            call_method(elems_code, case_ast, subject, sym___getitem__, titem, 1, tidx);
            match_one(pattern->children[star_idx + 1 + k], titem);
          }
        }
        return build_patterns_match(pats, items, 0, elems_code, case_ast, ctx, binds, then);
      });
    });
  }
  if (pattern->kind == PY_dict) {
    // Mapping pattern (PEP 634): `{"k1": p1, "k2": p2}` matches any
    // mapping containing every given key, recursively matching each
    // key's value against its sub-pattern. Keys are ordinary VALUE
    // expressions (literals, or a value pattern like `Color.RED`),
    // evaluated once up front -- not sub-patterns themselves
    // (mark_pattern_captures deliberately leaves the key side
    // untouched, mirroring PEP 634's own rule that mapping-pattern
    // keys must be literals/value patterns, never captures).
    //
    // `**rest` (issues/023): a trailing PY_dstar_arg -- odd child
    // count signals its presence (python.g's dict_rest_arg always
    // collects as exactly one child, after n_pairs*2 key/value
    // children). Real Python restricts it to a real capture name,
    // never `_` (confirmed via `ast.parse`: `**_` is itself a
    // SyntaxError, unlike sequence patterns' `*_`) -- checked here
    // since pyc's own grammar doesn't structurally distinguish `_`
    // from any other name the way it can't for star patterns either.
    bool has_rest = pattern->children.n % 2 == 1;
    int n_pairs = pattern->children.n / 2;
    if (has_rest && !strcmp(pattern->children[n_pairs * 2]->children[0]->str_val, "_"))
      fail("error line %d: mapping pattern's '**' capture must be a real name, not '_'", ctx.lineno);
    Vec<Sym *> keys;
    for (int j = 0; j < n_pairs; j++) {
      PyDAST *key = pattern->children[j * 2];
      build_if1_pyda(key, ctx);
      PycAST *key_ast = getAST(key, ctx);
      if1_gen(if1, code, key_ast->code);
      keys.add(key_ast->rval);
    }
    Sym *dict_cls = resolve_global_class("dict", ctx);
    Sym *is_map = build_isinstance_call(subject, dict_cls, code, case_ast, ctx);

    // Same two-level guarded_bool nesting as sequence patterns, and
    // for the identical reason (see guarded_bool's comment):
    // subject's type is only narrowed to dict WITHIN the outer
    // "then" branch, and value retrieval must not run unless every
    // key is confirmed present first (a missing key's __getitem__
    // would be a runtime KeyError in the underlying dict, not
    // "doesn't match").
    return guarded_bool(is_map, code, case_ast, [&](Code **then_code) -> Sym * {
      if (n_pairs == 0 && !has_rest) {
        // `case {}:` -- no keys to check, matches any mapping.
        return match_then(sym_true, then_code, case_ast, then);
      }
      Sym *all_present = nullptr;
      for (int j = 0; j < n_pairs; j++) {
        Sym *has = new_sym(case_ast);
        call_method(then_code, case_ast, subject, make_symbol("__contains__"), has, 1, keys[j]);
        all_present = all_present ? combine_bool(all_present, has, "__and__", then_code, case_ast) : has;
      }
      return guarded_bool(all_present ? all_present : sym_true, then_code, case_ast, [&](Code **vals_code) -> Sym * {
        Vec<PyDAST *> pats;
        Vec<Sym *> items;
        for (int j = 0; j < n_pairs; j++) {
          Sym *item = new_sym(case_ast);
          call_method(vals_code, case_ast, subject, sym___getitem__, item, 1, keys[j]);
          pats.add(pattern->children[j * 2 + 1]);
          items.add(item);
        }
        if (has_rest) {
          // rest = a NEW dict of every (k, v) in subject not already
          // claimed by an explicit key pattern above -- always a
          // plain dict, even from a dict SUBCLASS subject (confirmed
          // against real CPython), mirroring sequence patterns'
          // "*rest is always a plain list" rule. dict is a real class
          // (constructed via a constructor call, unlike list/tuple's
          // low-level sym_make primitive -- same shape build_if1_pyda's
          // own PY_dict literal case above uses).
          Code *ctor = if1_send1(if1, vals_code, case_ast);
          if1_add_send_arg(if1, ctor, dict_cls);
          Sym *rest_dict = new_sym(case_ast);
          if1_add_send_result(if1, ctor, rest_dict);
          // excluded = [key0, key1, ...] -- the explicit pattern keys,
          // already evaluated above -- checked per iterated key via
          // list.__contains__ (issues/008). Same build shape as an
          // ordinary list literal (build_if1_pyda's PY_list case).
          Code *mk_excluded = if1_send1(if1, vals_code, case_ast);
          if1_add_send_arg(if1, mk_excluded, sym_primitive);
          if1_add_send_arg(if1, mk_excluded, sym_make);
          if1_add_send_arg(if1, mk_excluded, sym_list);
          for (int j = 0; j < n_pairs; j++) if1_add_send_arg(if1, mk_excluded, keys[j]);
          Sym *excluded = new_sym(case_ast);
          if1_add_send_result(if1, mk_excluded, excluded);
          // for k in subject: if not excluded.__contains__(k): rest[k] = subject[k]
          Sym *iter = new_sym(case_ast);
          if1_send(if1, vals_code, 2, 1, sym___iter__, subject, iter)->ast = case_ast;
          Code *cond = 0, *body = 0;
          Sym *cond_var = new_sym(case_ast);
          call_method(&cond, case_ast, iter, sym___pyc_more__, cond_var, 0);
          Sym *k = new_sym(case_ast);
          call_method(&body, case_ast, iter, sym___next__, k, 0);
          Sym *is_excluded = new_sym(case_ast);
          call_method(&body, case_ast, excluded, make_symbol("__contains__"), is_excluded, 1, k);
          Sym *not_excluded = new_sym(case_ast);
          call_method(&body, case_ast, is_excluded, make_symbol("__not__"), not_excluded, 0);
          Code *copy_body = 0;
          Sym *v = new_sym(case_ast);
          call_method(&copy_body, case_ast, subject, sym___getitem__, v, 1, k);
          call_method(&copy_body, case_ast, rest_dict, sym___setitem__, new_sym(case_ast), 2, k, v);
          if1_if(if1, &body, 0, not_excluded, copy_body, 0, 0, 0, 0, case_ast);
          if1_loop(if1, vals_code, if1_alloc_label(if1), if1_alloc_label(if1), cond_var, 0, cond, 0, body, case_ast);
          // The **rest name is an ordinary capture of rest_dict.
          pats.add(pattern->children[n_pairs * 2]->children[0]);
          items.add(rest_dict);
        }
        return build_patterns_match(pats, items, 0, vals_code, case_ast, ctx, binds, then);
      });
    });
  }
  if (pattern->kind == PY_power && pattern->children.last()->kind == PY_call) {
    // Class pattern (PEP 634): `Point(x=0, y=0)` matches when the
    // subject isinstance()s the named class AND every keyword
    // sub-pattern matches the corresponding attribute's value.
    // Parses via the ordinary constructor-call grammar (same trick
    // sequence patterns use with list/tuple literals) -- with no
    // dedicated pattern grammar, `Point(x=0, y=0)` is indistinguishable
    // at parse time from an actual constructor call; recognizing it
    // here, before it reaches the literal-pattern fallback below
    // (which would build it as a real expression and construct an
    // actual Point instance to compare via __eq__), is what makes it
    // a pattern instead of the same silent-miscompile trap or-patterns
    // and sequence patterns hit before their own fixes.
    //
    // Positional class patterns (`Point(0, 0)`, matched via
    // `__match_args__`) -- resolved against cls->match_args
    // (issues/023, collect_match_args/gen_class_pyda), a compile-time
    // read-back of the class body's `__match_args__ = ("x", ...)`
    // literal (or the nearest base's, if this class declares none).
    // Positional args must come before any keyword args in the call,
    // same as CPython's own grammar restriction on class patterns.
    PyDAST *call = pattern->children.last();
    Vec<cchar *> kw_name_strs;
    Vec<PyDAST *> kw_pats;
    // `C(...)`, or `m.C(...)` through modules.
    cchar *cls_name = pattern->children[0]->str_val;
    if (pattern->children[0]->kind != PY_name) fail("error line %d: not a class pattern", ctx.lineno);
    Sym *cls = resolve_global_class(cls_name, ctx);
    for (int i = 1; i < pattern->children.n - 1; i++) {
      PyDAST *t = pattern->children[i];
      if (t->kind != PY_attribute || !cls || !cls->is_module)
        fail("error line %d: the class of a class pattern must be a name or a module's member", ctx.lineno);
      cls_name = t->children[0]->str_val;
      Sym *m = pyc_module_member(cls, cls_name, ctx);
      if (!m) fail("error line %d, module '%s' has no attribute '%s'", ctx.lineno, ctx.module_syms.get(cls)->name, cls_name);
      cls = m;
    }
    // `int(n)`: for these builtins one positional sub-pattern matches the
    // subject itself.
    PyDAST *self_pat = nullptr;
    bool self_matching = false;
    for (cchar *b : {"bool", "bytes", "dict", "float", "int", "list", "set", "str", "tuple"})
      self_matching = self_matching || cls == resolve_global_class(b, ctx);
    if (self_matching && call->children.n > 0) {
      PyDAST *arglist = call->children[0];
      if (arglist->children.n != 1 || arglist->children[0]->kind == PY_keyword_arg)
        fail("error line %d: '%s(...)' accepts one positional sub-pattern", ctx.lineno, cls_name);
      self_pat = arglist->children[0];
    } else if (call->children.n > 0) {
      PyDAST *arglist = call->children[0];
      int pos_idx = 0;
      bool seen_keyword = false;
      for (auto arg : arglist->children.values()) {
        if (arg->kind == PY_keyword_arg) {
          seen_keyword = true;
          // Canonicalize before the .in() dedup check below -- Vec::in
          // compares by pointer, and cls->match_args entries are
          // already canonicalized (collect_match_args); an
          // uncanonicalized AST str_val would never pointer-equal a
          // canonicalized one even for the same text.
          cchar *name = if1_cannonicalize_string(if1, arg->children[0]->str_val);
          if (kw_name_strs.in(name))
            fail("error line %d: '%s(...)' got multiple sub-patterns for attribute '%s'", ctx.lineno, cls_name, name);
          kw_name_strs.add(name);
          kw_pats.add(arg->children[1]);
          continue;
        }
        if (seen_keyword)
          fail("error line %d: positional patterns follow keyword patterns in '%s(...)'", ctx.lineno, cls_name);
        if (pos_idx >= cls->match_args.n)
          fail("error line %d: '%s' accepts %d positional sub-pattern%s (no '__match_args__' entry for "
               "position %d) -- use '%s(attr=pattern, ...)'",
               ctx.lineno, cls_name, cls->match_args.n, cls->match_args.n == 1 ? "" : "s", pos_idx, cls_name);
        cchar *name = cls->match_args[pos_idx++];
        if (kw_name_strs.in(name))
          fail("error line %d: '%s(...)' got multiple sub-patterns for attribute '%s'", ctx.lineno, cls_name, name);
        kw_name_strs.add(name);
        kw_pats.add(arg);
      }
    }
    Sym *is_inst = build_isinstance_call(subject, cls, code, case_ast, ctx);

    // Single-level guarded_bool: attribute reads (unlike sequence
    // patterns' length-then-elements) have no second gating condition
    // of their own -- the isinstance narrowing this branch already
    // provides is all FA needs before type-checking `.attr` accesses
    // against the narrowed class type.
    return guarded_bool(is_inst, code, case_ast, [&](Code **then_code) -> Sym * {
      if (self_pat) return build_pattern_match(self_pat, subject, then_code, case_ast, ctx, binds, then);
      Vec<Sym *> items;
      for (int j = 0; j < kw_name_strs.n; j++)
        items.add(build_attribute_get(subject, kw_name_strs[j], then_code, case_ast, ctx));
      return build_patterns_match(kw_pats, items, 0, then_code, case_ast, ctx, binds, then);
    });
  }
  if (pattern->kind == PY_name && !strcmp(pattern->str_val, "None")) {
    // `None`/`True`/`False` singleton patterns (PEP 634) match by
    // identity, not equality -- `case None:` must not match on some
    // OTHER falsy-but-not-None value, and (True/False, handled
    // separately below) `1 == True` in real Python must not make
    // `case True:` match an int.
    //
    // NOT `subject.__null__()`: a method dispatch on a union
    // receiver, confirmed empirically to crash at RUNTIME ("matching
    // function not found") when combined with a later
    // isinstance-narrowed pattern (`case 5:`, `case [a, b]:`, ...) in
    // the same match -- codegen never generated a clone for one of
    // the union's actually-reachable runtime types. Using the raw
    // `prim_isinstance` primitive directly (the exact form the
    // pre-existing `x is None` expression lowering just above this
    // function already uses, specifically BECAUSE method dispatch
    // doesn't split/narrow correctly for union receivers) does NOT
    // fix this -- confirmed empirically to fail the identical way.
    // This appears to be a deeper FA/codegen clone-generation gap
    // specific to combining a NoneType-narrowing branch with a
    // *subsequent* isinstance-narrowing branch for the same subject
    // in a single function, not something fixable from this lowering
    // code. build_match_pyda refuses to compile a match statement
    // that combines `case None:` with any OTHER isinstance-narrowed
    // pattern, rather than silently emitting code that can crash --
    // see that check for the full explanation. This branch is only
    // reachable when `case None:` is the ONLY narrowed pattern kind
    // in the match (safe: `isinstance(subject, sym_nil_type)` alone,
    // or combined only with wildcard/capture/None arms, compiles and
    // runs correctly).
    Sym *is_none = build_isinstance_call(subject, sym_nil_type, code, case_ast, ctx);
    return guarded_bool(is_none, code, case_ast,
                        [&](Code **then_code) -> Sym * { return match_then(sym_true, then_code, case_ast, then); });
  }
  if (pattern->kind == PY_name && (!strcmp(pattern->str_val, "True") || !strcmp(pattern->str_val, "False"))) {
    // `True`/`False` singleton patterns: NOT built via the general
    // literal path below, because that compares against
    // `pat_ast->rval` -- for `True`/`False` that would be the raw
    // `sym_true`/`sym_false` sentinel, which (per combine_bool's own
    // comment, hit earlier landing sequence patterns) is a
    // compile-time marker, not a properly-typed runtime bool
    // instance, and fails FA type checking when passed as a method
    // argument the same way it does as a method receiver. Sidestep
    // entirely: once narrowed to `bool`, `case True:` is just
    // "subject is truthy" and `case False:` is "subject is falsy" --
    // no comparison against the sentinel needed at all.
    //
    bool want_true = !strcmp(pattern->str_val, "True");
    Sym *bool_cls = resolve_global_class("bool", ctx);
    Sym *is_bool = build_isinstance_call(subject, bool_cls, code, case_ast, ctx);
    return guarded_bool(is_bool, code, case_ast, [&](Code **then_code) -> Sym * {
      Sym *truthy = new_sym(case_ast);
      call_method(then_code, case_ast, subject, sym___pyc_to_bool__, truthy, 0);
      emit_truth_check(then_code, case_ast, ctx);
      Sym *bool_result = truthy;
      if (!want_true) {
        bool_result = new_sym(case_ast);
        call_method(then_code, case_ast, truthy, make_symbol("__not__"), bool_result, 0);
      }
      return match_then(bool_result, then_code, case_ast, then);
    });
  }
  // Literal pattern: build it as an ordinary expression, compare via
  // __eq__. Narrowed via isinstance first when the literal's own
  // class is staticaly known (number/string) -- for the same reason
  // sequence/mapping/class patterns need guarded_bool: FA type-checks
  // the whole program statically, so an unconditional
  // subject.__eq__(literal) has to type-check against subject's FULL
  // static union (every OTHER case arm's type included, since they
  // all flow into the same match subject) -- and cross-type __eq__
  // dispatch (comparing an int-typed union member against a string
  // literal, say) doesn't codegen correctly today. A match statement
  // mixing literal types across arms (`case 1: ... case "a": ...`)
  // hit exactly this before the narrowing was added. Patterns this
  // can't classify (dotted value patterns like `Color.RED`) fall
  // back to the old unconditional form -- narrower coverage than
  // number/string, but no worse than before this fix.
  build_if1_pyda(pattern, ctx);
  PycAST *pat_ast = getAST(pattern, ctx);
  if1_gen(if1, code, pat_ast->code);
  cchar *lit_cls_name = nullptr;
  if (pattern->kind == PY_string) lit_cls_name = "str";
  else if (pattern->kind == PY_number) lit_cls_name = number_pattern_is_float(pattern) ? "float" : "int";
  auto do_compare = [&](Code **cmp_code) -> Sym * {
    Sym *cmp_result = new_sym(case_ast);
    Sym *bool_result = new_sym(case_ast);
    emit_operator(cmp_code, case_ast, ctx, sym___eq__, subject, pat_ast->rval, cmp_result);
    call_method(cmp_code, case_ast, cmp_result, sym___pyc_to_bool__, bool_result, 0);
    emit_truth_check(cmp_code, case_ast, ctx);
    return match_then(bool_result, cmp_code, case_ast, then);
  };
  if (!lit_cls_name) return do_compare(code);
  Sym *lit_cls = resolve_global_class(lit_cls_name, ctx);
  Sym *is_same_type = build_isinstance_call(subject, lit_cls, code, case_ast, ctx);
  return guarded_bool(is_same_type, code, case_ast, do_compare);
}

// Helper: build if-else chain for PY_match_stmt
static void build_match_pyda(PyDAST *n, PycAST *ast, PycCompiler &ctx) {
  // children[0] = MATCH_KW, children[1] = subject (test), children[2..N-1] = case_blocks
  PyDAST *subject = n->children[1];
  build_if1_pyda(subject, ctx);
  PycAST *subject_ast = getAST(subject, ctx);
  if1_gen(if1, &ast->code, subject_ast->code);

  // issues/023: `case None:` combined with a narrowing or capturing
  // pattern (a literal, True/False, a sequence/mapping/class pattern,
  // or a bare capture) once required a compile-time refusal here --
  // codegen silently coerced None into a shared scalar clone as
  // `(scalar)NULL` (== 0), so the None arm matched a falsy scalar and
  // gave the wrong answer. That was ifa/issues/060 mechanism 2, fixed
  // in type_cannonicalize (ifa/analysis/fa.cc): FA now splits None
  // into its own contour whenever it would otherwise share a scalar
  // clone, so the None check folds statically per contour. All four
  // previously-blocked combinations now match CPython, so the guard is
  // gone.

  Code *chain = 0; // Default is do nothing
  for (int i = n->children.n - 1; i >= 2; i--) {
    PyDAST *case_block = n->children[i];
    PyDAST *case_cond = case_block->children[1];
    PyDAST *case_suite = case_block->children[2];
    PycAST *case_ast = getAST(case_block, ctx);

    Code *case_chain = 0;
    Code *case_then = 0;
    if (case_block->children.n == 3) {
      case_cond = case_block->children[1];
      case_suite = case_block->children[2];
    } else if (case_block->children.n >= 4) {
      case_cond = case_block->children[1];
      case_suite = case_block->children[3]; // Skip ':'
    } else {
      case_cond = case_block->children[0];
      case_suite = case_block->children[1];
    }
    build_if1_suite_pyda(case_suite, &case_then, ctx);
    PyDAST *guard = find_case_guard(case_block);

    // Once the whole pattern has matched: bind its names, then ask the
    // guard. Both are emitted inside the branch where the match is known.
    PatBinds binds;
    PatThen finish = [&](Code **c) -> Sym * {
      for (auto &b : binds) {
        build_if1_pyda(b.first, ctx);
        PycAST *name_ast = getAST(b.first, ctx);
        if1_gen(if1, c, name_ast->code);
        if1_move(if1, c, b.second, name_ast->sym, case_ast);
      }
      return guard ? eval_case_guard(guard, c, case_ast, ctx) : sym_true;
    };
    Vec<PyDAST *> names;
    collect_captures(case_cond, names);
    bool any = guard || names.n;
    Sym *matched =
        build_pattern_match(case_cond, subject_ast->rval, &case_chain, case_ast, ctx, binds, any ? &finish : nullptr);
    if (matched == sym_true) {
      // Irrefutable pattern (wildcard or capture) with no guard --
      // run unconditionally, no check needed at all.
      if1_gen(if1, &case_chain, case_then);
    } else {
      if1_if(if1, &case_chain, 0, matched, case_then, 0, chain, 0, 0, case_ast);
    }
    chain = case_chain;
  }

  if1_gen(if1, &ast->code, chain);
}

// issues/001: at the point a capturing lambda/nested-def expression is
// evaluated (e.g. `make_adder`'s `return lambda x: x + n`), construct a
// fresh instance of the closure-carrier class synthesized for it in
// build_syms_pyda (ast->closure_cls) and populate one field per captured
// name with that name's *current* value -- a snapshot at creation time,
// correct for ordinary (non-`nonlocal`) closures. Mirrors gen_class_pyda's
// __init__ construction (plain sym_new + per-field sym_setter; no
// prototype/clone indirection needed since every field is set immediately
// here, unlike a real class's prototype which persists between separate
// __new__ calls -- see issue 017 for why that indirection matters there
// and not here). Returns the new instance Sym, which becomes the lambda/
// nested-def expression's rval instead of the raw Fun Sym `fn`.
static Sym *build_closure_instance_pyda(Sym *cls, PycAST *ast, Code **code, PycCompiler &ctx) {
  Sym *inst = new_sym(ast);
  if1_send(if1, code, 3, 1, sym_primitive, sym_new, cls, inst)->ast = ast;
  for (Sym *field : cls->has.values()) {
    // issues/171 #12: a decorated def's own name is not bound yet here;
    // PY_decorated stores the decorated value once it exists.
    if (ctx.decorated_self_refs.set_in(field)) continue;
    Sym *val = field;
    // Transitive capture (issues/007 parameterized decorators): the
    // captured value may itself be a captured field of the CREATOR's
    // own carrier (e.g. `wrapper` capturing `n` two scopes up, with
    // the intermediate `dec` capturing it too). Read it through the
    // creator's self.field instead of the raw outer Sym -- a raw
    // reference here would be mis-promoted by the creator's
    // if1_fixup_nesting (it looks like a LOCALLY_NESTED local of the
    // creator) and corrupt the outer function's own reads.
    Sym *cin = ctx.scope_stack.last()->in;
    if (ctx.scope_stack.last()->cap_formals.get(field) || ctx.scope_stack.last()->cap_fields.get(field)) {
      // issues/169: created inside a local class's body or method
      val = pyc_read_captured(ctx.scope_stack.last(), field, code, ast, ctx);
    } else if (cin && cin != cls && cin->has.in(field) && ctx.fun() && ctx.fun()->self) {
      val = new_sym(ast);
      if1_send(if1, code, 4, 1, sym_operator, ctx.fun()->self, sym_period, if1_make_symbol(if1, field->name), val)
          ->ast = ast;
    }
    if1_send(if1, code, 5, 1, sym_operator, inst, sym_setter, if1_make_symbol(if1, field->name), val,
              new_sym(ast))
        ->ast = ast;
  }
  return inst;
}

// See python_ifa_int.h.
Sym *pyc_read_captured(PycScope *scope, Sym *s, Code **code, PycAST *ast, PycCompiler &ctx) {
  if (!scope || !s) return s;
  if (Sym *f = scope->cap_formals.get(s)) return f;  // a local class's body
  if (cchar *fld = scope->cap_fields.get(s)) {       // a local class's method
    Sym *t = new_sym(ast);
    if1_send(if1, code, 4, 1, sym_operator, scope->cap_self, sym_period, if1_make_symbol(if1, fld), t)->ast = ast;
    return t;
  }
  // a closure carrier's own captured field (issues/001)
  Sym *cin = scope->in;
  if (cin && cin->type_kind == Type_RECORD && cin->has.in(s) && scope->fun && scope->fun->self) {
    Sym *t = new_sym(ast);
    if1_send(if1, code, 4, 1, sym_operator, scope->fun->self, sym_period, if1_make_symbol(if1, s->name), t)->ast = ast;
    return t;
  }
  return s;
}

// Assign an already-computed value Sym `val` to the (already-built)
// target `tgt`, emitting into `code`. Handles simple names,
// attribute targets (`self.x`), subscript targets (`a[i]`), and
// arbitrarily nested tuple/list targets, recursing on each element.
// A member store `obj.ATTR = val`. For a name some class gives a setter
// (pyc_is_setter_name: today a ctypes Structure field, issues/188) it is the
// call `obj.__pyc_set_ATTR__(val)`, and dispatch on obj's class picks that
// setter or the default one, which stores the field -- the store-side twin
// of the @property read. `at` is the target, whose origin exempts the
// default accessors' own `self.ATTR = v`.
Vec<Code *> pyc_attribute_stores;  // the program's own `obj.ATTR = val`

static void emit_member_store(Code **code, PycAST *ast, PyDAST *at, Sym *obj, Sym *attr, Sym *val, Sym *result,
                              PycCompiler &ctx) {
  Sym *cls = at ? getAST(at, ctx)->member_class : nullptr;  // `C.ATTR = v`, C a class by name
  if (attr && !(at && at->is_raw_field))
    if (Sym *set = class_attr_accessor(cls, attr->name, "set")) {
      if1_send(if1, code, 2, 1, set, val, result)->ast = ast;
      return;
    }
  if (attr && attr->name && pyc_is_setter_name(attr->name) && !(at && at->is_raw_field) &&
      !(cls && pyc_is_class_attr_name(attr->name)) &&
      !(at && at->filename && !strcmp(at->filename, "<property_accessors>"))) {
    char acc[512];
    snprintf(acc, sizeof(acc), "__pyc_set_%s__", attr->name);
    call_method(code, ast, obj, make_symbol(acc), result, 1, val);
    emit_exc_check(code, ast, ctx);  // a user setter can raise; a missing one does
    return;
  }
  Code *store = if1_send(if1, code, 5, 1, sym_operator, obj, sym_setter, attr, val, result);
  store->ast = ast;
  if (!ctx.mod->is_builtin) pyc_attribute_stores.set_add(store);
}

static void emit_assign_to_target(PyDAST *tgt, Sym *val, Code **code, PycAST *ast, PycCompiler &ctx) {
  PycAST *a = getAST(tgt, ctx);
  if (tgt->kind == PY_star_expr)
    // issues/024: PEP 3132 requires a starred target to appear
    // INSIDE a list/tuple target (`a, *b = ...`) -- a bare `*b = x`
    // is a SyntaxError in real Python (testlist's own grammar can't
    // tell the difference: a single-element target list passes
    // through unwrapped, same as a non-star single target does).
    // Message matches CPython's own wording for this exact case.
    fail("error line %d: starred assignment target must be in a list or tuple", ctx.lineno);
  if (tgt->kind == PY_tuple || tgt->kind == PY_testlist || tgt->kind == PY_exprlist) {
    int star_idx = -1;
    for (int j = 0; j < tgt->children.n; j++) {
      if (tgt->children[j]->kind != PY_star_expr) continue;
      if (star_idx >= 0)
        fail("error line %d: multiple starred expressions in assignment", ctx.lineno);
      star_idx = j;
    }
    if (star_idx < 0) {
      // Destructuring: pull out val[j] and assign it to element j. The
      // element may itself be a name, attribute, subscript, or a further
      // nested tuple -- recursion covers all of them. The previous code
      // required the tuple's own sym and moved val[j] straight into the
      // element's rval, which only worked for plain-name elements, so
      // `self.x, self.y = ...` and `a[i], a[j] = ...` failed with
      // "illegal destructuring" (issue 025 illegal-destructuring
      // frontier: attribute / subscript / nested targets).
      for (int j = 0; j < tgt->children.n; j++) {
        Sym *item = new_sym(ast);
        call_method(code, ast, val, sym___getitem__, item, 1, int64_constant(j));
        emit_assign_to_target(tgt->children[j], item, code, ast, ctx);
      }
      return;
    }
    // issues/024: extended iterable unpacking (PEP 3132) --
    // `a, *b = val`, `*a, b = val`, `a, *b, c = val`. Leading targets
    // (before the star) bind val[0..n_leading-1] positionally, same
    // as the non-star case; trailing targets (after the star) bind
    // the LAST n_trailing elements, positionally from the end (so
    // they're correct regardless of how many elements the star
    // itself ends up consuming); the star target binds a NEW list
    // (PEP 3132: always a list, even when val is a tuple/other
    // sequence -- unlike a plain slice, which would preserve val's
    // own type) holding everything in between. No length-mismatch
    // validation (real Python raises ValueError for "not enough
    // values to unpack") -- matches this function's own pre-existing
    // non-star behavior, which never bounds-checks `val[j]` either.
    int n_leading = star_idx;
    int n_trailing = tgt->children.n - star_idx - 1;
    for (int j = 0; j < n_leading; j++) {
      Sym *item = new_sym(ast);
      call_method(code, ast, val, sym___getitem__, item, 1, int64_constant(j));
      emit_assign_to_target(tgt->children[j], item, code, ast, ctx);
    }
    Sym *len_val = new_sym(ast);
    call_method(code, ast, val, make_symbol("__len__"), len_val, 0);
    Sym *limit = new_sym(ast);
    call_method(code, ast, len_val, make_symbol("__sub__"), limit, 1, int64_constant(n_trailing));
    Sym *star_list = new_sym(ast);
    if1_send(if1, code, 3, 1, sym_primitive, sym_make, sym_list, star_list)->ast = ast;
    // idx = n_leading; while idx < limit: star_list.append(val[idx]); idx = idx + 1
    Sym *idx = new_sym(ast);
    Code *before = 0, *cond = 0, *body = 0;
    if1_move(if1, &before, int64_constant(n_leading), idx, ast);
    Sym *cond_var = new_sym(ast);
    call_method(&cond, ast, idx, make_symbol("__lt__"), cond_var, 1, limit);
    Sym *item = new_sym(ast);
    call_method(&body, ast, val, sym___getitem__, item, 1, idx);
    Sym *append_result = new_sym(ast);
    call_method(&body, ast, star_list, sym_append, append_result, 1, item);
    Sym *next_idx = new_sym(ast);
    call_method(&body, ast, idx, make_symbol("__add__"), next_idx, 1, int64_constant(1));
    if1_move(if1, &body, next_idx, idx, ast);
    if1_loop(if1, code, if1_alloc_label(if1), if1_alloc_label(if1), cond_var, before, cond, 0, body, ast);
    emit_assign_to_target(tgt->children[star_idx]->children[0], star_list, code, ast, ctx);
    for (int k = 0; k < n_trailing; k++) {
      Sym *tidx = new_sym(ast);
      call_method(code, ast, limit, make_symbol("__add__"), tidx, 1, int64_constant(k));
      Sym *titem = new_sym(ast);
      call_method(code, ast, val, sym___getitem__, titem, 1, tidx);
      emit_assign_to_target(tgt->children[star_idx + 1 + k], titem, code, ast, ctx);
    }
  } else {
    if1_gen(if1, code, a->code);
    if (a->is_member)
      emit_member_store(code, ast, tgt, a->rval, a->sym, val, (ast->rval = new_sym(ast)), ctx);
    else if (a->is_object_index) {
      // issues/175: a slice store is a method send that can raise
      // (bytearray's length check). Its send was built with the target's
      // AST (`a`); the check carries the same one, so the post-FA fold can
      // find its callee. An item store gets one too (dict, bytearray and
      // tuple stores raise); FA's exception liveness (issues/175 step 2)
      // keeps it free where the store cannot raise.
      if (a->is_slice) {
        if1_add_send_arg(if1, find_send(a->code), val);
        emit_exc_check(code, a, ctx);
      } else {
        call_method(code, ast, a->rval, sym___setitem__, (ast->rval = new_sym(ast)), 2, a->sym, val);
        emit_subscript_check(code, ast, ctx);
      }
    } else {
      if (ctx.decorated_self_refs.set_in(a->sym))
        fail("error line %d: '%s' is rebound after its decorated definition, whose body calls it recursively; "
             "the recursion would not see the new value (pyc captures it once, after decoration; issues/171)",
             ctx.lineno, a->sym->name ? a->sym->name : "?");
      // The TARGET's node, not the statement's: a statement that opens an
      // indented block starts on the line before it (the INDENT), so the
      // statement's location blamed `if cond:` for `x = 5`.
      if1_move(if1, code, val, a->sym, a);
    }
  }
}

// `del` used to be lowered as `pass` -- silently nothing at all (this
// file's PY_del_stmt case sat next to PY_pass_stmt and returned 0).
// shedskin_examples/block's Huffman `iterate()` is
//
//     del c[0]
//     root = iterate(c)
//
// so the list never shrank, `len(c) > 1` stayed true, and the binary
// blew its stack after 6800 frames -- having compiled with ZERO
// diagnostics. linalg's `del list1[lasti:n]` is the same shape.
//
// Lowered the way the equivalent assignment already is:
//
//     del o[i]       ->  o.__delitem__(i)
//     del o[i:j:k]   ->  o.__pyc_delslice__(i, j, k)
//
// issues/166: the slice form used to lower to `o[i:j] = []` -- a
// __pyc_setslice__ with an empty value, mirroring how list.__delitem__
// was itself written. That cannot express a strided delete. CPython
// REMOVES the selected elements and shrinks the list, where the
// equivalent store `o[::2] = []` is a ValueError, so the two arrive at
// the runtime indistinguishable and __pyc_delslice__ had to pin its step
// to 1 to keep contiguous deletes working. Going straight to
// __pyc_delslice__, which takes no value argument, lets the real step
// through -- and retires the empty literal, whose element channel
// asserted (falsely) that `[]`'s element type flows into the receiver.
//
// `del name` and `del o.attr` stay no-ops (but for a property's deleter,
// issues/007). Neither has an effect a
// compiled program can observe without a runtime binding model, and
// CPython's own observable effect -- a later NameError/AttributeError --
// is not modelled either.
static void emit_del_target(PyDAST *tgt, PycAST *ast, PycCompiler &ctx) {
  if (!tgt) return;
  if (tgt->kind == PY_tuple || tgt->kind == PY_testlist || tgt->kind == PY_exprlist) {
    for (auto c : tgt->children.values()) emit_del_target(c, ast, ctx);
    return;
  }
  bool saved = ctx.building_assign_target;
  bool saved_del = ctx.building_del_target;
  ctx.building_assign_target = true;
  ctx.building_del_target = true;
  build_if1_pyda(tgt, ctx);
  ctx.building_assign_target = saved;
  ctx.building_del_target = saved_del;
  PycAST *a = getAST(tgt, ctx);
  if (!a->is_object_index) {
    if1_gen(if1, &ast->code, a->code);
    // issues/007: `del o.NAME` for a name some class makes a property is
    // the call `o.__pyc_del_NAME__()`; dispatch picks that class's deleter
    // or the default, which does nothing (as `del o.attr` does below).
    if (a->is_member && a->sym && a->sym->name && pyc_is_deleter_name(a->sym->name) && !tgt->is_raw_field) {
      char acc[512];
      snprintf(acc, sizeof(acc), "__pyc_del_%s__", a->sym->name);
      call_method(&ast->code, ast, a->rval, make_symbol(acc), new_sym(ast), 0);
      emit_exc_check(&ast->code, ast, ctx);
    }
    return;
  }
  if (a->is_slice) {
    // The __pyc_delslice__ send is already complete inside a->code --
    // it takes (i, j, k) and no value -- so there is nothing to append.
    if1_gen(if1, &ast->code, a->code);
  } else {
    if1_gen(if1, &ast->code, a->code);
    call_method(&ast->code, ast, a->rval, make_symbol("__delitem__"), new_sym(ast), 1, a->sym);
    // `del l[i]` out of range and `del d[k]` for a missing key raise, as a
    // slice delete's bounds check does above (issues/175 measured the cost
    // of a check after every item READ; a `del` statement is rare).
    emit_exc_check(&ast->code, ast, ctx);
  }
}

static void build_if1_assign_target(PyDAST *tgt, PycAST *v, PycAST *ast, PycCompiler &ctx) {
  bool saved = ctx.building_assign_target;
  ctx.building_assign_target = true;
  build_if1_pyda(tgt, ctx);  // build the whole target tree once
  ctx.building_assign_target = saved;
  emit_assign_to_target(tgt, v->rval, &ast->code, ast, ctx);
}

// `cm.__exit__(type(exc), exc, None)`, or with three Nones when no exception
// is pending, and the check that an exception from __exit__ itself needs.
// The traceback is always None: pyc has no traceback objects.
static void emit_with_exit(Code **code, PycAST *ast, PycCompiler &ctx, Sym *cm, Sym *exc, Sym *result) {
  Sym *type = sym_nil;
  if (exc) {
    type = new_sym(ast);
    if1_send(if1, code, 3, 1, sym_primitive, make_symbol("typeof"), exc, type)->ast = ast;
  }
  call_method(code, ast, cm, make_symbol("__exit__"), result, 3, type, exc ? exc : sym_nil, sym_nil);
  emit_exc_check(code, ast, ctx);
}

// `return`, `break` and `continue` leave the `with` and `try ... finally`
// statements they are in, the innermost first: those of this function, and
// for the last two only those inside the loop. An exception from one __exit__
// is raised in what encloses that `with`. A `finally` suite is one piece of
// code whatever way it is reached, so the rest of the leaving waits on its
// far side (emit_finally), and `how` says that it is due.
enum { LEAVE_RETURN, LEAVE_BREAK, LEAVE_CONTINUE };
static cchar *leave_class[] = {"__pyc_leave_return__", "__pyc_leave_break__", "__pyc_leave_continue__"};
static cchar *leave_value[] = {"__pyc_leaving_return__", "__pyc_leaving_break__", "__pyc_leaving_continue__"};

static void emit_leave(Code **code, PycAST *ast, PycCompiler &ctx, int kind, Label *target) {
  int tries = ctx.try_stack.n;
  for (int i = ctx.with_stack.n - 1; i >= 0; i--) {
    WithCleanup &w = ctx.with_stack[i];
    if (w.fun != ctx.fun() || (kind != LEAVE_RETURN && w.loop_depth < ctx.loop_depth)) break;
    ctx.try_stack.n = w.try_depth;
    if (w.finally) {
      w.leave_to[kind] = target;
      Sym *value = new_sym(ast);
      Code *send = if1_send1(if1, code, ast);
      if1_add_send_arg(if1, send, resolve_global_class(leave_value[kind], ctx));
      if1_add_send_result(if1, send, value);
      if1_move(if1, code, value, w.how, ast);
      target = w.finally;
      break;
    }
    emit_with_exit(code, ast, ctx, w.cm_rval, nullptr, new_sym(ast));
  }
  ctx.try_stack.n = tries;
  if1_goto(if1, code, target)->ast = ast;
}

// A `finally` suite and what follows it. `w.how` is None when the statement
// ended normally, else the exception passing through or the value for the
// `return`, `break` or `continue`. It is one variable, told apart by class, so
// the analysis sees which of them happen: after `try: return f()` the code
// below the statement is dead, and does not add a None to the result.
//
// The suite runs with no exception pending. One left in the slot was taken
// by the check after the suite's first call that can raise for the call's own,
// and the rest of the suite did not run. An exception, `return`, `break` or
// `continue` of the suite's own replaces what was due, as in CPython.
static void emit_finally(PyDAST *suite, PycAST *ast, PycCompiler &ctx, WithCleanup &w, Label *outer) {
  if1_label(if1, &ast->code, ast, w.finally);
  build_if1_pyda(suite, ctx);
  if1_gen(if1, &ast->code, getAST(suite, ctx)->code);
  auto test = [&](Sym *cls, Label *yes) {
    Sym *is = new_sym(ast);
    if1_send(if1, &ast->code, 4, 1, sym_primitive, make_symbol("isinstance"), w.how, cls, is)->ast = ast;
    Code *ifc = if1_if_goto(if1, &ast->code, is, ast);
    Label *no = if1_alloc_label(if1);
    if1_if_label_true(if1, ifc, yes, ast);
    if1_if_label_false(if1, ifc, no, ast);
    return no;
  };
  for (int k = 0; k < 3; k++) {
    if (!w.leave_to[k]) continue;
    Label *yes = if1_alloc_label(if1), *no = test(resolve_global_class(leave_class[k], ctx), yes);
    if1_label(if1, &ast->code, ast, yes);
    emit_leave(&ast->code, ast, ctx, k, w.leave_to[k]);
    if1_label(if1, &ast->code, ast, no);
  }
  if (!outer) return;
  Label *Ldone = if1_alloc_label(if1), *Lraise = test(sym_nil_type, Ldone);
  if1_label(if1, &ast->code, ast, Lraise);
  if1_move(if1, &ast->code, w.how, exc_slot(ctx), ast);
  goto_exc_target(&ast->code, ast, ctx, outer);
  if1_label(if1, &ast->code, ast, Ldone);
}

static void build_if1_with_items(PyDAST *stmt_node, int item_idx, PycCompiler &ctx, PycAST *ast) {
  if (item_idx == stmt_node->children.n - 1) {
    PyDAST *body_node = stmt_node->children[item_idx];
    build_if1_pyda(body_node, ctx);
    PycAST *body = getAST(body_node, ctx);
    if1_gen(if1, &ast->code, body->code);
    return;
  }

  PyDAST *item_node = stmt_node->children[item_idx];
  PyDAST *cm_expr = item_node->children[0];
  
  build_if1_pyda(cm_expr, ctx);
  PycAST *cm = getAST(cm_expr, ctx);
  if1_gen(if1, &ast->code, cm->code);
  
  Sym *enter_val = new_sym(ast);
  call_method(&ast->code, ast, cm->rval, make_symbol("__enter__"), enter_val, 0);
  emit_exc_check(&ast->code, ast, ctx);
  
  if (item_node->children.n == 2) {
    PyDAST *tgt = item_node->children[1];
    PycAST temp_v;
    temp_v.rval = enter_val;
    build_if1_assign_target(tgt, &temp_v, ast, ctx);
  }
  
  // issues/030: `with`'s cleanup used to only fire on normal
  // fallthrough, `return`, and loop `break`/`continue` (via
  // ctx.with_stack below, unchanged) -- a `raise` inside the body (or
  // any call it makes) unwound straight past every enclosing
  // `__exit__` untouched, dropping its side effects AND its ability
  // to suppress the exception by returning truthy. Fixed by wrapping
  // the body/nested-items in a real ctx.try_stack frame, exactly
  // PY_try_stmt's own mechanism (see that case's comment for the
  // general shape): any raise or post-call check inside now routes to
  // Ldispatch instead of propagating untouched. Mirrors CPython's own
  // desugaring (PEP 343):
  //   VAR = EXPR.__enter__()
  //   try:
  //     BODY
  //   except BaseException as e:
  //     if not EXPR.__exit__(type(e), e, None): raise
  //   else:
  //     EXPR.__exit__(None, None, None)
  // -- built directly via IF1 primitives rather than literal AST
  // synthesis (this codebase has no AST-to-AST desugaring precedent;
  // issue 014's `yield from` established the same direct-construction
  // pattern for an equivalent try/except-shaped desugaring).
  Label *Ldispatch = if1_alloc_label(if1);
  Label *Ldone = if1_alloc_label(if1);

  ctx.with_stack.add(WithCleanup{cm->rval, ctx.loop_depth, ctx.fun(), ctx.try_stack.n});
  ctx.try_stack.add(PycTryFrame{Ldispatch, ctx.fun()});
  build_if1_with_items(stmt_node, item_idx + 1, ctx, ast);
  ctx.try_stack.n--;
  ctx.with_stack.n--;

  // Normal completion (body/nested items ran with no exception
  // pending).
  emit_with_exit(&ast->code, ast, ctx, cm->rval, nullptr, new_sym(ast));
  if1_goto(if1, &ast->code, Ldone)->ast = ast;

  if1_label(if1, &ast->code, ast, Ldispatch);
  Sym *exc = new_sym(ast);
  if1_move(if1, &ast->code, exc_slot(ctx), exc, ast);
  if1_move(if1, &ast->code, sym_nil, exc_slot(ctx), ast);
  // Always so. The test is for the analysis: the slot's type has None in
  // it, and None has no class for type(exc) to give.
  Sym *is_exc = build_isinstance_call(exc, resolve_global_class("BaseException", ctx), &ast->code, ast, ctx);
  Code *pending = if1_if_goto(if1, &ast->code, is_exc, ast);
  Label *Lpending = if1_alloc_label(if1);
  if1_if_label_true(if1, pending, Lpending, ast);
  if1_if_label_false(if1, pending, Ldone, ast);
  if1_label(if1, &ast->code, ast, Lpending);
  Sym *suppress_raw = new_sym(ast);
  emit_with_exit(&ast->code, ast, ctx, cm->rval, exc, suppress_raw);
  Sym *suppress_bool = new_sym(ast);
  call_method(&ast->code, ast, suppress_raw, sym___pyc_to_bool__, suppress_bool, 0);
  Label *Lpropagate = if1_alloc_label(if1);
  Code *ifcode = if1_if_goto(if1, &ast->code, suppress_bool, ast);
  if1_if_label_true(if1, ifcode, Ldone);
  if1_if_label_false(if1, ifcode, Lpropagate);
  if1_label(if1, &ast->code, ast, Lpropagate);
  if1_move(if1, &ast->code, exc, exc_slot(ctx), ast);
  // exc_transfer_target computed AFTER this with-item's own try_stack
  // frame was popped above, so it correctly resolves to whatever
  // encloses THIS with statement (an outer try/with, the function's
  // return label, or module-unhandled) -- exactly PY_try_stmt's
  // `escape` computation.
  goto_exc_target(&ast->code, ast, ctx, exc_transfer_target(ctx));

  if1_label(if1, &ast->code, ast, Ldone);
}

// issue 027 feature: find the function stored under `name` on class
// `cls`'s prototype, own or inherited: a has[] field whose alias is a
// function Sym (the method-field/alias convention set in
// build_syms_pyda's PY_funcdef/PY_decorated method branches;
// gen_class_pyda's inherited-field copy loop relies on the same
// links). Used by PY_power's class-qualified attribute resolution.
static Sym *find_class_method_fn(Sym *cls, cchar *name) {
  if (!cls || !name) return nullptr;
  // In MRO order: a diamond's other side comes before the shared base.
  Vec<Sym *> mro;
  c3_mro(cls, mro);
  if (!mro.n) mro.add(cls);
  for (Sym *k : mro)
    for (Sym *h : k->has)
      if (h && h->name && (!h->in || h->in == k || h->in->is_fun) && !strcmp(h->name, name) && h->alias &&
          h->alias->is_fun)
        return h->alias;
  for (Sym *inc : cls->includes)
    if (Sym *r = find_class_method_fn(inc, name)) return r;
  return nullptr;
}

// issues/014 + issues/115: fill in a generator's __pyc_generator__
// wrapper Fun -- call the coroutine body, wrap the handle it returns in
// a generator object, return that.
//
// `body_fn` is the coroutine body (yields become co_yield in cg.cc; its
// C return type is the handle there regardless of what FA infers).
// Calling it directly hands the caller a raw handle, which has no
// __iter__/__pyc_more__/__next__ -- so whatever names the generator
// (the public variable for a def, the class member for a method) names
// this wrapper instead. That keeps PY_for_stmt's generic
// __iter__/__pyc_more__/__next__ dispatch completely unmodified:
// `for v in gen():` just sees an ordinary object of an ordinary class.
//
// `dispatch0` becomes the wrapper's has[0], the thing a call site
// matches against: the wrapper Fun ITSELF for a plain def (the
// value-carried convention, since the call site reads the variable and
// calls the value), or a placeholder specialized to the method's name
// symbol for a method (name dispatch through the period send). This is
// the only structural difference between the two cases.
//
// Positional-only argument forwarding: body_fn->has (set by if1_closure
// -- see gen_fun_pyda) has its own has[0] convention at index 0 and the
// real parameters, in order, at has[1..], already built by the ordinary
// build_syms/build_if1 pipeline (get_syms_args_pyda) including whatever
// type constraints the user's annotations gave them. The wrapper
// doesn't need its own copies -- it's a pure passthrough, so type
// checking still happens where it already did, at the forwarding call
// site against body_fn's real formal pattern. Fresh Syms (not
// body_fn's own) because a formal Sym is tied to the Fun it was built
// for; sharing identity across two Funs wasn't risked here.
// issues/182: the wrapper's formals mirror the body's names and kinds
// (`*args`, keyword-only, `**kw`), so a call binds as CPython binds it. For
// a METHOD that includes `self`, which forwards like any other formal.
// `carrier`: for a capturing generator, the body's formal that receives
// the closure carrier; the wrapper's own dispatch formal (dispatch0, the
// carrier the call site called) is forwarded into it.
static void build_generator_wrapper(Sym *wrapper, Sym *body_fn, Sym *dispatch0, PycAST *ast, PycCompiler &ctx,
                                    Sym *carrier = nullptr) {
  int lvl = 0;
  PycSymbol *gen_cls_ps = find_PycSymbol(ctx, cannonicalize_string("__pyc_generator__"), &lvl);
  if (!gen_cls_ps || !gen_cls_ps->sym)
    fail("error line %d, internal: __pyc_generator__ not found (issues/014)", ctx.lineno);
  // issues/171 #7: the generator object exists BEFORE the coroutine body
  // is created, because the body receives it (its hidden `retcell`
  // formal, gen_retcell) to store its return value in. Creating the
  // coroutine runs none of the body, so nothing reads it early; the
  // handle is bound once the body call has produced it (__pyc_bind__).
  Sym *retcell = ctx.gen_retcell.get(body_fn);
  if (!retcell) fail("error line %d, internal: generator has no return cell (issues/171)", ctx.lineno);
  Code *wbody = 0;
  Code *ctor_send = if1_send1(if1, &wbody, ast);
  if1_add_send_arg(if1, ctor_send, gen_cls_ps->sym);
  Sym *gen_inst = new_sym(ast);
  if1_add_send_result(if1, ctor_send, gen_inst);
  Vec<Sym *> wrapper_formals;
  Code *call_send = if1_send1(if1, &wbody, ast);
  if1_add_send_arg(if1, call_send, body_fn);
  bool body_starred = false;
  for (Sym *h : body_fn->has.values())
    if (ctx.star_formals.set_in(h) || ctx.dstar_formals.set_in(h)) body_starred = true;
  for (int i = 1; i < body_fn->has.n; i++) {
    if (body_fn->has[i] == retcell) {
      if1_add_send_arg(if1, call_send, gen_inst);
      continue;
    }
    if (carrier && body_fn->has[i] == carrier) {
      if1_add_send_arg(if1, call_send, dispatch0);
      continue;
    }
    // issues/182: the wrapper is what a call of the generator binds, so it
    // has the body's signature: each formal's name (for a keyword
    // argument) and its kind. Its own `*args` and `**kw` formals are marked
    // is_rest, since they already hold the packed tuple and dict, and the
    // body is then called with one positional actual per formal. Otherwise
    // a keyword-only formal is passed by name, as it must be.
    Sym *bf = body_fn->has[i];
    Sym *wf = new_sym(ast, bf->name);
    if (ctx.star_formals.set_in(bf)) ctx.star_formals.set_add(wf), wf->is_rest = 1;
    if (ctx.dstar_formals.set_in(bf)) ctx.dstar_formals.set_add(wf), wf->is_rest = 1;
    if (ctx.kwonly_formals.set_in(bf)) ctx.kwonly_formals.set_add(wf);
    wrapper_formals.add(wf);
    if1_add_send_arg(if1, call_send, wf, !body_starred && ctx.kwonly_formals.set_in(bf) ? bf->name : nullptr);
  }
  Sym *handle_result = new_sym(ast);
  if1_add_send_result(if1, call_send, handle_result);
  // The body's return value is the coroutine handle. It passes through an
  // opaque C call so that no constant can stand in for it (issues/114).
  int int_lvl = 0;
  PycSymbol *int_cls_ps = find_PycSymbol(ctx, cannonicalize_string("int"), &int_lvl);
  Sym *int_type = (int_cls_ps && int_cls_ps->sym) ? int_cls_ps->sym : sym_int64;
  Code *hsend = if1_send1(if1, &wbody, ast);
  if1_add_send_arg(if1, hsend, sym_primitive);
  if1_add_send_arg(if1, hsend, sym___pyc_c_call__);
  if1_add_send_arg(if1, hsend, int_type);
  if1_add_send_arg(if1, hsend, make_string("_CG_generator_handle"));
  if1_add_send_arg(if1, hsend, int_type);
  if1_add_send_arg(if1, hsend, handle_result);
  Sym *opaque_handle = new_sym(ast);
  if1_add_send_result(if1, hsend, opaque_handle);
  hsend->rvals.v[2]->is_fake = 1;
  hsend->rvals.v[4]->is_fake = 1;
  Sym *bind_result = new_sym(ast);
  call_method(&wbody, ast, gen_inst, make_symbol("__pyc_bind__"), bind_result, 1, opaque_handle);
  if1_move(if1, &wbody, gen_inst, wrapper->ret, ast);
  if1_send(if1, &wbody, 4, 0, sym_primitive, sym_reply, wrapper->cont, wrapper->ret)->ast = ast;
  Vec<Sym *> was;
  was.add(dispatch0);
  for (Sym *wf : wrapper_formals.values()) was.add(wf);
  if1_closure(if1, wrapper, wbody, was.n, was.v);
}

// issues/261: a @classmethod called on an INSTANCE is dispatched on the
// instance's class, as an ordinary method is. So it has a second function,
// found by dispatch alone (the class's member stays the method, for `C.g`):
//
//   def g(self, <params>): return <the class method>(self.__class__, <params>)
//
// Formals carry their names and kinds, as a generator's wrapper's do; the
// shared AST gives the defaults (finalize_function: `self` is where `cls` is).
static void build_instance_forwarder(Sym *target, Sym *cls, PycAST *ast, PycCompiler &ctx) {
  Sym *fn = new_fun(ast);
  fn->in = cls;
  ctx.instance_forwarders.put(fn, target);
  fn->nesting_depth = target->nesting_depth;
  Vec<Sym *> as;
  as.add(new_sym(ast));
  as[0]->must_implement_and_specialize(if1_make_symbol(if1, ast->rval->name));
  fn->self = new_sym(ast, "self");
  fn->self->must_implement_and_specialize(cls);
  as.add(fn->self);
  Code *body = 0;
  Sym *cv = new_sym(ast);
  if1_send(if1, &body, 3, 1, sym_primitive, make_symbol("typeof"), fn->self, cv)->ast = ast;
  Code *send = if1_send1(if1, &body, ast);
  if1_add_send_arg(if1, send, target);
  if1_add_send_arg(if1, send, cv);
  bool starred = false;
  for (Sym *h : target->has.values())
    if (ctx.star_formals.set_in(h) || ctx.dstar_formals.set_in(h)) starred = true;
  for (int i = 2; i < target->has.n; i++) {
    Sym *tf = target->has[i];
    Sym *wf = new_sym(ast, tf->name);
    if (ctx.star_formals.set_in(tf)) ctx.star_formals.set_add(wf), wf->is_rest = 1;
    if (ctx.dstar_formals.set_in(tf)) ctx.dstar_formals.set_add(wf), wf->is_rest = 1;
    if (ctx.kwonly_formals.set_in(tf)) ctx.kwonly_formals.set_add(wf);
    as.add(wf);
    if1_add_send_arg(if1, send, wf, !starred && ctx.kwonly_formals.set_in(tf) ? tf->name : nullptr);
  }
  Sym *t = new_sym(ast);
  if1_add_send_result(if1, send, t);
  if1_move(if1, &body, t, fn->ret, ast);
  if1_send(if1, &body, 4, 0, sym_primitive, sym_reply, fn->cont, fn->ret)->ast = ast;
  if1_closure(if1, fn, body, as.n, as.v);
}

static int build_if1_pyda(PyDAST *n, PycCompiler &ctx) {
  if (!n) return 0;
  PycAST *ast = getAST(n, ctx);
  ctx.node = n;
  ctx.lineno = n->line;

  switch (n->kind) {
    case PY_suite:
      build_if1_statements(n, ctx, &ast->code);
      return 0;

    case PY_funcdef: {
      // Re-enter scope from build_syms pass and generate closure
      reenter_scope_pyda(n, ctx);
      // issues/001: a nested def capturing enclosing-function locals gets
      // the same treatment as a capturing lambda (see PY_lambda below) --
      // fn->self must exist *before* the body is walked, since PY_name's
      // self.field rewrite for a captured-name reference needs it already
      // set at the point that reference is processed.
      Sym *closure_cls = ast->closure_cls;
      if (closure_cls) {
        // fn->self lives on the INTERNAL function Sym (ast->sym) --
        // gen_fun_pyda reads it from there; since issues/007's split
        // identity, ast->rval is the public-name variable, not the fn.
        ast->sym->self = new_sym(ast);
        ast->sym->self->must_implement_and_specialize(closure_cls);
      }
      // A plain-def generator's wrapper exists before its body is walked,
      // so a recursive self-reference in the body can name it (see
      // gen_def_wrapper). Same conditions as the branch below that builds
      // it: a generator, not a method (those have gen_method_wrapper), not
      // a capturing closure, and with a public name distinct from the body.
      if (ast->sym->is_generator && !closure_cls && ast->rval && ast->rval != ast->sym &&
          !ctx.gen_method_wrapper.get(ast->sym) && !ctx.gen_def_wrapper.get(ast->sym)) {
        Sym *wrapper = new_fun(ast);
        wrapper->nesting_depth = ast->sym->nesting_depth;
        ctx.gen_def_wrapper.put(ast->sym, wrapper);
      }
      // issues/171 #7: the return-value cell, for exactly the generators
      // that get a wrapper below (the method-wrapper and plain-def-wrapper
      // branches after gen_fun_pyda) -- the wrapper is what fills it.
      if (ast->sym->is_generator && ast->rval && ast->rval != ast->sym) {
        Sym *gmw = ctx.gen_method_wrapper.get(ast->sym);
        bool is_meth = ast->rval->alias == ast->sym || (gmw && ast->rval->alias == gmw);
        if (is_meth ? gmw != nullptr : true) ctx.gen_retcell.put(ast->sym, new_sym(ast));
      }
      // Process default exprs (pre-scope in build_syms)
      PyDAST *params = n->children[1];
      PyDAST *varargsl = (params->children.n > 0) ? params->children[0] : nullptr;
      build_default_exprs(varargsl, ctx);
      // Process body (recurse to set up child AST codes)
      if (n->children.n >= 3) {
        PyDAST *body_node = n->children[2];
        if (body_node->kind == PY_suite) {
          build_if1_statements(body_node, ctx);
        } else {
          build_if1_pyda(body_node, ctx);
        }
      }
      gen_fun_pyda(n, ast, ctx);
      // issues/115: the enclosing scope's `in` -- for a method, the
      // class its wrapper's `self` formal must be specialized against.
      // Read before exit_scope, the same place and way gen_fun_pyda
      // reads it.
      Sym *fd_enclosing_in = ctx.scope_stack.n >= 2 ? ctx.scope_stack[ctx.scope_stack.n - 2]->in : nullptr;
      exit_scope(ctx);
      // issues/007 split identity: bind the public-name variable
      // (ast->rval) to the function value. For a capturing nested def
      // (issues/001) the value is the closure-carrier instance; for a
      // plain def it is the internal function Sym itself. Methods
      // (recognized by the alias link set in build_syms_pyda) are
      // installed into the class via the setter emitted there and get
      // no variable binding.
      //
      // issues/115: a generator method's member alias is its WRAPPER,
      // not ast->sym, so recognizing the method case has to accept
      // either. Without this it fell through to the plain-def branch
      // below and bound a second wrapper to a variable no one reads.
      Sym *gen_method_wrapper = ctx.gen_method_wrapper.get(ast->sym);
      bool fd_is_method =
          ast->rval && (ast->rval->alias == ast->sym || (gen_method_wrapper && ast->rval->alias == gen_method_wrapper));
      if (fd_is_method && gen_method_wrapper) {
        // The class member already names this wrapper (the setter
        // build_syms_pyda emitted); all that is left is its body. Its
        // has[0] is a placeholder specialized to the method's name
        // symbol, exactly as gen_fun_pyda builds for an ordinary
        // method, so the period send at `p.moves()` resolves to it --
        // and has[1], the forwarded `self`, is specialized to the class
        // so it cannot capture a same-named method on some other type.
        Sym *dispatch0 = new_sym(ast);
        dispatch0->must_implement_and_specialize(if1_make_symbol(if1, ast->rval->name));
        build_generator_wrapper(gen_method_wrapper, ast->sym, dispatch0, ast, ctx);
        if (fd_enclosing_in && gen_method_wrapper->has.n > 1) {
          gen_method_wrapper->self = gen_method_wrapper->has[1];
          gen_method_wrapper->self->must_implement_and_specialize(fd_enclosing_in);
        }
      } else if (closure_cls) {
        // A capturing generator gets a wrapper too, dispatched on the
        // carrier (dispatch0 specialized to the closure class, as the body's
        // as[0] was), which forwards the carrier into the body. The name
        // is still bound to the carrier instance.
        if (ast->sym->is_generator) {
          Sym *wrapper = new_fun(ast);
          wrapper->nesting_depth = ast->sym->nesting_depth;
          Sym *dispatch0 = new_sym(ast);
          dispatch0->must_implement_and_specialize(closure_cls);
          build_generator_wrapper(wrapper, ast->sym, dispatch0, ast, ctx, ast->sym->self);
        }
        Sym *inst = build_closure_instance_pyda(closure_cls, ast, &ast->code, ctx);
        if1_move(if1, &ast->code, inst, ast->rval, ast);
      } else if (!fd_is_method && ast->rval != ast->sym && ast->sym->is_generator) {
        // issues/014: the PUBLIC name is bound to a synthesized wrapper
        // rather than to the coroutine body -- same "public name !=
        // internal Fun" split already used for ordinary defs, one level
        // further. See build_generator_wrapper for what it builds and
        // why. has[0] is the wrapper itself (the value-carried
        // convention): call sites read the variable and call the value.
        Sym *wrapper = ctx.gen_def_wrapper.get(ast->sym);
        if (!wrapper) {
          wrapper = new_fun(ast);
          wrapper->nesting_depth = ast->sym->nesting_depth;
        }
        build_generator_wrapper(wrapper, ast->sym, wrapper, ast, ctx);
        if1_move(if1, &ast->code, wrapper, ast->rval, ast);
      } else if (!fd_is_method && ast->rval != ast->sym) {
        // rval == sym is the legacy direct binding (non-RECORD
        // class-body defs) -- no variable to bind.
        if1_move(if1, &ast->code, ast->sym, ast->rval, ast);
      }
      return 0;
    }

    case PY_decorated: {
      PyDAST *def = n->children.last();
      // Process decorators
      for (int i = 0; i < n->children.n - 1; i++) build_if1_pyda(n->children[i], ctx);
      if (def->kind == PY_funcdef) {
        PycAST *def_ast = getAST(def, ctx);
        reenter_scope_pyda(def, ctx);
        // issues/001 via issues/171 #12: a capturing nested def is
        // decorated as its closure-carrier instance, exactly as PY_funcdef
        // binds it; fn->self must exist before the body is walked.
        Sym *closure_cls = def_ast->closure_cls;
        if (closure_cls) {
          def_ast->sym->self = new_sym(def_ast);
          def_ast->sym->self->must_implement_and_specialize(closure_cls);
        }
        // issues/181: a decorated GENERATOR gets what PY_funcdef gives an
        // undecorated one -- the return/send cell (before the body is
        // walked, since `return` and `x = yield` read it) and a wrapper that
        // creates the generator object (after gen_fun_pyda). The decorators
        // then apply to the wrapper, the function CPython's `def` produces.
        // A capturing one is dispatched on its closure carrier, which stays
        // the value decorated, as in PY_funcdef's closure branch.
        bool dec_gen = def_ast->sym->is_generator;
        if (dec_gen) ctx.gen_retcell.put(def_ast->sym, new_sym(def_ast));
        PyDAST *params = def->children[1];
        PyDAST *varargsl = (params->children.n > 0) ? params->children[0] : nullptr;
        build_default_exprs(varargsl, ctx);
        if (def->children.n >= 3) {
          PyDAST *bn = def->children[2];
          if (bn->kind == PY_suite) build_if1_statements(bn, ctx);
          else build_if1_pyda(bn, ctx);
        }
        gen_fun_pyda(def, def_ast, ctx);
        exit_scope(ctx);
        Sym *gen_wrapper = nullptr;
        if (dec_gen && closure_cls) {
          Sym *wrapper = new_fun(def_ast);
          wrapper->nesting_depth = def_ast->sym->nesting_depth;
          Sym *dispatch0 = new_sym(def_ast);
          dispatch0->must_implement_and_specialize(closure_cls);
          build_generator_wrapper(wrapper, def_ast->sym, dispatch0, def_ast, ctx, def_ast->sym->self);
        } else if (dec_gen) {
          // A marker method's wrapper already exists: build_syms installed it
          // as the class member.
          gen_wrapper = ctx.gen_def_wrapper.get(def_ast->sym);
          if (!gen_wrapper) {
            gen_wrapper = new_fun(def_ast);
            gen_wrapper->nesting_depth = def_ast->sym->nesting_depth;
            ctx.gen_def_wrapper.put(def_ast->sym, gen_wrapper);
          }
          build_generator_wrapper(gen_wrapper, def_ast->sym, gen_wrapper, def_ast, ctx);
        }
        if (def_ast->is_classmethod && ctx.in_class() && ctx.cls()->type_kind == Type_RECORD && def_ast->sym->has.n > 1)
          build_instance_forwarder(gen_wrapper ? gen_wrapper : def_ast->sym, ctx.cls(), def_ast, ctx);
        // issues/007: actually APPLY the decorators. With split
        // identity (build_syms_pyda), the def's public name
        // (def_ast->rval) is an ordinary variable and the raw
        // function is the internal Sym (def_ast->sym) -- so
        // decoration is just `name = dN(...(d1(fn)))`, ordinary
        // sends and moves. Decorators apply bottom-up (innermost
        // first), each one's expression evaluated just before its
        // application. Only plain-name decorators (optionally with
        // an argument list, applied as `d(args)(fn)`) are handled;
        // dotted names keep the historical silent no-op.
        Sym *carrier = closure_cls ? build_closure_instance_pyda(closure_cls, def_ast, &def_ast->code, ctx) : nullptr;
        Sym *cur = carrier ? carrier : gen_wrapper ? gen_wrapper : def_ast->sym;
        Sym *undecorated = cur;
        for (int i = n->children.n - 2; i >= 0; i--) {
          PyDAST *child = n->children[i];
          Vec<PyDAST *> decs;
          if (child->kind == PY_suite) {
            for (auto c : child->children.values()) decs.add(c);
          } else
            decs.add(child);
          for (int di = decs.n - 1; di >= 0; di--) {
            PyDAST *dec = decs[di];
            if (dec->kind != PY_decorator || dec->children.n < 1) continue;
            // issue 027 feature: @staticmethod/@classmethod are
            // definition markers consumed during build_syms_pyda,
            // not runtime decorators -- never applied.
            if (!(dec->children.n >= 2 && dec->children[1]->kind == PY_arglist) &&
                (decorator_name_is(dec->children[0]->str_val, "staticmethod") ||
                 decorator_name_is(dec->children[0]->str_val, "classmethod") ||
                 decorator_name_is(dec->children[0]->str_val, "__pyc_metamethod__")))
              continue;
            PyDAST *fname_node = dec->children[0];
            PycAST *fname_ast = getAST(fname_node, ctx);
            Sym *dval = fname_ast->rval;
            if (!dval && fname_node->str_val && !strchr(fname_node->str_val, '.')) {
              // PY_dotted_name is a leaf with no build_syms case, so
              // no rval was set; resolve a plain name through the
              // scope stack ourselves. The decorator is an ordinary
              // variable under issues/007's split identity -- read it
              // through a fresh temp (the issues/031 load pattern).
              int lvl = 0;
              PycSymbol *dps = find_PycSymbol(ctx, cannonicalize_string(fname_node->str_val), &lvl);
              if (dps && dps->sym) {
                Sym *t = new_sym(ast);
                if1_move(if1, &def_ast->code, dps->sym, t, ast);
                dval = t;
              }
            }
            if (!dval && fname_node->str_val && strchr(fname_node->str_val, '.')) {
              // issues/171 #13: a dotted decorator (`@mod.dec`, `@obj.attr`)
              // was a silent no-op. Resolve it: the first name through the
              // scope stack (or as a module), then one attribute read per
              // remaining segment.
              char *path = dupstr(fname_node->str_val);
              for (char *e = path + strlen(path); e > path && isspace((unsigned char)e[-1]);) *--e = 0;
              char *seg = strtok(path, ".");
              int lvl = 0;
              PycSymbol *dps = seg ? find_PycSymbol(ctx, cannonicalize_string(seg), &lvl) : nullptr;
              Sym *v = nullptr;
              if (dps && (intptr_t)dps > (intptr_t)NONLOCAL_DEF && dps->sym) {
                v = dps->sym;
                // A class reference keeps its Sym (its ->self is the
                // class value, as in PY_power's class-qualified access).
                if (!v->is_module && !(v->self && v->type_kind == Type_RECORD)) {
                  Sym *t = new_sym(ast);
                  if1_move(if1, &def_ast->code, v, t, ast);
                  v = t;
                }
              }
              for (seg = strtok(nullptr, "."); v && seg; seg = strtok(nullptr, ".")) {
                if (v->is_module) {
                  v = pyc_module_member(v, seg, ctx);
                  continue;
                }
                if (v->self && v->type_kind == Type_RECORD) {
                  Sym *mfn = find_class_method_fn(v, cannonicalize_string(seg));
                  if (mfn && mfn->is_static_method) {
                    v = mfn;
                    continue;
                  }
                  v = v->self;
                }
                Sym *t = new_sym(ast);
                Code *send = if1_send(if1, &def_ast->code, 4, 1, sym_operator, v, sym_period,
                                      make_symbol(cannonicalize_string(seg)), t);
                send->ast = ast;
                send->partial = Partial_OK;
                v = t;
              }
              dval = v;
            }
            // issues/171 #13: an unapplied decorator changes the program, so
            // it is refused in every mode, never skipped.
            if (!dval)
              fail("error line %d: decorator '%s' cannot be resolved; pyc refuses rather than ignore it "
                   "(issues/007)",
                   dec->line, fname_node->str_val ? fname_node->str_val : "?");
            if1_gen(if1, &def_ast->code, fname_ast->code);
            if (dec->children.n >= 2 && dec->children[1]->kind == PY_arglist) {
              // @d(args): evaluate d(args) first, then apply.
              PyDAST *arglist = dec->children[1];
              Code *send = if1_send1(if1, &def_ast->code, ast);
              if1_add_send_arg(if1, send, dval);
              // Keyword arguments as an ordinary call passes them
              // (`@lru_cache(maxsize=None)`): the value under its name. They
              // were added as positionals with a null value, and the null
              // asserted in if1_add_send_arg (issues/207).
              for (auto a : arglist->children.values()) {
                if (a->kind == PY_star_arg || a->kind == PY_dstar_arg)
                  fail("error line %d: '*' and '**' unpacking in a decorator's arguments is not supported (issues/207)",
                       dec->line);
                if (a->kind == PY_keyword_arg) {
                  PycAST *vast = getAST(a->children[1], ctx);
                  if1_gen(if1, &def_ast->code, vast->code);
                  if1_add_send_arg(if1, send, vast->rval, cannonicalize_string(a->children[0]->str_val));
                  continue;
                }
                PycAST *aast = getAST(a, ctx);
                if1_gen(if1, &def_ast->code, aast->code);
                if1_add_send_arg(if1, send, aast->rval);
              }
              Sym *dv2 = new_sym(ast);
              if1_add_send_result(if1, send, dv2);
              dval = dv2;
            }
            Sym *res = new_sym(ast);
            if1_send(if1, &def_ast->code, 2, 1, dval, cur, res)->ast = ast;
            cur = res;
          }
        }
        // Marker methods (@staticmethod/@classmethod) use the method-
        // FIELD shape (rval->alias == sym, installed via the setter
        // emitted in build_syms_pyda) -- no variable binding, same rule
        // as PY_funcdef's fd_is_method.
        if (!(def_ast->rval &&
              (def_ast->rval->alias == def_ast->sym || (gen_wrapper && def_ast->rval->alias == gen_wrapper))))
          if1_move(if1, &def_ast->code, cur, def_ast->rval, ast);
        // issues/007: a METHOD is found by dispatch on its function, so the
        // value a decorator makes of it never reaches a call: it was bound
        // to a class-body variable nothing reads, leaving the method
        // undecorated with no diagnostic. hoist_decorated_method
        // (python_ifa_main.cc) gives the common case a slot; what is left
        // here is what it could not move out of the class.
        if (cur != undecorated && ctx.in_class() && ctx.cls()->type_kind == Type_RECORD)
          fail("error line %d: the decorator on method '%s' cannot be applied: the method takes *args or "
               "keyword-only parameters, uses super() or a __private name, or its class is not at module "
               "level; pyc refuses rather than ignore it (issues/007)",
               n->line, def_ast->rval->name ? def_ast->rval->name : "?");
        // issues/171 #12: the body reads its own name through the carrier
        // (maybe_synthesize_closure_pyda); give it the decorated value.
        if (carrier && closure_cls->has.in(def_ast->rval))
          if1_send(if1, &def_ast->code, 5, 1, sym_operator, carrier, sym_setter,
                   if1_make_symbol(if1, def_ast->rval->name), cur, new_sym(ast))
              ->ast = ast;
        ast->rval = def_ast->rval;
        ast->code = def_ast->code;
      } else if (def->kind == PY_classdef) {
        PycAST *def_ast = getAST(def, ctx);
        // Scan decorators.  @vector("s") is builtin-only (it sets
        // up the trailing-array layout used by `bytearray`).
        // @pyc_struct works for any class (issue 015) — it sets
        // is_value_type on the class Sym, which the IFA's
        // set_value_for_value_classes pass then lifts through
        // `implements` to subclasses.
        char *vector_size = nullptr;
        bool derive_compare = false;  // issue 068: @pyc_compare
        for (int i = 0; i < n->children.n - 1; i++) {
          PyDAST *child = n->children[i];
          // Decorators may be wrapped in a PY_suite or be direct PY_decorator nodes
          Vec<PyDAST *> decs;
          if (child->kind == PY_suite) {
            for (auto c : child->children.values()) decs.add(c);
          } else {
            decs.add(child);
          }
          for (auto dec : decs.values()) {
            if (dec->kind != PY_decorator || dec->children.n < 1) continue;
            PyDAST *fname_node = dec->children[0];
            cchar *fname = (fname_node->kind == PY_dotted_name || fname_node->kind == PY_name)
                            ? fname_node->str_val : nullptr;
            if (!fname) continue;
            if (ctx.is_builtin() && strcmp(fname, "vector") == 0 &&
                dec->children.n >= 2) {
              // @vector("s") — extract string arg from arglist
              PyDAST *arglist = dec->children[1];
              if (arglist->kind == PY_arglist && arglist->children.n > 0) {
                PyDAST *arg = arglist->children[0];
                if (arg->kind == PY_string && arg->str_val) {
                  cchar *s = arg->str_val;
                  int len = strlen(s);
                  char *inner = (char *)MALLOC(len + 1);
                  if (len >= 2 && (s[0] == '"' || s[0] == '\'')) {
                    strncpy(inner, s + 1, len - 2);
                    inner[len - 2] = 0;
                  } else {
                    strcpy(inner, s);
                  }
                  vector_size = inner;
                  def_ast->sym->is_vector = 1;
                  if (!def_ast->sym->element) def_ast->sym->element = new_sym(def_ast);
                }
              }
            } else if (strcmp(fname, "pyc_struct") == 0) {
              // @pyc_struct — POD/value-type record opt-in
              // (issue 015).  No args required; an empty
              // arglist `@pyc_struct()` is also accepted.
              // set_value_for_value_classes (ifa/if1/ast.cc)
              // then lifts the bit transitively through
              // `implements` so subclasses inherit.
              def_ast->sym->is_value_type = 1;
            } else if (strcmp(fname, "pyc_compare") == 0) {
              // @pyc_compare (issue 068) — derive a field-wise
              // __eq__ for this record (the class side of the
              // derive / field-fold framework). Opt-in: Python
              // classes default to identity __eq__.
              derive_compare = true;
            }
          }
        }
        reenter_scope_pyda(def, ctx);
        {
          PyDAST *bn = def->children.last();
          if (bn->kind == PY_suite) build_if1_statements(bn, ctx);
          else build_if1_pyda(bn, ctx);
        }
        gen_class_pyda(def, def_ast, ctx, vector_size, derive_compare);
        exit_scope(ctx);
        ast->rval = def_ast->rval;
        ast->code = def_ast->code;
      }
      return 0;
    }

    case PY_classdef: {
      reenter_scope_pyda(n, ctx);
      // Process base class exprs
      for (int i = 1; i < n->children.n - 1; i++) build_if1_pyda(n->children[i], ctx);
      // Process body (last child = PY_suite or single stmt)
      {
        PyDAST *bn = n->children.last();
        if (bn->kind == PY_suite) build_if1_statements(bn, ctx);
        else build_if1_pyda(bn, ctx);
      }
      gen_class_pyda(n, ast, ctx);
      exit_scope(ctx);
      return 0;
    }

    case PY_lambda: {
      // Re-enter scope from build_syms pass
      reenter_scope_pyda(n, ctx);
      // A lambda always returns its body expression's value, so it is a
      // value-returning function. This MUST be set before the body is
      // walked below: a can-raise call in the body emits goto_exc_target,
      // whose `!fun_returns_value` guard would otherwise inject a spurious
      // `sym_nil` into the lambda's ret on the raise edge (giving e.g.
      // `bool | None`), exactly the nil-move a `def` with an explicit
      // `return` correctly avoids. (ifa/issues/071 Source B.)
      ast->rval->fun_returns_value = 1;
      Sym *closure_cls = ast->closure_cls;
      if (closure_cls) {
        // issues/001: fn->self must exist *before* the body is walked
        // below -- PY_name's self.field rewrite for a captured-name
        // reference needs ctx.fun()->self already set at the point that
        // reference is processed, not merely by the time gen_lambda_pyda
        // (which reuses the body's already-computed code/rval) runs
        // afterward.
        ast->rval->self = new_sym(ast);
        ast->rval->self->must_implement_and_specialize(closure_cls);
      }
      PyDAST *varargsl = (n->children.n > 0 && n->children[0]->kind == PY_varargslist) ? n->children[0] : nullptr;
      build_default_exprs(varargsl, ctx);
      build_if1_pyda(n->children.last(), ctx);
      gen_lambda_pyda(n, ast, ctx);
      exit_scope(ctx);
      if (closure_cls) ast->rval = build_closure_instance_pyda(closure_cls, ast, &ast->code, ctx);
      return 0;
    }

    case PY_return_stmt: {
      // issues/171 #7: a wrapped generator's return value goes into its
      // own __pyc_generator__ object (gen_retcell), not into fn->ret --
      // fn->ret is the YIELD channel, and sharing it made `yield 1;
      // return "s"` an {int, str} that could not be typed, while the
      // value itself was cast through an int (an address for a str).
      Sym *retcell = ctx.fun()->is_generator ? ctx.gen_retcell.get(ctx.fun()) : nullptr;
      if (n->children.n > 0) {
        build_if1_pyda(n->children[0], ctx);
        PycAST *val = getAST(n->children[0], ctx);
        ctx.fun()->fun_returns_value = 1;
        if1_gen(if1, &ast->code, val->code);
        if (retcell)
          if1_send(if1, &ast->code, 5, 1, sym_operator, retcell, sym_setter, if1_make_symbol(if1, "retval"), val->rval,
                   new_sym(ast))->ast = ast;
        else
          if1_move(if1, &ast->code, val->rval, ctx.fun()->ret, ast);
      } else if (retcell) {
        // A bare `return` is None. Redundant with the store at body entry
        // when the generator never returns a value (gen_fun_pyda), but
        // this statement cannot know that yet: a `return X` later in the
        // body may still set fun_returns_value.
        if1_send(if1, &ast->code, 5, 1, sym_operator, retcell, sym_setter, if1_make_symbol(if1, "retval"), sym_nil,
                 new_sym(ast))->ast = ast;
      } else if (!ctx.fun()->is_generator)
        if1_move(if1, &ast->code, sym_nil, ctx.fun()->ret, ast);
      // issues/114: a bare `return` inside a GENERATOR contributes
      // nothing to fn->ret. It used to move int64_constant(0), to stay
      // "consistent with gen_fun_pyda's int64-typed default reply" --
      // but that default reply is gone (it was what pinned the whole
      // value channel to int, the bug this issue is about), so all the
      // move does now is manufacture an int arm in a channel that
      // otherwise carries whatever the body yields. A tuple-yielding
      // generator with a bare `return` in it aborted outright with
      // "matching function not found" on the resulting {int, tuple}.
      // Same reasoning as the raise edge, which already skips its own
      // nil move for generators (goto_exc_target above), and as the two
      // `return self.nextval` sites in __pyc__/09_generator.py.
      //
      // The return VALUE does not travel through fn->ret at all for a
      // wrapped generator (issues/171 #7): see gen_retcell above.
      
      emit_leave(&ast->code, ast, ctx, LEAVE_RETURN, ast->label[0]);
      return 0;
    }

    case PY_assign: {
      // children: [target0, ..., value] (last is value)
      PyDAST *val_node = n->children.last();
      build_if1_pyda(val_node, ctx);
      PycAST *v = getAST(val_node, ctx);
      if1_gen(if1, &ast->code, v->code);
      for (int i = 0; i < n->children.n - 1; i++) {
        PyDAST *tgt = n->children[i];
        build_if1_assign_target(tgt, v, ast, ctx);
      }
      return 0;
    }

    case PY_namedexpr_test: {
      PyDAST *tgt = n->children[0];
      PyDAST *val_node = n->children[1];
      build_if1_pyda(val_node, ctx);
      PycAST *v = getAST(val_node, ctx);
      if1_gen(if1, &ast->code, v->code);
      build_if1_pyda(tgt, ctx);
      PycAST *a = getAST(tgt, ctx);
      if1_gen(if1, &ast->code, a->code);
      if (a->is_member) {
        emit_member_store(&ast->code, ast, tgt, a->rval, a->sym, v->rval, new_sym(ast), ctx);
      } else if (a->is_object_index) {
        if (a->is_slice) {
          if1_add_send_arg(if1, find_send(a->code), v->rval);
          emit_exc_check(&ast->code, a, ctx);  // issues/175
        } else {
          call_method(&ast->code, ast, a->rval, sym___setitem__, new_sym(ast), 2, a->sym, v->rval);
          emit_subscript_check(&ast->code, ast, ctx);  // issues/175
        }
      } else {
        if1_move(if1, &ast->code, v->rval, a->sym, a);
      }
      ast->rval = v->rval; // Return the assigned value
      return 0;
    }

    case PY_annassign: {
      if (n->children.n == 3) {
        PyDAST *tgt = n->children[0];
        PyDAST *val_node = n->children[2];
        build_if1_pyda(val_node, ctx);
        PycAST *v = getAST(val_node, ctx);
        if1_gen(if1, &ast->code, v->code);
        build_if1_pyda(tgt, ctx);
        PycAST *a = getAST(tgt, ctx);
        if1_gen(if1, &ast->code, a->code);
        if (a->is_member) {
          emit_member_store(&ast->code, ast, tgt, a->rval, a->sym, v->rval, new_sym(ast), ctx);
        } else if (a->is_object_index) {
          if (a->is_slice) {
            if1_add_send_arg(if1, find_send(a->code), v->rval);
            emit_exc_check(&ast->code, a, ctx);  // issues/175
          } else {
            call_method(&ast->code, ast, a->rval, sym___setitem__, new_sym(ast), 2, a->sym, v->rval);
            emit_subscript_check(&ast->code, ast, ctx);  // issues/175
          }
        } else {
          if1_move(if1, &ast->code, v->rval, a->sym, a);
        }
      }
      ast->rval = 0;
      return 0;
    }

    case PY_augassign: {
      // children: [target, PY_augassign_op_node, value] for statement; 0 children for operator node
      if (n->children.n < 3) return 0;  // Skip operator-only nodes
      PyDAST *tgt_node = n->children[0];
      int op = n->children[1]->op;
      PyDAST *val_node = n->children[2];
      build_if1_pyda(val_node, ctx);
      {
        bool saved_aug = ctx.building_augassign_target;
        ctx.building_augassign_target = true;
        ctx.aug_slice_obj = nullptr;
        build_if1_pyda(tgt_node, ctx);
        ctx.building_augassign_target = saved_aug;
      }
      PycAST *v = getAST(val_node, ctx);
      PycAST *t = getAST(tgt_node, ctx);
      if1_gen(if1, &ast->code, v->code);
      if1_gen(if1, &ast->code, t->code);
      if (t->is_member) {
        Sym *tmp = new_sym(ast), *tmp2 = new_sym(ast);
        // The read half goes through the getter for a property name, as a
        // plain `obj.ATTR` read does.
        Sym *cls_get = tgt_node->is_raw_field || !t->sym ? nullptr : class_attr_accessor(t->member_class, t->sym->name, "get");
        bool accessor = t->sym && t->sym->name && pyc_is_property_name(t->sym->name) && !tgt_node->is_raw_field &&
                        !(t->member_class && pyc_is_class_attr_name(t->sym->name)) &&
                        !(tgt_node->filename && !strcmp(tgt_node->filename, "<property_accessors>"));
        if (cls_get)
          if1_send(if1, &ast->code, 1, 1, cls_get, tmp2)->ast = ast;
        else if (accessor) {
          char acc[512];
          snprintf(acc, sizeof(acc), "__pyc_get_%s__", t->sym->name);
          call_method(&ast->code, ast, t->rval, make_symbol(acc), tmp2, 0);
        } else
          emit_member_read(&ast->code, ast, ctx, t->rval, t->sym, tmp2);
        emit_inplace_operator(&ast->code, ast, ctx, op, tmp2, v->rval, tmp);
        emit_member_store(&ast->code, ast, tgt_node, t->rval, t->sym, tmp, (ast->rval = new_sym(ast)), ctx);
      } else if (t->is_object_index) {
        if (t->is_slice && ctx.aug_slice_obj) {
          // issues/043: CPython's order. The target lowering read the slice
          // (t->rval, a new list) with the bounds evaluated once; apply the
          // in-place operator to THAT, then write the result back over the
          // same slice (its length may change). It used to store the RHS
          // into the slice unread, so `a[1:3] += [10, 20]` acted like `=`.
          Sym *result = new_sym(ast);
          emit_inplace_operator(&ast->code, ast, ctx, op, t->rval, v->rval, result);
          call_method(&ast->code, ast, ctx.aug_slice_obj, sym___pyc_setslice__, (ast->rval = new_sym(ast)), 7,
                      ctx.aug_slice_l, ctx.aug_slice_u, ctx.aug_slice_s, ctx.aug_slice_ol, ctx.aug_slice_ou,
                      ctx.aug_slice_os, result);
          emit_exc_check(&ast->code, ast, ctx);  // issues/175
          ctx.aug_slice_obj = nullptr;
        } else if (t->is_slice) {
          fail("error line %d: unsupported slice target for an augmented assignment (issues/043)", ctx.lineno);
        } else {
          // t->rval/t->sym are the object/index pair deferred by the
          // PY_power STORE-mode subscript branch above (not an
          // already-built __setitem__ call) -- read the current
          // element, apply the in-place op, then write the result
          // back. Mirrors the is_member branch's getter/compute/setter
          // shape one case up.
          Sym *cur = new_sym(ast), *result = new_sym(ast);
          call_method(&ast->code, ast, t->rval, sym___getitem__, cur, 1, t->sym);
          emit_subscript_check(&ast->code, ast, ctx);  // issues/175: d[missing] += 1
          emit_inplace_operator(&ast->code, ast, ctx, op, cur, v->rval, result);
          call_method(&ast->code, ast, t->rval, sym___setitem__, (ast->rval = new_sym(ast)), 2, t->sym, result);
          emit_subscript_check(&ast->code, ast, ctx);  // issues/175
        }
      } else {
        emit_inplace_operator(&ast->code, ast, ctx, op, t->rval, v->rval, (ast->rval = new_sym(ast)));
        if1_move(if1, &ast->code, ast->rval, t->sym, ast);
      }
      return 0;
    }

    case PY_for_stmt: {
      // children: [target, iter, PY_suite, PY_else_clause?]
      build_if1_pyda(n->children[1], ctx);  // iter
      build_if1_pyda(n->children[0], ctx);  // target
      PycAST *i_ast = getAST(n->children[1], ctx);
      Sym *iter = new_sym(ast), *tmp = new_sym(ast), *tmp2 = new_sym(ast);
      if1_gen(if1, &ast->code, i_ast->code);
      if1_send(if1, &ast->code, 2, 1, sym___iter__, i_ast->rval, iter)->ast = ast;
      emit_exc_check(&ast->code, ast, ctx);
      Code *cond = 0, *body = 0, *orelse = 0, *next = 0;
      // issues/116: an iterator advance is a CALL, so it needs the same
      // post-call pending-exception check every other call site gets.
      // Without these two, ANY exception raised while advancing an
      // iterator is silently swallowed by the loop: a generator body that
      // raises reported "Unhandled exception" instead of reaching the
      // enclosing `try` (pre-existing, independent of this issue), and a
      // __pyc_iterator__-bridged class whose __next__ raises something
      // other than StopIteration looped forever re-serving its last
      // peeked value. Both calls need one -- the bridge propagates out of
      // __pyc_more__, a generator out of __next__.
      call_method(&cond, ast, iter, sym___pyc_more__, tmp, 0);
      emit_exc_check(&cond, ast, ctx);
      call_method(&body, ast, iter, sym___next__, tmp2, 0);
      emit_exc_check(&body, ast, ctx);
      // Assign the __next__ result through the general target path:
      // handles `for i, c in zip(...)` tuple unpacking (and attribute
      // / subscript targets) instead of a raw move into t->sym, which
      // is null for a tuple target (issue 025 "has no type" bucket --
      // collatz's `for (i, c) in zip(...)`). The old unconditional
      // `if1_gen(t->code)` is gone with it: for a tuple target that
      // code was a spurious make-tuple over the not-yet-bound names.
      emit_assign_to_target(n->children[0], tmp2, &body, ast, ctx);
      ctx.loop_depth++;
      build_if1_suite_pyda(n->children[2], &body, ctx);
      ctx.loop_depth--;
      if (n->children.n > 3 && n->children[3]->kind == PY_else_clause)
        build_if1_suite_pyda(n->children[3]->children[0], &orelse, ctx);
      // issues/159: a loop's `else` runs ONLY if the loop finished without
      // `break`. `if1_loop` uses one label for both the normal exit and the
      // break target (`if1_if_label_false(brk)` then `if1_label(brk)`), so
      // appending `orelse` after it put the else on the BREAK path too.
      //
      // Measured: `for e in xs: d = e.d; break` / `else: raise AssertionError`
      // then `return d` -- CPython prints the value, pyc's binary printed
      // "Unhandled exception". It surfaced as `expression has no type` on
      // everything after the loop, because the unconditional raise made that
      // code unreachable. This is `dijkstra`'s idiom and all 6 of its errors.
      //
      // Give the loop its own exit label, emit `orelse` there, and place the
      // BREAK label after it, so break jumps past the else.
      if (orelse) {
        Label *lexit = if1_alloc_label(if1);
        if1_loop(if1, &ast->code, ast->label[0], lexit, tmp, 0, cond, next, body, ast);
        if1_gen(if1, &ast->code, orelse);
        if1_label(if1, &ast->code, ast, ast->label[1]);
      } else {
        if1_loop(if1, &ast->code, ast->label[0], ast->label[1], tmp, 0, cond, next, body, ast);
      }
      return 0;
    }

    case PY_while_stmt: {
      // children: [cond, PY_suite, PY_else_clause?]
      Label *lbody = if1_alloc_label(if1), *lexit = if1_alloc_label(if1);
      if1_label(if1, &ast->code, ast, ast->label[0]);
      build_test_pyda(n->children[0], ast, &ast->code, lbody, lexit, ctx);
      Code *body = 0, *orelse = 0;
      ctx.loop_depth++;
      build_if1_suite_pyda(n->children[1], &body, ctx);
      ctx.loop_depth--;
      if (n->children.n > 2 && n->children[2]->kind == PY_else_clause)
        build_if1_suite_pyda(n->children[2]->children[0], &orelse, ctx);
      // issues/159: a loop's `else` runs ONLY if the loop finished without
      // `break`. The normal exit and the break target used to be one
      // label, so `orelse` after it ran on the BREAK path too.
      //
      // Measured: `for e in xs: d = e.d; break` / `else: raise AssertionError`
      // then `return d` -- CPython prints the value, pyc's binary printed
      // "Unhandled exception". It surfaced as `expression has no type` on
      // everything after the loop, because the unconditional raise made that
      // code unreachable. This is `dijkstra`'s idiom and all 6 of its errors.
      //
      // Give the loop its own exit label, emit `orelse` there, and place the
      // BREAK label after it, so break jumps past the else.
      if1_label(if1, &ast->code, ast, lbody);
      if1_gen(if1, &ast->code, body);
      if1_goto(if1, &ast->code, ast->label[0]);
      if1_label(if1, &ast->code, ast, lexit);
      if1_gen(if1, &ast->code, orelse);
      if1_label(if1, &ast->code, ast, ast->label[1]);
      return 0;
    }

    case PY_if_stmt:
      build_if_pyda(n, ast, ctx);
      return 0;

    case PY_match_stmt:
      build_match_pyda(n, ast, ctx);
      return 0;

    case PY_elif_clause: {
      // Handled by build_if_pyda
      build_if_pyda(n, ast, ctx);
      return 0;
    }

    case PY_import_name: {
      // Build a lambda to call build_import_syms with pyda info
      auto do_import = [&](cchar *sym_name, cchar *as_name, cchar *from_mod) {
        build_import_if1(const_cast<char *>(sym_name), const_cast<char *>(as_name),
                         const_cast<char *>(from_mod), ctx);
      };
      Vec<PyDAST *> names;
      for (auto c : n->children.values()) {
        if (c->kind == PY_dotted_as_name)
          names.add(c);
        else if (c->kind == PY_testlist)
          for (auto cc : c->children.values())
            if (cc->kind == PY_dotted_as_name) names.add(cc);
      }
      for (auto d : names.values()) {
        cchar *mod_name = d->children[0]->str_val;
        cchar *as_name = (d->children.n > 1) ? d->children[1]->str_val : nullptr;
        do_import(mod_name, as_name, nullptr);
      }
      return 0;
    }

    case PY_import_from: {
      if (n->children.n < 1) return 0;
      cchar *from_mod = n->children[0]->str_val;
      bool any = false;
      for (int i = 1; i < n->children.n; i++) {
        PyDAST *child = n->children[i];
        if (child->kind == PY_testlist) {
          for (auto ia : child->children.values())
            if (ia->kind == PY_import_as_name) {
              cchar *sym_name = ia->children[0]->str_val;
              cchar *as_name = (ia->children.n > 1) ? ia->children[1]->str_val : nullptr;
              build_import_if1(const_cast<char *>(sym_name), const_cast<char *>(as_name),
                               const_cast<char *>(from_mod), ctx);
              any = true;
            }
        } else if (child->kind == PY_import_as_name) {
          cchar *sym_name = child->children[0]->str_val;
          cchar *as_name = (child->children.n > 1) ? child->children[1]->str_val : nullptr;
          build_import_if1(const_cast<char *>(sym_name), const_cast<char *>(as_name),
                           const_cast<char *>(from_mod), ctx);
          any = true;
        }
      }
      // `from X import *`: no import_as_name children; still need the
      // module's if1 built (names were bound during build_syms).
      if (!any) build_import_if1(nullptr, nullptr, const_cast<char *>(from_mod), ctx);
      return 0;
    }

    case PY_global_stmt:
      return 0;

    case PY_pass_stmt:
      return 0;

    case PY_del_stmt: {
      // See emit_del_target: this used to sit next to PY_pass_stmt.
      for (auto c : n->children.values()) emit_del_target(c, ast, ctx);
      return 0;
    }

    case PY_break_stmt:
    case PY_continue_stmt: {
      emit_leave(&ast->code, ast, ctx, n->kind == PY_break_stmt ? LEAVE_BREAK : LEAVE_CONTINUE, ast->label[0]);
      return 0;
    }

    case PY_expr_stmt: {
      // Single expression statement (function call, etc.)
      if (n->children.n == 1) {
        build_if1_pyda(n->children[0], ctx);
        PycAST *e = getAST(n->children[0], ctx);
        ast->rval = e->rval;
        ast->code = e->code;
      }
      return 0;
    }

    case PY_bool_or:
    case PY_bool_and: {
      bool is_and = (n->kind == PY_bool_and);
      int nc = n->children.n;
      if (nc == 1) {
        build_if1_pyda(n->children[0], ctx);
        PycAST *v = getAST(n->children[0], ctx);
        ast->code = v->code;
        ast->rval = v->rval;
        return 0;
      }
      // BOOLEAN CONTEXT: when the and/or feeds an if/while/elif
      // condition (or `not`, or another and/or that itself feeds
      // one), Python's operand-VALUE result is unobservable -- only
      // its truthiness is consumed -- so the result var can be the
      // per-operand __pyc_to_bool__ BOOL instead of the operand
      // value. The value form unions every operand's type with bool
      // in one var ({nil, list, bool} for the ubiquitous
      // `if node.args and <test>:` optional-field idiom), and that
      // union is both un-layout-able (1-byte bool vs 8-byte
      // pointers: clone.cc "mismatched field sizes" via the
      // partial-application closure) and needlessly polymorphic.
      // genetic2's get_random_node/crossover guards were the
      // motivating case (pyc issues/025).
      bool bool_ctx = in_boolean_context(n);
      ast->label[0] = if1_alloc_label(if1);
      ast->rval = new_sym(ast);
      Label *short_circuit_label = bool_ctx ? if1_alloc_label(if1) : nullptr;
      Label *end_label = ast->label[0];
      // issues/226: outside a boolean context, an operand known to be a bool
      // (is_boolean_expr, or an `isinstance` test, ctx.bool_vals) still has
      // one possible value where it ends the expression: False for `and`,
      // True for `or`. Moving that constant instead of the operand keeps
      // `return isinstance(n, C) and isinstance(n.value, str)` False, not
      // bool, in a contour where the first test is undecided and the second
      // is False, so the caller's branch on it folds.
      Label *const_label = nullptr;
      bool all_bool = true;
      // ifa/216: a later operand runs only after this one, on its false edge
      // for `or` and its true edge for `and`, so it reuses this operand's
      // loads of a module variable as an `if`'s branch reuses its guard's
      // (ifa/177) -- and so `best is None or x < best` narrows `best`.
      int reused = 0;
      for (int i = 0; i < nc - 1; i++) {
        build_if1_pyda(n->children[i], ctx);
        PycAST *v = getAST(n->children[i], ctx);
        {
          Vec<PyDAST *> later;
          for (int j = i + 1; j < nc; j++) later.add(n->children[j]);
          reused += reuse_loads_begin(n->children[i], later, ctx);
          pyc_reuse_field_loads(n->children[i], is_and, later, true, ctx);
        }
        if1_gen(if1, &ast->code, v->code);
        Sym *t;
        if (holds_bool(n->children[i], ctx)) {
          t = v->rval;
        } else {
          t = new_sym(ast);
          call_method(&ast->code, ast, v->rval, sym___pyc_to_bool__, t, 0);
          emit_truth_check(&ast->code, ast, ctx);
        }
        bool known_bool = !bool_ctx && holds_bool(n->children[i], ctx);
        if (!known_bool) all_bool = false;
        if (known_bool && !const_label) const_label = if1_alloc_label(if1);
        if (!bool_ctx && !known_bool)
          if1_move(if1, &ast->code, v->rval, ast->rval);
        Code *ifcode = if1_if_goto(if1, &ast->code, t, ast);
        Label *target = bool_ctx ? short_circuit_label : known_bool ? const_label : end_label;
        if (is_and) {
          if1_if_label_false(if1, ifcode, target);
          if1_if_label_true(if1, ifcode, if1_label(if1, &ast->code, ast));
        } else {
          if1_if_label_true(if1, ifcode, target);
          if1_if_label_false(if1, ifcode, if1_label(if1, &ast->code, ast));
        }
      }
      build_if1_pyda(n->children[nc - 1], ctx);
      guard_reuse_end(reused, ctx);
      PycAST *v = getAST(n->children[nc - 1], ctx);
      if1_gen(if1, &ast->code, v->code);
      if (bool_ctx) {
        Sym *t;
        if (holds_bool(n->children[nc - 1], ctx)) {
          t = v->rval;
        } else {
          t = new_sym(ast);
          call_method(&ast->code, ast, v->rval, sym___pyc_to_bool__, t, 0);
          emit_truth_check(&ast->code, ast, ctx);
        }
        if1_move(if1, &ast->code, t, ast->rval, ast);
        if1_goto(if1, &ast->code, end_label);
        if1_label(if1, &ast->code, ast, short_circuit_label);
        if1_move(if1, &ast->code, is_and ? sym_false : sym_true, ast->rval, ast);
      } else {
        if1_move(if1, &ast->code, v->rval, ast->rval, ast);
        if (const_label) {
          if1_goto(if1, &ast->code, end_label);
          if1_label(if1, &ast->code, ast, const_label);
          if1_move(if1, &ast->code, is_and ? sym_false : sym_true, ast->rval, ast);
        }
        if (all_bool && holds_bool(n->children[nc - 1], ctx))
          ctx.bool_vals.set_add(ast->rval);
      }
      if1_label(if1, &ast->code, ast, end_label);
      return 0;
    }

    case PY_bool_not: {
      build_if1_pyda(n->children[0], ctx);
      PycAST *v = getAST(n->children[0], ctx);
      if1_gen(if1, &ast->code, v->code);
      ast->rval = new_sym(ast);
      // Period-dispatch (call_method), not a bare selector send: the
      // operand can be any object (`not self.field`, None|T optional
      // unions), and only the `.` dispatch path resolves inherited
      // methods like __pyc_any_type__.__not__. The bare selector form
      // only ever matched bool.__not__, so `not <object>` failed at
      // runtime with "matching function not found" (issue 025).
      call_method(&ast->code, ast, v->rval, make_symbol("__not__"), ast->rval, 0);
      return 0;
    }

    case PY_compare: {
      // children: [left, cmp_op, right, cmp_op, right, ...]
      int nc = n->children.n;
      build_if1_pyda(n->children[0], ctx);
      PycAST *lv = getAST(n->children[0], ctx);
      if1_gen(if1, &ast->code, lv->code);
      int n_pairs = (nc - 1) / 2;  // each pair is (cmp_op, right)
      if (n_pairs == 1) {
        build_if1_pyda(n->children[2], ctx);
        PycAST *rv = getAST(n->children[2], ctx);
        if1_gen(if1, &ast->code, rv->code);
        ast->rval = new_sym(ast);
        int op = n->children[1]->op;
        // Issue 024 / 025: lower `x is None` and `None is x`
        // directly to prim_isinstance(operand, sym_nil_type)
        // instead of the __is__ method dispatch.  The method
        // dispatch fails on union receivers (pyc IFA doesn't
        // split functions per receiver type for method-only
        // bodies), but prim_isinstance is a true primitive
        // that IFA's splitter already handles correctly and
        // narrows the operand at the conditional branch (see
        // issue 025 Code_IF narrowing infrastructure).
        //
        // `x == None` / `x != None` get the same treatment (not
        // just `is`/`is not`): a well-behaved __eq__ returns
        // NotImplemented on a type mismatch and Python falls back
        // to identity, so for every builtin/user class in this
        // corpus `x == None` and `x is None` already agree. But
        // routing `==`/`!=` against a None literal through the
        // generic __eq__/__ne__ dispatch is actively wrong here:
        // the receiver's __eq__ (e.g. list.__eq__, `l[i] ==
        // self[i]`-style bodies) is monomorphized assuming its
        // argument is ANOTHER instance of the same container, so
        // passing the None literal straight through crashes at
        // runtime ("getter not resolved" indexing/len-ing a nil --
        // shedskin_examples/chaos.py's `if knots == None`, knots:
        // Optional[list]). isinstance-against-nil sidesteps the
        // dispatch entirely, matching the `is None` lowering above.
        bool lv_is_none = (lv->rval == sym_nil);
        bool rv_is_none = (rv->rval == sym_nil);
        Sym *folded_name_cmp = fold_module_name_compare(n, op, lv, rv, ctx);
        bool op_is_eq_like = (op == PY_CMP_IS || op == PY_CMP_EQ);
        bool op_is_ne_like = (op == PY_CMP_IS_NOT || op == PY_CMP_NE);
        // issues/228: `r is NotImplemented`, which narrows r as `is None` does.
        Sym *ni_operand = nullptr;
        if (pyc_uses_notimplemented() && (op == PY_CMP_IS || op == PY_CMP_IS_NOT)) {
          Sym *ni = notimplemented_syms(ctx).value;
          // The name's own Sym: its rval is a load of the module variable.
          ni_operand = rv->sym == ni ? lv->rval : lv->sym == ni ? rv->rval : nullptr;
        }
        if (ni_operand) {
          Sym *is = op == PY_CMP_IS ? ast->rval : new_sym(ast);
          emit_is_notimplemented(&ast->code, ast, ctx, ni_operand, is);
          if (is != ast->rval) if1_send(if1, &ast->code, 2, 1, make_symbol("__not__"), is, ast->rval)->ast = ast;
          ctx.bool_vals.set_add(ast->rval);  // branch on it directly, so that it narrows
        } else if (folded_name_cmp) {
          if1_move(if1, &ast->code, folded_name_cmp, ast->rval, ast);
          ctx.bool_vals.set_add(ast->rval);
        } else if ((op_is_eq_like || op_is_ne_like) &&
            (lv_is_none || rv_is_none) &&
            !(lv_is_none && rv_is_none)) {
          Sym *operand = lv_is_none ? rv->rval : lv->rval;
          Sym *iso = make_symbol("isinstance");
          if (op_is_eq_like) {
            // x is/== None  →  isinstance(x, __pyc_None_type__)
            if1_send(if1, &ast->code, 4, 1, sym_primitive,
                     iso, operand, sym_nil_type, ast->rval)->ast = ast;
          } else {
            // x is not/!= None  →  not isinstance(x, __pyc_None_type__)
            Sym *tmp = new_sym(ast);
            if1_send(if1, &ast->code, 4, 1, sym_primitive,
                     iso, operand, sym_nil_type, tmp)->ast = ast;
            if1_send(if1, &ast->code, 2, 1,
                     make_symbol("__not__"), tmp, ast->rval)->ast = ast;
          }
        } else if ((op_is_eq_like || op_is_ne_like) &&
                   lv_is_none && rv_is_none) {
          // None is/== None  →  True; None is not/!= None  →  False
          if1_move(if1, &ast->code,
                   op_is_eq_like ? sym_true : sym_false,
                   ast->rval, ast);
        } else if (op == PY_CMP_IS || op == PY_CMP_IS_NOT) {
          // Issue 028 step 4: real identity comparison for
          // non-None operands.  Previously routed to the
          // `__is__` method (inherited from
          // `__pyc_any_type__`) which always returned False
          // — broke `z is z.next`-style single-node-ring
          // checks.  prim_is is a pointer-equality primitive
          // at codegen, matching CPython's identity
          // semantics for non-None operands.  The `is not`
          // form negates via __not__ (mirrors the
          // `is not None` lowering above).
          Sym *iso = make_symbol("is");
          if (op == PY_CMP_IS) {
            if1_send(if1, &ast->code, 4, 1, sym_primitive,
                     iso, lv->rval, rv->rval, ast->rval)->ast = ast;
          } else {
            Sym *tmp = new_sym(ast);
            if1_send(if1, &ast->code, 4, 1, sym_primitive,
                     iso, lv->rval, rv->rval, tmp)->ast = ast;
            if1_send(if1, &ast->code, 2, 1,
                     make_symbol("__not__"), tmp, ast->rval)->ast = ast;
          }
        } else if (op == PY_CMP_IN || op == PY_CMP_NOT_IN) {
          emit_in_pyda(&ast->code, ast, lv->rval, rv->rval, op, ast->rval, ctx);
        } else {
          emit_operator(&ast->code, ast, ctx, map_pyop_to_cmp(op), lv->rval, rv->rval, ast->rval);
        }
      } else {
        ast->label[0] = if1_alloc_label(if1);
        ast->label[1] = if1_alloc_label(if1);
        ast->rval = new_sym(ast);
        Sym *ls = lv->rval, *s = 0;
        for (int i = 0; i < n_pairs; i++) {
          PyDAST *op_node = n->children[1 + i * 2];
          PyDAST *rhs_node = n->children[2 + i * 2];
          build_if1_pyda(rhs_node, ctx);
          PycAST *rv = getAST(rhs_node, ctx);
          if1_gen(if1, &ast->code, rv->code);
          s = new_sym(ast);
          if (op_node->op == PY_CMP_IN || op_node->op == PY_CMP_NOT_IN) {
            emit_in_pyda(&ast->code, ast, ls, rv->rval, op_node->op, s, ctx);
          } else {
            emit_operator(&ast->code, ast, ctx, map_pyop_to_cmp(op_node->op), ls, rv->rval, s);
          }
          ls = rv->rval;
          Code *ifcode = if1_if_goto(if1, &ast->code, s, ast);
          if1_if_label_false(if1, ifcode, ast->label[0]);
          if1_if_label_true(if1, ifcode, if1_label(if1, &ast->code, ast));
        }
        if1_move(if1, &ast->code, s, ast->rval);
        if1_goto(if1, &ast->code, ast->label[1]);
        if1_label(if1, &ast->code, ast, ast->label[0]);
        if1_move(if1, &ast->code, sym_false, ast->rval, ast);
        if1_label(if1, &ast->code, ast, ast->label[1]);
      }
      return 0;
    }

    case PY_binop: {
      // children: [left, right] with op in n->op
      if (n->op == PY_OP_ADD || n->op == PY_OP_MUL) {
        Vec<PyDAST *> flat;
        if (try_fold_tuple_arity(n, flat)) {
          Vec<PyDAST *> uniq;
          for (auto c : flat.values())
            if (!uniq.in(c)) uniq.add(c);
          for (auto c : uniq.values()) {
            build_if1_pyda(c, ctx);
            if1_gen(if1, &ast->code, getAST(c, ctx)->code);
          }
          Code *send = if1_send1(if1, &ast->code, ast);
          if1_add_send_arg(if1, send, sym_primitive);
          if1_add_send_arg(if1, send, sym_make);
          if1_add_send_arg(if1, send, sym_tuple);
          for (auto c : flat.values()) if1_add_send_arg(if1, send, getAST(c, ctx)->rval);
          ast->rval = new_sym(ast);
          if1_add_send_result(if1, send, ast->rval);
          return 0;
        }
      }
      build_if1_pyda(n->children[0], ctx);
      build_if1_pyda(n->children[1], ctx);
      PycAST *lv = getAST(n->children[0], ctx);
      PycAST *rv = getAST(n->children[1], ctx);
      if1_gen(if1, &ast->code, lv->code);
      // `fmt % args` with a CONSTANT format string: pre-convert each
      // %s argument through __str__ (full method dispatch) before the
      // __mod__ send. The __pyc_format_string__ primitive passes args
      // RAW into C varargs, so a %s spec receiving an int64/float64
      // strlen'd the scalar (segfault: genetic2's
      // `"Epoch: %s, best fitness: %s" % (epoch, fitness)`) and an
      // object could never print its __str__. %d/%f/etc. args stay
      // raw (matching specs already work). A non-constant format is
      // converted in str.__mod__ instead (issues/168), so these sends go
      // to str.__pyc_mod__, which does not convert again. For a literal arg tuple, the conversions are
      // emitted BEFORE the tuple's own make send and the make's args
      // are swapped in place (building a second tuple would leave the
      // original het-tuple make dead but diagnosed).
      if (n->op == PY_OP_MOD && lv->rval && lv->rval->type == sym_string && lv->rval->constant) {
        Vec<char> convs;  // conversion char per % spec, in order
        for (cchar *p = lv->rval->constant; *p; p++) {
          if (*p != '%') continue;
          p++;
          if (*p == '%') continue;                            // literal %%
          while (*p && (strchr("-+ #0", *p) || (*p >= '0' && *p <= '9') || *p == '.')) p++;
          if (*p) convs.add(*p);
        }
        // `%r` / `%a`: C's vsnprintf has no such conversion -- it printed
        // "%r" literally and consumed NO argument, shifting every later
        // one (mastermind2's `'mean=%.2f %r  %s n=%d' % (...)` printed a
        // pointer for n). Pre-convert those arguments with __repr__ like
        // %s's __str__, and rewrite the spec to %s in the format constant.
        Sym *fmt_sym = lv->rval;
        bool has_repr = false;
        for (char c : convs) if (c == 'r' || c == 'a' || c == 'c') has_repr = true;
        if (has_repr) {
          cchar *f0 = lv->rval->constant;
          int flen = lv->rval->imm.v_len > 0 ? lv->rval->imm.v_len : (int)strlen(f0);
          char *nf = (char *)MALLOC(flen + 1);
          int j = 0;
          for (int i = 0; i < flen; i++) {
            nf[j++] = f0[i];
            if (f0[i] != '%' || i + 1 >= flen) continue;
            if (f0[i + 1] == '%') { nf[j++] = f0[++i]; continue; }
            while (i + 1 < flen && (strchr("-+ #0", f0[i + 1]) || (f0[i + 1] >= '0' && f0[i + 1] <= '9') || f0[i + 1] == '.'))
              nf[j++] = f0[++i];
            if (i + 1 < flen && (f0[i + 1] == 'r' || f0[i + 1] == 'a' || f0[i + 1] == 'c')) { nf[j++] = 's'; i++; }
          }
          nf[j] = 0;
          fmt_sym = make_string(nf);
        }
        bool plain_convs = convs.n > 0;
        for (char c : convs)
          if (!strchr("sradiuxXoeEfFgGc", c)) plain_convs = false;
        if (plain_convs && n->children[1]->kind == PY_tuple && n->children[1]->children.n == convs.n) {
          // Generate the ELEMENTS' code directly (the literal tuple's
          // own make send is never generated, so no dead het-tuple
          // remains to diagnose), stringify the %s members, then make
          // a fresh arg tuple from the converted values.
          for (auto c : n->children[1]->children.values())
            if1_gen(if1, &ast->code, getAST(c, ctx)->code);
          Vec<Sym *> argv;
          for (int i = 0; i < convs.n; i++) {
            Sym *av = getAST(n->children[1]->children[i], ctx)->rval;
            argv.add(convert_format_arg(ast, ctx, av, convs[i]));
          }
          Code *send = if1_send1(if1, &ast->code, ast);
          if1_add_send_arg(if1, send, sym_primitive);
          if1_add_send_arg(if1, send, sym_make);
          if1_add_send_arg(if1, send, sym_tuple);
          for (Sym *av : argv) if1_add_send_arg(if1, send, av);
          Sym *targs = new_sym(ast);
          if1_add_send_result(if1, send, targs);
          ast->rval = new_sym(ast);
          if1_send(if1, &ast->code, 3, 1, make_symbol("__pyc_mod__"), fmt_sym, targs, ast->rval)->ast = ast;
          return 0;
        }
        // issues/174: any other right operand -- a tuple VARIABLE or field,
        // a single value, or a display of the wrong length. Whether it is a tuple is a type question, so it
        // is answered by dispatch, not here: `x.__pyc_fmtargs__(n)` returns a
        // tuple itself (checking CPython's argument count) and wraps anything
        // else as `(x,)` (__pyc__: tuple / object). Its elements 0..n-1 then
        // take the literal display's path above: %s / %r converted, a fresh
        // fixed-arity tuple made. Before, a tuple variable reached
        // __pyc_format_string__ raw, so `%s` read an int as a char* and a
        // runtime-length tuple (list layout) was passed as ONE pointer --
        // genetic2's `"(if %s then %s else %s)" % self.args` segfaulted.
        // A mapping key (`%(k)s`), a `*` width or a bad conversion goes to
        // str.__mod__, as a computed format does.
        // A tuple display reaches here only with the wrong element count
        // (the branch above takes the matching one), which is CPython's
        // TypeError: __pyc_fmtargs__ raises it.
        if (plain_convs) {
          if1_gen(if1, &ast->code, rv->code);
          ast->rval = new_sym(ast);
          // The converted arguments as a fresh tuple, formatted into `out`.
          auto emit_format = [&](Code **code, Vec<Sym *> &args, Sym *out) {
            Vec<Sym *> argv;
            for (int i = 0; i < args.n; i++) argv.add(convert_format_arg(ast, ctx, args[i], convs[i], code));
            Code *send = if1_send1(if1, code, ast);
            if1_add_send_arg(if1, send, sym_primitive);
            if1_add_send_arg(if1, send, sym_make);
            if1_add_send_arg(if1, send, sym_tuple);
            for (Sym *av : argv) if1_add_send_arg(if1, send, av);
            Sym *targs = new_sym(ast);
            if1_add_send_result(if1, send, targs);
            if1_send(if1, code, 3, 1, make_symbol("__pyc_mod__"), fmt_sym, targs, out)->ast = ast;
          };
          auto emit_from_tuple = [&](Code **code, Sym *out) {
            Sym *fargs = new_sym(ast);
            call_method(code, ast, rv->rval, make_symbol("__pyc_fmtargs__"), fargs, 1, int64_constant(convs.n));
            // It raises CPython's TypeError on a count mismatch; without the
            // check the indexing below read the raising call's undefined
            // result (issues/175's operator gap, for a send made here).
            emit_exc_check(code, ast, ctx);
            Vec<Sym *> args;
            for (int i = 0; i < convs.n; i++) {
              Sym *av = new_sym(ast);
              call_method(code, ast, fargs, sym___getitem__, av, 1, int64_constant(i));
              args.add(av);
            }
            emit_format(code, args, out);
          };
          if (convs.n != 1) {
            emit_from_tuple(&ast->code, ast->rval);
            return 0;
          }
          // issues/265: one conversion takes the operand itself unless it is
          // a tuple. Wrapped as `(x,)`, an x of several classes made a tuple
          // type for each, and no dispatch told them apart.
          Sym *is_tuple = new_sym(ast), *t_out = new_sym(ast), *v_out = new_sym(ast);
          if1_send(if1, &ast->code, 4, 1, sym_primitive, make_symbol("isinstance"), rv->rval, sym_tuple, is_tuple)->ast =
              ast;
          Code *t_code = nullptr, *v_code = nullptr;
          emit_from_tuple(&t_code, t_out);
          Vec<Sym *> one;
          one.add(rv->rval);
          emit_format(&v_code, one, v_out);
          if1_if(if1, &ast->code, nullptr, is_tuple, t_code, t_out, v_code, v_out, ast->rval, ast);
          return 0;
        }
      }
      if1_gen(if1, &ast->code, rv->code);
      ast->rval = new_sym(ast);
      emit_operator(&ast->code, ast, ctx, map_pyop_to_operator(n->op), lv->rval, rv->rval, ast->rval);
      return 0;
    }

    case PY_unaryop: {
      // A numeric literal under a leading +/- (`-1`, `+2.5`) is a
      // compile-time constant in Python, but always lowered to a
      // runtime __neg__/__pos__ send regardless of the operand --
      // even a bare number literal. That's not just a missed
      // constant fold: gen_fun_pyda's default-arg fast path
      // (python_ifa_build_syms.cc, PY_arg_default) special-cases
      // "rval is a plain literal, no code" to skip the global+MOVE
      // path non-record builtin classes' methods (list/tuple/str)
      // can never run defaults through -- so `def pop(self,
      // index=-1)` fell into the "computed default" path and any
      // call omitting the argument died with NOTYPE (issue 025's
      // documented gap: "Computed defaults (size=-1) ... non-record
      // builtin methods still can't use"). Fold the literal case
      // directly into a constant Sym (no code, no send) so it's
      // indistinguishable from a bare literal token downstream.
      // Chained/non-literal operands (`-x`, `--1`, `~n`) still take
      // the general runtime-dispatch path below.
      if ((n->op == PY_OP_USUB || n->op == PY_OP_UADD) && n->children[0]->kind == PY_number) {
        Sym *lit = make_num_pyda(n->children[0], ctx, n->op == PY_OP_USUB);
        if (n->op == PY_OP_USUB) {
          Immediate imm = lit->imm;
          char buf[80];
          if (lit->type == sym_float64) {
            imm.v_float64 = -imm.v_float64;
            sprintf(buf, "%g", imm.v_float64);
          } else {
            imm.v_int64 = (int64)(0 - (uint64)imm.v_int64);  // INT64_MIN negates to itself
            sprintf(buf, "%ld", (long)imm.v_int64);
          }
          lit = if1_const(if1, lit->type, buf, &imm);
        }
        ast->rval = lit;
        return 0;
      }
      build_if1_pyda(n->children[0], ctx);
      PycAST *v = getAST(n->children[0], ctx);
      if1_gen(if1, &ast->code, v->code);
      ast->rval = new_sym(ast);
      if1_send(if1, &ast->code, 2, 1, map_pyop_to_unary(n->op), v->rval, ast->rval)->ast = ast;
      emit_exc_check(&ast->code, ast, ctx);  // issues/175
      return 0;
    }

    case PY_power: {
      // children: [atom, trailer1, trailer2, ...]
      build_if1_pyda(n->children[0], ctx);
      PycAST *atom_ast = getAST(n->children[0], ctx);
      if1_gen(if1, &ast->code, atom_ast->code);
      Sym *cur_val = atom_ast->rval;
      bool pending_member = false;
      Sym *pending_sym = nullptr;
      Sym *module_global_target = nullptr;  // `m.G` as a store target
      // issues/196: `m.G`'s member Sym itself, for a check by identity on
      // the call that follows (struct.pack): cur_val is then its load.
      Sym *module_member = nullptr;
      int module_member_at = -1;
      // `open(...).method(...)`: the file is only a temporary, and CPython
      // closes it as soon as that call returns (its reference count drops to
      // zero), so a later open of the same path sees everything it wrote.
      // pyc kept it open until exit: minpng's `open(p, 'wb').write(png)`
      // left its last 2727 bytes unflushed for a read in the same process,
      // and `open(p).read()` in a loop leaked a descriptor per call. The
      // shape is exactly [open, call, attribute, call]; `open` is the
      // builtin by symbol, as the open() intercept resolves it.
      bool temp_open_chain = false;
      Sym *temp_file = nullptr;
      if (n->ctx != PY_STORE && n->children.n == 4 && n->children[1]->kind == PY_call &&
          n->children[2]->kind == PY_attribute && n->children[3]->kind == PY_call && atom_ast->sym) {
        PycSymbol *open_sym = make_PycSymbol(ctx, "open", PYC_USE);
        temp_open_chain = open_sym && atom_ast->sym == open_sym->sym;
      }
      // issue 027 feature: class-qualified member state, parallel to
      // pending_member/pending_sym. qual_cls is the class Sym `X` in
      // `X.attr` when X is a literal class reference and attr names a
      // method-valued prototype field; qual_fn is additionally set for
      // an @classmethod. Consumed by the PY_call trailer; every site
      // that consumes or flushes pending_member resets them.
      Sym *qual_cls = nullptr, *qual_fn = nullptr;
      int first = 1;
      if (FieldLoad *f = ctx.field_loads.get(n)) {  // issues/226: a guard has loaded these fields
        cur_val = f->value;
        first = 1 + f->steps;
      }
      for (int i = first; i < n->children.n; i++) {
        PyDAST *trailer = n->children[i];
        if (temp_open_chain && i == 2) temp_file = cur_val;  // open(...)'s file
        if (trailer->kind == PY_attribute) {
          // `X.attr` where X is an imported module (issue 025 module
          // subsystem phase 2): a module is a compile-time namespace,
          // not a runtime object, so resolve attr directly to the
          // module member symbol instead of emitting a `.` dispatch.
          if (!pending_member && cur_val && cur_val->is_module) {
            PycModule *mm = ctx.module_syms.get(cur_val);
            if (mm) {
              cchar *attr = trailer->children[0]->str_val;
              Sym *member = pyc_module_member(cur_val, attr, ctx);
              if (!member) fail("error line %d, module '%s' has no attribute '%s'", ctx.lineno, mm->name, attr);
              cur_val = member;
              // A STORE to it (`m.G = v`) assigns that module global itself:
              // the target is the variable, as for a plain name. It used to
              // leave ast->sym unset, and the assignment's if1_move asserted
              // (othello2_check's `othello2.NODES = 0`).
              if (n->ctx == PY_STORE && i == n->children.n - 1) module_global_target = cur_val;
              // issues/196: a READ of a module data global is a load at
              // this point, as PY_name's read of `G` is (ifa/031). Without
              // it `m.G` was read where the enclosing send ran, after any
              // argument to its right: `print(m.count, m.bump())` printed
              // the bumped count.
              else if (is_module_data_var(cur_val)) {
                module_member = cur_val;
                module_member_at = i;
                Sym *t = new_sym(ast);
                if1_move(if1, &ast->code, cur_val, t, ast);
                cur_val = t;
              }
              continue;
            }
          }
          // Flush previous pending member
          if (pending_member) {
            Sym *t = new_sym(ast);
            Sym *obj = cur_val->self ? cur_val->self : cur_val;
            emit_member_read(&ast->code, ast, ctx, obj, pending_sym, t);
            cur_val = t;
            pending_member = false;
            qual_cls = qual_fn = nullptr;
          }
          cchar *attr = trailer->children[0]->str_val;
          // issues/219: `o.__class__` is `type(o)` (CPython's data model
          // reserves the name). Not for a store, and not on a literal class,
          // whose class is the metaclass.
          if (!strcmp(attr, "__class__") && !(n->ctx == PY_STORE && i == n->children.n - 1) &&
              !(cur_val && cur_val->self && cur_val->type_kind == Type_RECORD)) {
            Sym *t = new_sym(ast);
            if1_send(if1, &ast->code, 3, 1, sym_primitive, make_symbol("typeof"), cur_val, t)->ast = ast;
            cur_val = t;
            continue;
          }
          // issues/219 (and 190): `c.__name__`, the name of a class value,
          // a literal class (`C.__name__`) included. A read only.
          if (!strcmp(attr, "__name__") && !(n->ctx == PY_STORE && i == n->children.n - 1)) {
            Sym *t = new_sym(ast);
            if1_send(if1, &ast->code, 3, 1, sym_primitive, make_symbol("class_name"), cur_val, t)->ast = ast;
            cur_val = t;
            continue;
          }
          if (!ctx.is_builtin() && pyc_none_checked_attribute(n, i, ctx.fun(), ctx))
            emit_none_attribute_check(&ast->code, ast, ctx, cur_val, attr);
          // issues/171 #13: a READ of a name some class defines as a
          // @property is the accessor call `o.__pyc_get_NAME__()`; dispatch
          // on o's class picks the getter or the default field read
          // (inject_property_accessors). Not for a store target, not for a
          // class-qualified reference (`C.NAME` is the property object in
          // CPython), and not inside the default accessors themselves,
          // whose `self.NAME` is the field read.
          if (pyc_is_property_name(attr) && !(n->ctx == PY_STORE && i == n->children.n - 1) &&
              !(cur_val && cur_val->self && cur_val->type_kind == Type_RECORD) && !n->is_raw_field &&
              !(n->filename && !strcmp(n->filename, "<property_accessors>"))) {
            char acc[512];
            snprintf(acc, sizeof(acc), "__pyc_get_%s__", attr);
            Sym *t = new_sym(ast);
            call_method(&ast->code, ast, cur_val, make_symbol(acc), t, 0);
            emit_exc_check(&ast->code, ast, ctx);
            cur_val = t;
            continue;
          }
          if (!(n->ctx == PY_STORE && i == n->children.n - 1) && !n->is_raw_field)
            if (Sym *get = class_attr_accessor(cur_val, attr, "get")) {
              Sym *t = new_sym(ast);
              if1_send(if1, &ast->code, 1, 1, get, t)->ast = ast;
              cur_val = t;
              continue;
            }
          // issue 027 feature: `ClassName.attr` -- class-qualified
          // member access. When attr names a method-valued prototype
          // field (own or inherited; the has[]/alias convention),
          // resolve by kind:
          //  - @staticmethod: the raw function value, fully resolved
          //    here -- subsequent call/reference is an ordinary value
          //    use (the value convention: as[0] == fn).
          //  - @classmethod: remember fn + class; the PY_call trailer
          //    injects the class VALUE as the first (cls) argument.
          //  - regular method: remember the qualifying class; a
          //    PY_call with an explicit receiver dispatches STATICALLY
          //    as that class via Sym::aspect (the super() mechanism)
          //    while the receiver keeps its concrete type
          //    (`Base.method(self, ...)`, `Base.__init__(self)`).
          // Data attributes (A.n) and non-call member references keep
          // the historical prototype-period path. `->self` is only
          // ever set on a class's own Sym (gen_class_pyda), never an
          // instance variable, so it discriminates literal class
          // references from values.
          // A static method needs no instance, so it resolves on the builtins
          // that are not records too: `str.maketrans`, `int.from_bytes`.
          Sym *acls = unalias_type(cur_val);  // `int` names int64
          if (acls && acls->self) {
            Sym *mfn = find_class_method_fn(acls, attr);
            if (mfn && mfn->is_static_method) {
              cur_val = mfn;
              continue;
            }
            if (mfn && cur_val->type_kind == Type_RECORD) {
              qual_cls = cur_val;
              qual_fn = mfn->is_class_method ? mfn : nullptr;
            }
          }
          pending_sym = make_symbol(attr);
          pending_member = true;
        } else if (trailer->kind == PY_call) {
          // Collect positional and keyword args
          Vec<PyDAST *> pos_args;
          Vec<PyDAST *> kw_keys, kw_vals;
          // issues/182: `*t` and `**d`. Each is passed as ONE actual, after
          // the positionals and after the keywords, marked Sym::is_rest: it
          // is the callee's whole `*args` tuple or `**kw` dict, and binds
          // nothing else. A list unpacks to a tuple, and the dict is copied,
          // as CPython does.
          PyDAST *star_arg = nullptr, *dstar_arg = nullptr;
          if (trailer->children.n > 0) {
            PyDAST *arglist = trailer->children[0];
            for (auto arg : arglist->children.values()) {
              if (arg->kind == PY_keyword_arg) {
                kw_keys.add(arg->children[0]);
                kw_vals.add(arg->children[1]);
              } else if (arg->kind == PY_star_arg)
                star_arg = arg->children[0];
              else if (arg->kind == PY_dstar_arg)
                dstar_arg = arg->children[0];
              else if (star_arg)
                fail("error line %d: a positional argument after '*' unpacking is not supported (issues/182)",
                     ctx.lineno);
              else
                pos_args.add(arg);
            }
          }
          for (auto a : pos_args.values()) build_if1_pyda(a, ctx);
          if (star_arg) build_if1_pyda(star_arg, ctx);
          for (auto a : kw_vals.values()) build_if1_pyda(a, ctx);
          if (dstar_arg) build_if1_pyda(dstar_arg, ctx);
          for (auto a : pos_args.values()) if1_gen(if1, &ast->code, getAST(a, ctx)->code);
          if (star_arg) if1_gen(if1, &ast->code, getAST(star_arg, ctx)->code);
          for (auto a : kw_vals.values()) if1_gen(if1, &ast->code, getAST(a, ctx)->code);
          if (dstar_arg) if1_gen(if1, &ast->code, getAST(dstar_arg, ctx)->code);
          Sym *star_val = nullptr, *dstar_val = nullptr;
          if (star_arg) {
            star_val = new_sym(ast);
            star_val->is_rest = 1;
            call_method(&ast->code, ast, getAST(star_arg, ctx)->rval, make_symbol("__pyc_star_args__"), star_val, 0);
          }
          if (dstar_arg) {
            dstar_val = new_sym(ast);
            dstar_val->is_rest = 1;
            call_method(&ast->code, ast, getAST(dstar_arg, ctx)->rval, make_symbol("__pyc_star_kwargs__"), dstar_val, 0);
          }
          if ((star_val || dstar_val) && pending_member && qual_fn)
            fail("error line %d: '*' and '**' unpacking in a call of a classmethod is not supported (issues/182)",
                 ctx.lineno);
          // issues/196: `"literal".format(...)`, with no `*`/`**` unpacking.
          if (pending_member && i == 2 && !star_val && !dstar_val && !qual_cls &&
              n->children[0]->kind == PY_string && pending_sym == make_symbol("format") &&
              lower_literal_format(n->children[0], pos_args, kw_keys, kw_vals, ast, ctx)) {
            cur_val = ast->rval;
            pending_member = false;
            continue;
          }
          // struct calls with a constant format, and an array with a constant
          // float typecode (issues/214), by the callee's symbol: the bare
          // name for `pack(...)`, the module member for `struct.pack(...)`.
          if (!pending_member && !star_val && !dstar_val) {
            Sym *callee = (i == 1 && n->children[0]->kind == PY_name) ? atom_ast->sym
                          : module_member_at == i - 1                       ? module_member
                                                                            : cur_val;
            if (lower_struct_call(callee, pos_args, kw_keys, ast, ctx)) {
              cur_val = ast->rval;
              continue;
            }
            if (Sym *fcls = float_array_class(callee, pos_args, ctx)) cur_val = fcls;
          }
          // Check for builtin call: only a call of the name itself. A static
          // method leaves no pending member, so `dict.fromkeys(x)` was
          // compiled as `dict(x)` (issues/207).
          if (i == 1 && !pending_member && build_builtin_call_pyda(atom_ast, trailer, ast, ctx)) {
            cur_val = ast->rval;
            continue;
          }
          // issue 027 feature: @classmethod called through a class --
          // `A.make(v)` (or `B.make(v)` for an inherited make). The
          // dispatch was resolved statically at the attribute trailer;
          // the class VALUE the call was made through becomes the
          // first (cls) argument, so `cls(...)` inside the body
          // constructs the right class via the ordinary
          // __new__-through-meta dispatch.
          if (pending_member && qual_fn) {
            Code *send = if1_send1(if1, &ast->code, ast);
            if1_add_send_arg(if1, send, qual_fn);
            if1_add_send_arg(if1, send, qual_cls);
            for (auto a : pos_args.values()) if1_add_send_arg(if1, send, getAST(a, ctx)->rval);
            for (int ki = 0; ki < kw_vals.n; ki++)
              if1_add_send_arg(if1, send, getAST(kw_vals[ki], ctx)->rval, cannonicalize_string(kw_keys[ki]->str_val));
            ast->rval = new_sym(ast);
            if1_add_send_result(if1, send, ast->rval);
            cur_val = ast->rval;
            // issue 011: qual_fn is statically resolved right here
            // (the classmethod the attribute trailer picked), so its
            // OWN can_raise bit (computed for every funcdef
            // regardless of whether any caller's plain-call edge
            // pointed at it) is usable directly.
            emit_exc_check(&ast->code, ast, ctx, qual_fn);
            pending_member = false;
            qual_cls = qual_fn = nullptr;
            continue;
          }
          Code *send = nullptr;
          int arg_start = 0;
          Sym *plain_callee = nullptr;  // issue 011: set only for the non-method branch below
          if (pending_member) {
            Sym *t = new_sym(ast);
            Sym *obj;
            if (qual_cls && pos_args.n >= 1) {
              // issue 027: qualified regular method with an explicit
              // receiver -- `Base.method(recv, ...)`. Static dispatch
              // as Base via Sym::aspect (the mechanism super() uses):
              // the receiver value flows through a temp that
              // masquerades as Base for pattern matching while keeping
              // its concrete type. The aspect here is FINAL -- unlike
              // super()'s, it must NOT be superclass-hopped by
              // fixup_aspect (which now only rewrites the Syms super's
              // lowering registers in super_aspect_syms).
              obj = new_sym(ast);
              obj->aspect = qual_cls;
              if1_move(if1, &ast->code, getAST(pos_args[0], ctx)->rval, obj, ast);
              arg_start = 1;
            } else {
              obj = cur_val->self ? cur_val->self : cur_val;
            }
            Code *op = if1_send(if1, &ast->code, 4, 1, sym_operator, obj, sym_period, pending_sym, t);
            op->ast = ast;
            op->partial = Partial_OK;
            send = if1_send1(if1, &ast->code, ast);
            if1_add_send_arg(if1, send, t);
            pending_member = false;
            qual_cls = qual_fn = nullptr;
          } else {
            send = if1_send1(if1, &ast->code, ast);
            if1_add_send_arg(if1, send, cur_val);
            // issue 011: NOT cur_val -- for a top-level function
            // reference, PY_name's is_module_data_var load path
            // (build_if1_pyda's PY_name case) rewrites ast->rval to
            // a fresh, unnamed load-temp of the STABLE ast->sym, so
            // cur_val at this point can be that temp instead of the
            // Sym compute_can_raise's collect_can_raise actually
            // resolved against (getAST(atom)->sym, never
            // overwritten). Only valid when this call trailer sits
            // DIRECTLY on the bare-name atom (i==1, matching
            // collect_can_raise's own shape check) -- a call further
            // down a chain (foo(...).bar(), or any call whose atom
            // isn't a plain name) has no such stable Sym to resolve.
            if (i == 1 && n->children[0]->kind == PY_name && n->children[0]->ctx != PY_STORE)
              plain_callee = atom_ast->sym;
          }
          for (int ai = arg_start; ai < pos_args.n; ai++) if1_add_send_arg(if1, send, getAST(pos_args[ai], ctx)->rval);
          // Keyword arguments: pass each value under its parameter name.
          // The IFA matcher (pattern.cc positional_to_named /
          // named_to_positional) maps these onto the callee's formals by
          // name, so the name string must be interned the same way formal
          // parameter names are (cannonicalize_string == the IF1 string
          // table). Previously kw args were collected and their values
          // built but never added to the send at all -- silently dropped,
          // leaving the callee's params untyped, which surfaced far away
          // as "unresolved call '__gt__'" etc. (issue 025 bucket A;
          // timsort's `sort(low=0, high=len(list_))`). The key node is a
          // bare identifier; only its string is read (never resolved as a
          // variable, which would spuriously globalize it like the
          // attribute-name bug).
          if (star_val) if1_add_send_arg(if1, send, star_val);
          for (int ki = 0; ki < kw_vals.n; ki++)
            if1_add_send_arg(if1, send, getAST(kw_vals[ki], ctx)->rval, cannonicalize_string(kw_keys[ki]->str_val));
          if (dstar_val) if1_add_send_arg(if1, send, dstar_val);
          ast->rval = new_sym(ast);
          if1_add_send_result(if1, send, ast->rval);
          cur_val = ast->rval;
          // issue 011: the pending-exception check after every user
          // call (plain and method) is what propagates a raise
          // through intermediate frames. Builtin intercepts skipped
          // via the `continue`s above; prim/operator dunder sends
          // (a+b etc.) are not checked -- v1 scope, see the issue.
          // plain_callee is null for method calls (pending_member --
          // dynamic dispatch, not resolvable here); resolve_plain_callee
          // returns null too for anything compute_can_raise couldn't
          // attribute a bit to (a class value/constructor call, a
          // variable holding a callable) -- emit_exc_check falls back
          // to the whole-program gate in either case, unchanged from
          // before this optimization.
          //
          // A primitive or C runtime call never leaves one pending
          // (collect_can_raise's `intrinsic`), and a check would keep the
          // library's one-line wrappers of them from being inlined.
          if (plain_callee != sym_primitive && plain_callee != sym_operator && plain_callee != sym___pyc_c_call__)
            emit_exc_check(&ast->code, ast, ctx, resolve_plain_callee(plain_callee, ctx));
        } else if (trailer->kind == PY_subscript) {
          // Flush pending member
          if (pending_member) {
            Sym *t = new_sym(ast);
            // A class name's value is its meta instance (`->self`); every
            // other member flush reads through it, and `Cls.attr[i]` did
            // not, so a class attribute read through a subscript was
            // looked up on the class Sym and came back unresolved.
            Sym *obj = cur_val->self ? cur_val->self : cur_val;
            emit_member_read(&ast->code, ast, ctx, obj, pending_sym, t);
            cur_val = t;
            pending_member = false;
            qual_cls = qual_fn = nullptr;
          }
          // subscriptlist or single expr
          PyDAST *sub_node = (trailer->children.n > 0) ? trailer->children[0] : nullptr;
          if (!sub_node) break;
          // Handle slice vs index
          if (sub_node->kind == PY_slice) {
            // slice: int_val encodes has_lower(bit0)|has_upper(bit1); last child may be PY_slice (step/sliceop)
            bool has_lower = sub_node->is_int ? (sub_node->int_val & 1) : false;
            bool has_upper = sub_node->is_int ? (sub_node->int_val & 2) : false;
            // An omitted bound's real default depends on the step's
            // sign (`a[::-1]` needs lower=len-1/upper=before-0, not
            // the positive-step lower=0/upper=len) -- the step isn't
            // always a compile-time constant, so these can't be
            // resolved here. INT_MIN/INT_MAX are sentinels the
            // getslice runtime helpers (_CG_list_getslice_internal,
            // _CG_string_getslice) resolve against the actual
            // (possibly runtime) step's sign; a real slice bound of
            // exactly INT_MIN/INT_MAX is never legitimately reachable
            // (they'd already clamp to a real index), matching how
            // INT_MAX was already used as the upper sentinel before
            // this fix -- only the lower default's sentinel changed
            // (was a plain 0, indistinguishable from a user-supplied
            // 0 and always wrong for a negative step).
            Sym *l = int64_constant(INT_MIN), *u = int64_constant(INT_MAX), *s = nullptr;
            // issues/241: the same bounds as written, None for an omitted one:
            // what a class's own __getitem__ sees (__pyc_any_type__'s
            // __pyc_getslice__). The built-in sequences ignore them.
            Sym *ol = sym_nil, *ou = sym_nil, *os = sym_nil;
            int cidx = 0;
            // Check if last child is PY_slice (the sliceop/step)
            bool has_step = (sub_node->children.n > 0 &&
                             sub_node->children[sub_node->children.n-1]->kind == PY_slice);
            int value_children = sub_node->children.n - (has_step ? 1 : 0);
            if (has_step) {
              PyDAST *sliceop = sub_node->children[sub_node->children.n-1];
              if (sliceop->children.n > 0) {
                build_if1_pyda(sliceop->children[0], ctx);
                if1_gen(if1, &ast->code, getAST(sliceop->children[0], ctx)->code);
                os = s = getAST(sliceop->children[0], ctx)->rval;
              } else
                s = int64_constant(1);
            }
            if (has_lower && cidx < value_children) {
              build_if1_pyda(sub_node->children[cidx], ctx);
              if1_gen(if1, &ast->code, getAST(sub_node->children[cidx], ctx)->code);
              ol = l = getAST(sub_node->children[cidx], ctx)->rval;
              cidx++;
            }
            if (has_upper && cidx < value_children) {
              build_if1_pyda(sub_node->children[cidx], ctx);
              if1_gen(if1, &ast->code, getAST(sub_node->children[cidx], ctx)->code);
              ou = u = getAST(sub_node->children[cidx], ctx)->rval;
            }
            ast->is_object_index = 1;
            ast->is_slice = 1;
            bool store = (n->ctx == PY_STORE && i == n->children.n - 1);
            if (!has_step) s = int64_constant(1);
            // issues/166: a slice `del` is built with the STORE shape but
            // is NOT a store -- `del o[i:j:k]` removes the selected
            // elements and shrinks, where `o[i:j:k] = []` is a length
            // mismatch. Route it to __pyc_delslice__, which takes no value
            // argument, so the step survives all the way to the runtime.
            // issues/175: a slice send can raise (bytearray's length
            // check), so it is followed by the pending-exception check a
            // call gets. Not the store here: its value is attached later,
            // by the assignment, which finds the send as the LAST one in
            // this code (find_send), so the assignment emits that check
            // after it. An item subscript gets its check below.
            if (store && ctx.building_del_target) {
              call_method(&ast->code, ast, cur_val, sym___pyc_delslice__, (ast->rval = new_sym(ast)), 6, l, u, s, ol, ou, os);
              emit_exc_check(&ast->code, ast, ctx);
            } else if (store && ctx.building_augassign_target) {
              // issues/043: `o[i:j] op= x` reads the slice here; PY_augassign
              // applies the operator to it and writes the result back.
              call_method(&ast->code, ast, cur_val, sym___pyc_getslice__, (ast->rval = new_sym(ast)), 6, l, u, s, ol, ou, os);
              emit_exc_check(&ast->code, ast, ctx);
              ctx.aug_slice_obj = cur_val, ctx.aug_slice_l = l, ctx.aug_slice_u = u, ctx.aug_slice_s = s;
              ctx.aug_slice_ol = ol, ctx.aug_slice_ou = ou, ctx.aug_slice_os = os;
            } else if (store)
              call_method(&ast->code, ast, cur_val, sym___pyc_setslice__, (ast->rval = new_sym(ast)), 6, l, u, s, ol, ou, os);
            else {
              call_method(&ast->code, ast, cur_val, sym___pyc_getslice__, (ast->rval = new_sym(ast)), 6, l, u, s, ol, ou, os);
              emit_exc_check(&ast->code, ast, ctx);
            }
            cur_val = ast->rval;
          } else {
            build_if1_pyda(sub_node, ctx);
            PycAST *sub_ast = getAST(sub_node, ctx);
            if1_gen(if1, &ast->code, sub_ast->code);
            ast->is_object_index = 1;
            if (n->ctx == PY_STORE && i == n->children.n - 1) {
              // Defer the __setitem__ call to the assignment/augassign
              // caller (mirrors is_member's obj/name deferral below) --
              // augmented assignment needs a __getitem__ read using this
              // same object+index before any __setitem__ write; eagerly
              // building __setitem__ here (as the slice branch above
              // still does) left augmented assignment with no way to
              // read the prior value, silently discarding the op and
              // storing the raw RHS instead (issues/025 rubik2).
              ast->rval = cur_val;
              ast->sym = sub_ast->rval;
            } else {
              call_method(&ast->code, ast, cur_val, sym___getitem__, (ast->rval = new_sym(ast)), 1, sub_ast->rval);
              // issues/175: d[missing] raises KeyError.
              emit_subscript_check(&ast->code, ast, ctx);
              cur_val = ast->rval;
            }
          }
        } else {
          // '**' factor: flush any pending member, then generate __pow__
          if (pending_member) {
            Sym *obj = cur_val->self ? cur_val->self : cur_val;
            Sym *t = new_sym(ast);
            emit_member_read(&ast->code, ast, ctx, obj, pending_sym, t);
            cur_val = t;
            pending_member = false;
            qual_cls = qual_fn = nullptr;
          }
          build_if1_pyda(trailer, ctx);
          PycAST *rhs = getAST(trailer, ctx);
          if1_gen(if1, &ast->code, rhs->code);
          Sym *result = new_sym(ast);
          emit_operator(&ast->code, ast, ctx, make_symbol("__pow__"), cur_val, rhs->rval, result);
          cur_val = result;
        }
      }
      // Flush final pending member
      if (pending_member) {
        Sym *obj = cur_val->self ? cur_val->self : cur_val;
        if (n->ctx == PY_STORE) {
          ast->member_class = cur_val->self && cur_val->type_kind == Type_RECORD ? cur_val : nullptr;
          ast->is_member = 1;
          ast->sym = pending_sym;
          ast->rval = obj;
        } else {
          Sym *t = new_sym(ast);
          emit_member_read(&ast->code, ast, ctx, obj, pending_sym, t);
          ast->rval = t;
        }
      } else {
        ast->rval = cur_val;
        if (module_global_target) ast->sym = module_global_target;
      }
      if (temp_file) call_method(&ast->code, ast, temp_file, make_symbol("close"), new_sym(ast), 0);
      return 0;
    }

    case PY_name: {
      // rval already set by build_syms_pyda; handle class member access
      TEST_SCOPE printf("%sfound '%s' at level %d\n", ast->sym ? "" : "not ", n->str_val, 0);
      bool load = (n->ctx != PY_STORE);
      // issues/169: a local class's body or method reading an enclosing
      // function's local reads its captured copy.
      if (load && ast->sym) {
        PycScope *sc = ctx.scope_stack.last();
        if (sc->cap_formals.get(ast->sym) || sc->cap_fields.get(ast->sym)) {
          ast->rval = pyc_read_captured(sc, ast->sym, &ast->code, ast, ctx);
          return 0;
        }
      }
      Sym *in = ctx.scope_stack[ctx.scope_stack.n - 1]->in;
      if (in && in->type_kind == Type_RECORD && in->has.in(ast->sym)) {
        // issues/249: a method's name in its class body is the plain function,
        // which binds to an instance when it is read through one. The read
        // of `prototype.f` below gives that too, unless `self` is all `f`
        // needs: then it is a call of `f`. (Naming the function in every case
        // is as right, but types a class one pass sooner, and ifa/170 keeps
        // what such a pass gets wrong: the repro at its end.)
        Sym *method = ast->sym->alias && ast->sym->alias->is_fun ? ast->sym->alias : nullptr;
        if (load && method && callable_with_self_alone(method))
          ast->rval = method;
        else if (load)
          if1_send(if1, &ast->code, 4, 1, sym_operator, ctx.fun()->self, sym_period,
                   make_symbol(ast->sym->name), (ast->rval = new_sym(ast)))
              ->ast = ast;
        else {
          ast->is_member = 1;
          ast->sym = make_symbol(ast->sym->name);
          ast->rval = ctx.fun()->self;
        }
      } else if (load && ast->sym && ctx.def_internal_fn.get(ast->sym) &&
                 [&] {
                   Sym *ifn = ctx.def_internal_fn.get(ast->sym);
                   for (int i = ctx.scope_stack.n - 1; i >= 0; i--)
                     if (ctx.scope_stack[i]->fun == ifn) return true;
                   return false;
                 }()) {
        // issues/007: a function's own name referenced INSIDE its own
        // body (recursion) resolves to the internal function Sym
        // directly -- see def_internal_fn in python_ifa_int.h. For a
        // CAPTURING nested def (issues/001 carrier class), the
        // callable value is the carrier instance, which inside the
        // body is exactly `self` (fn->self, set before the body walk)
        // -- so a recursive `count(n-1)` becomes a call on self.
        Sym *ifn = ctx.def_internal_fn.get(ast->sym);
        // A generator's internal Sym is its coroutine BODY, which returns the
        // raw handle; a recursive call must get a generator object, i.e. go
        // through the wrapper the public name is bound to (gen_def_wrapper).
        Sym *gw = ifn->self ? nullptr : ctx.gen_def_wrapper.get(ifn);
        ast->rval = ifn->self ? ifn->self : (gw ? gw : ifn);
      } else if (load && is_module_data_var(ast->sym) && [&]() {
                   // ifa/177: inside a guard's true branch, reuse the
                   // guard's own load (see build_if_pyda).
                   for (int i = ctx.reuse_var.n - 1; i >= 0; i--)
                     if (ctx.reuse_var[i] == ast->sym && ctx.reuse_scope[i] == ctx.scope_stack.last()) {
                       ast->rval = ctx.reuse_temp[i];
                       return false;
                     }
                   return true;
                 }()) {
        // ifa/issues/031 step 2: treat a module-level data variable
        // as a memory cell, not a register -- each *read* loads the
        // cell into a fresh local temp. The temp is on FA's
        // first-class track (SSU-renamed, EntrySet-contoured,
        // eligible for issue-025 narrowing and per-read
        // concretization); the cell's shared GLOBAL_CONTOUR AVar
        // keeps the sound flow-insensitive union of all stores.
        // Stores (ctx == PY_STORE) still write the cell directly.
        Sym *t = new_sym(ast);
        if1_move(if1, &ast->code, ast->sym, t, ast);
        ast->rval = t;
      }
      return 0;
    }

    case PY_number:
      ast->rval = make_num_pyda(n, ctx);
      return 0;

    case PY_string: {
      // issues/117: adjacent literals concatenate, and the f-string may
      // be any one of them (`'plain' f'{x}'` is as legal as the reverse)
      // -- so the interpolating path is taken if ANY fragment carries an
      // `f` prefix, not just the first.
      bool is_fstring = false;
      for (const char *p = n->str_val; p && *p;) {
        const char *cstart, *cend;
        bool frag_raw, frag_f, frag_bytes;
        const char *next = scan_string_literal(p, &cstart, &cend, &frag_raw, &frag_f, &frag_bytes);
        if (!next) break;
        if (frag_f) { is_fstring = true; break; }
        p = skip_between_string_literals(next);
      }
      if (is_fstring)
        build_fstring_pyda(n, ast, ctx);
      else
        ast->rval = eval_string_pyda(n, ctx);
      return 0;
    }

    case PY_list: {
      // issues/023: listmaker's grammar now also accepts a star_expr
      // element (needed for sequence-pattern star capture -- see
      // build_pattern_match's PY_list/PY_tuple case, which intercepts
      // pattern position entirely before reaching here). An ordinary
      // list LITERAL with a star element (`[1, *y, 2]`, PEP 448) is a
      // side effect of sharing that grammar rule, not a supported
      // pyc feature -- fail cleanly rather than silently building
      // `*y` as if it were a plain element (its own PY_star_expr
      // build_if1_pyda case just forwards the inner value unchanged).
      if (!ctx.building_assign_target)
        for (auto c : n->children.values())
          if (c->kind == PY_star_expr)
            fail("error line %d: list literal unpacking ('*expr' inside '[...]') is not yet supported", ctx.lineno);
      for (auto c : n->children.values()) {
        build_if1_pyda(c, ctx);
        if1_gen(if1, &ast->code, getAST(c, ctx)->code);
      }
      Code *send = if1_send1(if1, &ast->code, ast);
      if1_add_send_arg(if1, send, sym_primitive);
      if1_add_send_arg(if1, send, sym_make);
      if1_add_send_arg(if1, send, sym_list);
      for (auto c : n->children.values()) if1_add_send_arg(if1, send, getAST(c, ctx)->rval);
      ast->rval = new_sym(ast);
      if1_add_send_result(if1, send, ast->rval);
      return 0;
    }

    case PY_tuple: {
      // issues/023: same testlist_comp grammar-sharing side effect as
      // PY_list above, for parenthesized tuple literals (`(1, *y, 2)`).
      if (!ctx.building_assign_target)
        for (auto c : n->children.values())
          if (c->kind == PY_star_expr)
            fail("error line %d: tuple literal unpacking ('*expr' inside '(...)') is not yet supported", ctx.lineno);
      for (auto c : n->children.values()) {
        build_if1_pyda(c, ctx);
        if1_gen(if1, &ast->code, getAST(c, ctx)->code);
      }
      Code *send = if1_send1(if1, &ast->code, ast);
      if1_add_send_arg(if1, send, sym_primitive);
      if1_add_send_arg(if1, send, sym_make);
      // ifa/issues/104: build a tuple literal as a LIST, letting
      // clone.cc's tuple_able pick the representation per CreationSet --
      // record layout when the generic element AVar stayed bottom (every
      // access was a constant index, which is what a tuple normally is),
      // list layout otherwise. This case and PY_list above are otherwise
      // character-for-character identical. Off by default while measured.
      if1_add_send_arg(if1, send, unify_seq_enabled() ? sym_list : sym_tuple);
      for (auto c : n->children.values()) if1_add_send_arg(if1, send, getAST(c, ctx)->rval);
      ast->rval = new_sym(ast);
      if1_add_send_result(if1, send, ast->rval);
      return 0;
    }

    case PY_star_expr: {
      // issues/024: `*b` inside an assignment-target tuple (`a, *b =
      // ...`). Only meaningful there -- emit_assign_to_target handles
      // the actual binding (a list slice, not a single element) by
      // recognizing this node among a tuple target's children
      // directly, unwrapping to children[0]. This case exists so the
      // ENCLOSING PY_tuple's own build_if1_pyda pass (which walks
      // every child, including this one, to build its -- for a
      // target, unused -- "make tuple from targets" send) has
      // something to build: it just recurses into the real inner
      // target, exactly like a plain (non-star) element would.
      build_if1_pyda(n->children[0], ctx);
      PycAST *inner = getAST(n->children[0], ctx);
      if1_gen(if1, &ast->code, inner->code);
      ast->rval = inner->rval;
      ast->sym = inner->sym;
      return 0;
    }

    case PY_listcomp: {
      // children: [elt_expr, PY_list_for]
      ast->rval = new_sym(ast);
      if1_send(if1, &ast->code, 3, 1, sym_primitive, sym_make, sym_list, ast->rval)->ast = ast;
      reenter_scope_pyda(n, ctx);
      Vec<PyDAST *> elts;
      elts.add(n->children[0]);
      build_list_comp_pyda(n->children[1], elts, ast, &ast->code, ctx);
      exit_scope(ctx);
      return 0;
    }

    case PY_ternary: {
      // children: [body_if_true, condition, else_val]
      ast->rval = new_sym(ast);
      Label *yes = if1_alloc_label(if1), *no = if1_alloc_label(if1), *end = if1_alloc_label(if1);
      build_test_pyda(n->children[1], ast, &ast->code, yes, no, ctx);
      for (int side = 0; side < 2; side++) {
        PyDAST *arm = n->children[side ? 2 : 0];
        if1_label(if1, &ast->code, ast, side ? no : yes);
        int reuse = side ? 0 : guard_reuse_begin(n->children[1], arm, ctx);
        build_if1_pyda(arm, ctx);
        guard_reuse_end(reuse, ctx);
        PycAST *v = getAST(arm, ctx);
        if1_gen(if1, &ast->code, v->code);
        if1_move(if1, &ast->code, v->rval, ast->rval, ast);
        if (!side) if1_goto(if1, &ast->code, end)->ast = ast;
      }
      if1_label(if1, &ast->code, ast, end);
      return 0;
    }

    case PY_testlist:
    case PY_exprlist: {
      // Single child: pass through; multiple: treat as tuple
      if (n->children.n == 1) {
        build_if1_pyda(n->children[0], ctx);
        PycAST *c = getAST(n->children[0], ctx);
        ast->code = c->code;
        ast->rval = c->rval;
        ast->sym = c->sym;
        ast->is_member = c->is_member;
        ast->is_object_index = c->is_object_index;
        ast->is_slice = c->is_slice;
      } else {
        for (auto c : n->children.values()) {
          build_if1_pyda(c, ctx);
          if1_gen(if1, &ast->code, getAST(c, ctx)->code);
        }
        Code *send = if1_send1(if1, &ast->code, ast);
        if1_add_send_arg(if1, send, sym_primitive);
        if1_add_send_arg(if1, send, sym_make);
        if1_add_send_arg(if1, send, sym_tuple);
        for (auto c : n->children.values()) if1_add_send_arg(if1, send, getAST(c, ctx)->rval);
        ast->rval = new_sym(ast);
        if1_add_send_result(if1, send, ast->rval);
        ast->sym = ast->rval;
      }
      return 0;
    }

    case PY_yield_stmt: {
      // issues/014: `yield expr` as a statement. children: [expr]
      // (testlist) or none (`yield` alone yields None). Lowered via a
      // "yield" primitive send exactly mirroring PY_await_expr's
      // "await" primitive below -- codegen (cg.cc, is_generator)
      // turns it into `co_yield <value>;`. The send's own result slot
      // (whatever a `.send(v)` delivers) genuinely has no consumer
      // here -- `yield foo` as a bare statement discards it just like
      // real Python does; PY_yield_expr below is the form that reads
      // it (`x = yield foo`).
      Sym *yval = sym_nil;
      if (n->children.n > 0) {
        build_if1_pyda(n->children[0], ctx);
        PycAST *val_ast = getAST(n->children[0], ctx);
        if1_gen(if1, &ast->code, val_ast->code);
        yval = val_ast->rval;
      }
      gen_yield_store(yval, ast, ctx);
      gen_suspend(yval, ast, ctx);
      return 0;
    }

    case PY_raise_stmt: {
      // issue 011 (option C): store the exception into the slot and
      // jump -- enclosing try dispatch, function return label (the
      // caller's post-call check continues the unwind), or the
      // module's unhandled block. The goto to the return label
      // deliberately bypasses the fall-through nil move into fn->ret
      // (gen_fun_pyda's tail), so the exceptional path contributes
      // NOTHING to the return type: the caller never reads the dead
      // result because its check fires first.
      //
      // issue 011 (per-callee can-raise gating, post-FA refinement):
      // mark the enclosing fun Sym directly -- every Fun CLONE FA
      // later makes of this Sym shares this same IF1 body, so the
      // bit is clone-invariant; compute_fun_can_raise seeds its
      // fixed point from it.
      if (ctx.fun()) ctx.fun()->direct_raise = 1;
      Sym *exc = nullptr;
      if (n->children.n) {
        build_if1_pyda(n->children[0], ctx);
        PycAST *v = getAST(n->children[0], ctx);
        if1_gen(if1, &ast->code, v->code);
        exc = v->rval;
        // Python-2-style `raise "message"` / `raise b"..."` (a bare
        // string/bytes value -- itself a TypeError in Python 3): wrap
        // it in Exception(...) so the exception slot stays
        // exception-typed. Storing a raw str/bytes into the shared
        // `__pyc_exc__` global widens it to a {None, str, ...} union
        // that every program-wide `if __pyc_exc__ is not None`
        // can-raise check then threads; on its own harmless, but
        // combined with other unions it was enough to tip FA's
        // splitter into an unrelated NOTYPE cascade
        // (shedskin_examples/chess's `raise "no move found"`). Wrapping
        // matches Python-2 string-exception intent -- str(Exception(m))
        // == m preserves the message -- and keeps the slot a clean
        // exception union. Only fires when the operand's type is
        // statically string/bytes here (a literal, or a value already
        // typed so by build time); a dynamically-str value is left
        // alone (its type isn't known pre-FA, and the raw-value case is
        // rare). Ordered before the Type_RECORD case; the two are
        // mutually exclusive.
        //
        // issues/171: this is an ACCOMMODATION -- CPython 3 raises
        // TypeError here -- so it is permissive-only and announces
        // itself. Under --strict the program is refused, naming the
        // error; PYC_RAISE_STRING=0 refuses it in permissive mode too.
        if (exc && (exc->type == sym_string || exc->type == sym_bytes)) {
          static int accept = -1;
          if (accept < 0) {
            cchar *v = getenv("PYC_RAISE_STRING");
            accept = runtime_errors && (!v || atoi(v));
          }
          if (!accept)
            fail("error line %d, raise of a %s value: exceptions must derive from BaseException (CPython 3 raises "
                 "TypeError); pyc accepts this Python-2 idiom only in permissive mode (issues/171)",
                 ctx.lineno, exc->type == sym_string ? "str" : "bytes");
          fprintf(stderr,
                  "warning line %d, raise of a %s value wrapped in Exception(...): a Python-2 idiom that CPython 3 "
                  "rejects with TypeError (issues/171)\n",
                  ctx.lineno, exc->type == sym_string ? "str" : "bytes");
          PycSymbol *ec = make_PycSymbol(ctx, "Exception", PYC_USE);
          if (!ec) fail("error line %d, builtin Exception not found", ctx.lineno);
          Code *send = if1_send1(if1, &ast->code, ast);
          if1_add_send_arg(if1, send, ec->sym);
          if1_add_send_arg(if1, send, exc);
          exc = new_sym(ast);
          if1_add_send_result(if1, send, exc);
        }
        // `raise Cls` (a bare class reference, Type_RECORD at build
        // time): instantiate with no args, matching CPython.
        else if (exc && exc->type_kind == Type_RECORD) {
          Code *send = if1_send1(if1, &ast->code, ast);
          if1_add_send_arg(if1, send, exc);
          exc = new_sym(ast);
          if1_add_send_result(if1, send, exc);
        }
        // `raise X from Y`: Y is evaluated; chaining isn't modeled.
        if (n->children.n > 1) {
          build_if1_pyda(n->children[1], ctx);
          if1_gen(if1, &ast->code, getAST(n->children[1], ctx)->code);
        }
      } else {
        // bare `raise`: re-raise the innermost handler's exception
        // (the dispatch block saved it before clearing the slot).
        if (!ctx.handler_exc.n) fail("error line %d, bare 'raise' outside an except handler", ctx.lineno);
        exc = ctx.handler_exc.last();
      }
      if1_move(if1, &ast->code, exc, exc_slot(ctx), ast);
      Label *target = exc_transfer_target(ctx);
      if (!target) fail("error line %d, 'raise' not supported in this context (class body/lambda)", ctx.lineno);
      goto_exc_target(&ast->code, ast, ctx, target);
      return 0;
    }

    case PY_try_stmt: {
      // issue 011 (option C). Layout (all ordinary labels/gotos):
      //     <body>            raises/checks inside goto Ldispatch
      //     <else-suite>      exceptions here go to Lresume (finally)
      //     goto Lresume
      //   Ldispatch:
      //     t = __pyc_exc__
      //     clause chain: isinstance(t, X)? -> clear slot, bind
      //       `as e`, run handler (its exceptions go to Lresume),
      //       goto Lresume
      //     (no clause matched: fall into Lresume, slot still set)
      //   Lresume:
      //     <finally-suite>
      //     if __pyc_exc__ is not None: goto <outer transfer>
      // The single post-finally check makes finally run exactly once
      // on every path (normal, handled, unmatched, handler-raise)
      // with NO code duplication: paths that must keep unwinding
      // simply arrive at Lresume with the slot still set. A
      // handler-less try/finally points the body's dispatch straight
      // at Lresume for the same reason.
      // Children: body suite, except_handler*, else_clause?,
      // finally_clause?.
      PyDAST *body = n->children[0];
      Vec<PyDAST *> handlers;
      PyDAST *elsec = nullptr, *finallyc = nullptr;
      for (int i = 1; i < n->children.n; i++) {
        PyDAST *c = n->children[i];
        if (c->kind == PY_except_handler) handlers.add(c);
        else if (c->kind == PY_else_clause) elsec = c;
        else if (c->kind == PY_finally_clause) finallyc = c;
      }
      // No finally: once every clause is exhausted at runtime, the
      // exception WILL keep propagating -- but FA can't prove that
      // "no class matched" fallthrough dead the way it can for a
      // raise/handler local to this function's own body, because the
      // slot's type is a whole-program union threaded across call
      // boundaries (unlike a direct in-body raise, where FA tracks
      // the exact CS). Landing this dead-at-runtime-but-not-provably-
      // dead-in-IR edge on Lresume merges a spurious extra type arm
      // into whatever the try's OTHER (live) exits define -- observed
      // as a `print(f())`-style caller's dispatch failing to find a
      // match on a Var codegen never assigned a concrete type,
      // exactly the goto_exc_target class of bug, but from THIS edge
      // instead. So without a finally, route the fallthrough straight
      // to the outer transfer target (bypassing Lresume, and with it
      // the post-check below) instead of merging it into the try's
      // normal-completion exit at all.
      bool has_finally = finallyc && finallyc->children.n;
      Label *Lresume = if1_alloc_label(if1);
      // With a finally, an exception nothing here catches goes to Lunwind,
      // which hands it to the suite at Lresume (emit_finally).
      Label *Lunwind = has_finally ? if1_alloc_label(if1) : nullptr;
      Label *finally_outer = has_finally && !ctx.is_builtin() && pyc_program_has_raise ? exc_transfer_target(ctx) : nullptr;
      Sym *how = has_finally ? new_sym(ast) : nullptr;
      auto resume = [&]() {
        if (how) if1_move(if1, &ast->code, sym_nil, how, ast);
        if1_goto(if1, &ast->code, Lresume);
      };
      if (has_finally) {
        WithCleanup w{nullptr, ctx.loop_depth, ctx.fun(), ctx.try_stack.n};
        w.finally = Lresume;
        w.how = how;
        ctx.with_stack.add(w);
      }
      Label *Ldispatch = handlers.n ? if1_alloc_label(if1) : has_finally ? Lunwind : Lresume;
      ctx.try_stack.add(PycTryFrame{Ldispatch, ctx.fun()});
      build_if1_pyda(body, ctx);
      ctx.try_stack.n--;
      if1_gen(if1, &ast->code, getAST(body, ctx)->code);
      // Resolved once try_stack excludes this try's own frame (popped
      // after body above): exactly where anything that can no longer
      // be handled AT THIS try goes next -- the unmatched-dispatch
      // fallthrough below, AND (no finally: see goto_exc_target) a
      // raise from inside the else-clause or a handler body, which
      // likewise has nowhere further to go at this level. Routing
      // those straight here instead of through Lresume keeps
      // goto_exc_target's def-less escape edge terminal -- landing
      // it on Lresume, a merge point OTHER edges (normal completion,
      // a matched handler) also feed with real values, is what made
      // codegen's phy reconstruction invent a value from garbage for
      // the escape edge (a bare re-raise after a handler ran hit
      // this). With a finally, these fall through to Lresume as
      // before: finally must run once regardless of which edge got
      // here, so it can't be skipped the way the dead-in-practice
      // unmatched-dispatch edge can.
      Label *escape = has_finally ? nullptr : exc_transfer_target(ctx);
      Label *raise_in_clause_target = has_finally ? Lunwind : escape ? escape : Lresume;
      if (elsec && elsec->children.n) {
        PyDAST *blk = elsec->children.last();
        ctx.try_stack.add(PycTryFrame{raise_in_clause_target, ctx.fun()});
        build_if1_pyda(blk, ctx);
        ctx.try_stack.n--;
        if1_gen(if1, &ast->code, getAST(blk, ctx)->code);
      }
      bool ended_bare = false;
      if (handlers.n) {
        resume();
        if1_label(if1, &ast->code, ast, Ldispatch);
        Sym *t = new_sym(ast);
        if1_move(if1, &ast->code, exc_slot(ctx), t, ast);
        ctx.handler_exc.add(t);
        for (int hi = 0; hi < handlers.n; hi++) {
          PyDAST *h = handlers[hi];
          PyDAST *cl = h->children[0];  // PY_except_clause
          PyDAST *hbody = h->children.last();
          bool bare = (cl->children.n == 0);
          Label *Lnext = bare ? nullptr : if1_alloc_label(if1);
          if (!bare) {
            // `except X:` or `except (X, Y):` -- first isinstance
            // match wins; the true-branch entry into the handler is
            // what narrows t (and so the `as e` binding).
            Vec<PyDAST *> cls_nodes;
            if (cl->children[0]->kind == PY_tuple)
              for (auto c : cl->children[0]->children.values()) cls_nodes.add(c);
            else
              cls_nodes.add(cl->children[0]);
            Label *Lmatch = if1_alloc_label(if1);
            for (int ci = 0; ci < cls_nodes.n; ci++) {
              build_if1_pyda(cls_nodes[ci], ctx);
              if1_gen(if1, &ast->code, getAST(cls_nodes[ci], ctx)->code);
              // Raw sym_primitive isinstance send, NOT
              // build_isinstance_call's ordinary-call form: that form
              // routes through isinstance()'s own Python-level
              // wrapper (__pyc__/05_builtins.py), a single function
              // FA can (and, empirically, does once two DIFFERENT
              // classes are ever checked anywhere in the program --
              // e.g. one try/except AssertionError plus another
              // try/except ValueError) generalize into ONE shared
              // clone taking a runtime class value, rather than a
              // separate monomorphic clone per distinct class arg --
              // __pyc_clone_constants__'s clone_for_constants marking
              // doesn't reliably prevent this sharing across call
              // sites. cg.cc's/cg_emit_llvm.cc's isinstance emission
              // reads the class arg's Sym identity directly (not its
              // runtime value), so emitting the send here directly
              // (this exact call site, never shared with any other)
              // keeps the class arg a genuine compile-time constant
              // every time, regardless of what else the program
              // checks elsewhere.
              Sym *c = new_sym(ast);
              if1_send(if1, &ast->code, 4, 1, sym_primitive, make_symbol("isinstance"), t,
                       getAST(cls_nodes[ci], ctx)->rval, c)->ast = ast;
              Code *ifc = if1_if_goto(if1, &ast->code, c, ast);
              if1_if_label_true(if1, ifc, Lmatch, ast);
              if1_if_label_false(if1, ifc, if1_label(if1, &ast->code, ast), ast);
            }
            if1_goto(if1, &ast->code, Lnext);
            if1_label(if1, &ast->code, ast, Lmatch);
          }
          if1_move(if1, &ast->code, sym_nil, exc_slot(ctx), ast);
          if (cl->children.n == 2 && cl->children[1]->kind == PY_name) {
            PycAST *nm = getAST(cl->children[1], ctx);
            if1_move(if1, &ast->code, t, nm->sym, ast);
          }
          ctx.try_stack.add(PycTryFrame{raise_in_clause_target, ctx.fun()});
          build_if1_pyda(hbody, ctx);
          ctx.try_stack.n--;
          if1_gen(if1, &ast->code, getAST(hbody, ctx)->code);
          resume();
          if (Lnext) if1_label(if1, &ast->code, ast, Lnext);
          if (bare) { ended_bare = true; break; }  // matches everything; later clauses dead
        }
        ctx.handler_exc.pop();
        // Every clause exhausted without a match: propagate straight
        // to escape (see the comment above `escape`'s declaration),
        // never touching Lresume -- unless a bare handler already
        // guarantees there's no such edge, or a finally needs to run
        // first (then this falls into Lresume as before, WITH the
        // slot still set, which is exactly what the post-finally
        // check below is for).
        if (!ended_bare && escape) goto_exc_target(&ast->code, ast, ctx, escape);
        if (!ended_bare && has_finally) if1_goto(if1, &ast->code, Lunwind);
      }
      if (has_finally) {
        if (!handlers.n) resume();
        if1_label(if1, &ast->code, ast, Lunwind);
        if (finally_outer) {
          // Always an exception. The test is for the analysis: the slot's
          // type has None in it, which `how` must have only when the
          // statement ended normally.
          Sym *exc = new_sym(ast);
          if1_move(if1, &ast->code, exc_slot(ctx), exc, ast);
          Sym *is = new_sym(ast);
          if1_send(if1, &ast->code, 4, 1, sym_primitive, make_symbol("isinstance"), exc,
                   resolve_global_class("BaseException", ctx), is)->ast = ast;
          Code *ifc = if1_if_goto(if1, &ast->code, is, ast);
          Label *yes = if1_alloc_label(if1), *no = if1_alloc_label(if1);
          if1_if_label_true(if1, ifc, yes, ast);
          if1_if_label_false(if1, ifc, no, ast);
          if1_label(if1, &ast->code, ast, no);
          goto_exc_target(&ast->code, ast, ctx, finally_outer);
          if1_label(if1, &ast->code, ast, yes);
          if1_move(if1, &ast->code, sym_nil, exc_slot(ctx), ast);
          if1_move(if1, &ast->code, exc, how, ast);
          if1_goto(if1, &ast->code, Lresume);
        } else
          resume();
        WithCleanup w = ctx.with_stack.last();
        ctx.with_stack.n--;
        emit_finally(finallyc->children.last(), ast, ctx, w, finally_outer);
        return 0;
      }
      if1_label(if1, &ast->code, ast, Lresume);
      // NOT skippable just because the unmatched-dispatch edge was
      // rerouted above: a handler body (or else-clause) can ITSELF
      // raise -- including a bare re-raise, which targets exactly
      // this Lresume while building the handler body (try_stack's
      // temporary {Lresume, fun} frame) -- landing here with the
      // slot genuinely pending. That's real, intentional control
      // flow (unlike the unmatched-dispatch edge, which is dead at
      // runtime whenever it can't be proven so), so it always needs
      // this check to keep propagating.
      emit_exc_check(&ast->code, ast, ctx);
      return 0;
    }
    case PY_except_clause:
    case PY_except_handler:
    case PY_finally_clause:
      // Built inline by the PY_try_stmt case above; no-op defensively.
      return 0;
    case PY_with_stmt: {
      build_if1_with_items(n, 0, ctx, ast);
      return 0;
    }
    case PY_with_item:
      fail("error line %d, statement not supported in pyda path", ctx.lineno);
      return -1;

    case PY_await_expr: {
      build_if1_pyda(n->children[0], ctx);
      PycAST *val_ast = getAST(n->children[0], ctx);
      if1_gen(if1, &ast->code, val_ast->code);
      ast->rval = new_sym(ast);
      Code *send = if1_send(if1, &ast->code, 3, 1, sym_primitive, make_symbol("await"), val_ast->rval, ast->rval);
      send->ast = ast;
      ast->sym = ast->rval;
      return 0;
    }

    case PY_assert_stmt: {
      // children: [cond] or [cond, msg], lowered to `if not cond:
      // __pyc_assert_fail__(msg)`. __pyc_assert_fail__ now raises a
      // real AssertionError (issue 011); this call is built directly
      // (if1_send1 + if1_add_send_arg) rather than through the
      // general PY_call trailer, so it needs its own post-call
      // emit_exc_check -- without one the raise would set the slot
      // and then silently fall through to cont_label instead of
      // propagating. The message expression is only built inside the
      // false branch (not evaluated eagerly before the check), matching
      // real Python's `assert cond, msg` never evaluating `msg` unless
      // the assertion fails.
      Label *cont_label = if1_alloc_label(if1), *fail_label = if1_alloc_label(if1);
      build_test_pyda(n->children[0], ast, &ast->code, cont_label, fail_label, ctx);
      if1_label(if1, &ast->code, ast, fail_label);
      Sym *msg_val;
      if (n->children.n > 1) {
        build_if1_pyda(n->children[1], ctx);
        PycAST *msg_ast = getAST(n->children[1], ctx);
        if1_gen(if1, &ast->code, msg_ast->code);
        msg_val = new_sym(ast);
        call_method(&ast->code, ast, msg_ast->rval, sym___str__, msg_val, 0);  // an exception it raises gives way to the AssertionError
      } else {
        msg_val = make_string("", 1);  // the "\0" of no argument (BaseException.__init__, issues/264)
      }
      PycSymbol *fail_fn = make_PycSymbol(ctx, "__pyc_assert_fail__", PYC_USE);
      if (!fail_fn) fail("error line %d, '__pyc_assert_fail__' not found (is __pyc__/05_builtins.py loaded?)", n->line);
      Code *send = if1_send1(if1, &ast->code, ast);
      if1_add_send_arg(if1, send, fail_fn->sym);
      if1_add_send_arg(if1, send, msg_val);
      if1_add_send_result(if1, send, new_sym(ast));
      // issue 011: __pyc_assert_fail__ always raises, so the check always
      // propagates. Its "nothing pending" edge never runs, and it leaves
      // too: falling through to cont_label brought the operand back
      // un-narrowed, and after `assert isinstance(x, A)` x was still any
      // class. The check itself stays: it is what FA keeps live after a
      // call that never returns (ifa/049).
      emit_exc_check(&ast->code, ast, ctx, resolve_plain_callee(fail_fn->sym, ctx));
      if (!ctx.is_builtin() && pyc_program_has_raise)
        if (Label *target = exc_transfer_target(ctx)) goto_exc_target(&ast->code, ast, ctx, target);
      if1_label(if1, &ast->code, ast, cont_label);
      return 0;
    }

    // Nodes that are handled by their parent
    case PY_list_for:
    case PY_list_if:
    case PY_comp_for:
    case PY_comp_if:
    case PY_else_clause:
    case PY_fpdef:
    case PY_fplist:
    case PY_varargslist:
    case PY_parameters:
    case PY_arg_default:
    case PY_star_arg:
    case PY_dstar_arg:
    case PY_arglist:
    case PY_keyword_arg:
    case PY_decorator:
    case PY_cmp_op:
      for (auto c : n->children.values()) build_if1_pyda(c, ctx);
      return 0;

    case PY_dict: {
      // issues/023: dictorsetmaker's grammar now also accepts a
      // trailing dict_rest_arg element (needed for mapping-pattern
      // `**rest` capture -- see build_pattern_match's PY_dict case,
      // which intercepts pattern position entirely before reaching
      // here). An ordinary dict LITERAL with a `**other` element
      // (`{**other, "k": 1}`, PEP 448 dict-merge) is a side effect of
      // sharing that grammar rule, not a supported pyc feature --
      // fail cleanly rather than silently DROPPING it (the flat-
      // literal loop below only walks children in pairs, so a
      // trailing odd child would otherwise just be ignored, an
      // observably-wrong dict with a missing merge). No assignment-
      // target collision risk here the way list/tuple literals had
      // (issue 023's star-capture landing) -- a dict literal is
      // never a legal assignment target in Python at all. Excludes
      // the comprehension shape (3 children: key, value, PY_comp_for
      // -- also an odd count, but unrelated).
      bool is_comp = n->children.n == 3 && n->children[2]->kind == PY_comp_for;
      if (!is_comp && n->children.n % 2 == 1)
        fail("error line %d: dict literal unpacking ('**expr' inside '{...}') is not yet supported", ctx.lineno);
      // Create dict instance directly at call site
      if (!ast->sym) fail("error line %d, 'dict' type not found (is __pyc__/07_dict.py loaded?)", n->line);
      Sym *dict_inst = emit_make_dict(ctx, ast, &ast->code, ast->sym);
      ast->rval = dict_inst;
      if (is_comp) {
        // Dict comprehension: {key: value for target in iter [if cond]}.
        // build_syms_pyda gave this its own scope (matching
        // PY_listcomp/PY_set); reenter it here the same way PY_listcomp
        // does via reenter_scope_pyda.
        reenter_scope_pyda(n, ctx);
        Vec<PyDAST *> elts;
        elts.add(n->children[0]);
        elts.add(n->children[1]);
        build_list_comp_pyda(n->children[2], elts, ast, &ast->code, ctx, sym___setitem__);
        exit_scope(ctx);
      } else {
        // Flat dict literal: {k1: v1, k2: v2, ...}
        for (int i = 0; i + 1 < n->children.n; i += 2) {
          build_if1_pyda(n->children[i], ctx);
          build_if1_pyda(n->children[i + 1], ctx);
          if1_gen(if1, &ast->code, getAST(n->children[i], ctx)->code);
          if1_gen(if1, &ast->code, getAST(n->children[i + 1], ctx)->code);
        }
        for (int i = 0; i + 1 < n->children.n; i += 2) {
          call_method(&ast->code, ast, dict_inst, sym___setitem__, new_sym(ast), 2,
                      getAST(n->children[i], ctx)->rval,
                      getAST(n->children[i + 1], ctx)->rval);
          emit_hash_check(&ast->code, ast, ctx);
        }
      }
      return 0;
    }

    case PY_set: {
      // Two grammar shapes (python.g dictorsetmaker): a flat literal
      // `{e1, e2, ...}` (n children, all element exprs), or a set
      // comprehension `{expr for target in iter}` (2 children: [expr,
      // PY_comp_for]) — build_syms_pyda gave the comprehension form its own
      // scope, matching PY_listcomp; reenter it here the same way
      // PY_listcomp does via reenter_scope_pyda.
      if (!ast->sym) fail("error line %d, 'set' type not found (is __pyc__/08_set.py loaded?)", n->line);
      Sym *set_inst = emit_make_set(ctx, ast, &ast->code, ast->sym);
      ast->rval = set_inst;
      if (n->children.n == 2 && n->children[1]->kind == PY_comp_for) {
        reenter_scope_pyda(n, ctx);
        Vec<PyDAST *> elts;
        elts.add(n->children[0]);
        build_list_comp_pyda(n->children[1], elts, ast, &ast->code, ctx, make_symbol("add"));
        exit_scope(ctx);
      } else {
        for (auto c : n->children.values()) {
          build_if1_pyda(c, ctx);
          if1_gen(if1, &ast->code, getAST(c, ctx)->code);
          call_method(&ast->code, ast, set_inst, make_symbol("add"), new_sym(ast), 1, getAST(c, ctx)->rval);
          emit_hash_check(&ast->code, ast, ctx);
        }
      }
      return 0;
    }

    case PY_genexpr: {
      // python_parse.cc's rewrite_genexprs made this [A, def <genexpr>(.0):
      // ..., <genexpr>(<A>)]: a lazy generator, as CPython's. A is built in
      // the enclosing scope, then the call's placeholder argument takes its
      // value.
      PyDAST *a = n->children[0], *call = n->children[2];
      build_if1_pyda(a, ctx);
      if1_gen(if1, &ast->code, getAST(a, ctx)->code);
      getAST(call->children[1]->children[0]->children[0], ctx)->rval = getAST(a, ctx)->rval;
      reenter_scope_pyda(n, ctx);
      for (int i = 1; i < 3; i++) {
        build_if1_pyda(n->children[i], ctx);
        if1_gen(if1, &ast->code, getAST(n->children[i], ctx)->code);
      }
      ast->rval = getAST(call, ctx)->rval;
      exit_scope(ctx);
      return 0;
    }

    case PY_yield_expr: {
      // issues/014: `yield expr` as an expression (`x = yield foo`). Its
      // value is what the resume delivers: None for next(), v for
      // send(v).
      //
      // issues/172: it is read from the generator's own object (its
      // `sendval`, through the hidden formal `return X` stores into,
      // gen_retcell), which send(v) and next() write before they resume
      // the body. So it is typed per generator: a resume by next() reads
      // None, and send() takes any type. The primitive's own result -- the
      // coroutine's `sent` word -- was the old channel, an int64 that read 0
      // for None (an accommodation, now gone); it is no longer read.
      //
      // A generator with no generator object has no cell. Every def
      // gets a wrapper that makes one (plain, method, capturing, decorated
      // -- issues/181), so this is a backstop for a generator built
      // some other way, which would return the bare coroutine handle.
      Sym *sendcell = ctx.fun()->is_generator ? ctx.gen_retcell.get(ctx.fun()) : nullptr;
      if (!sendcell)
        fail("error line %d, internal: the value of this yield expression has nowhere to come from: the generator "
             "has no generator object (issues/172, 181)",
             ctx.lineno);
      Sym *yval = sym_nil;
      if (n->children.n > 0) {
        build_if1_pyda(n->children[0], ctx);
        PycAST *val_ast = getAST(n->children[0], ctx);
        if1_gen(if1, &ast->code, val_ast->code);
        yval = val_ast->rval;
      }
      gen_yield_store(yval, ast, ctx);
      gen_suspend(yval, ast, ctx);
      Sym *yval_result = new_sym(ast);
      if1_send(if1, &ast->code, 4, 1, sym_operator, sendcell, sym_period, if1_make_symbol(if1, "sendval"), yval_result)
          ->ast = ast;
      ast->rval = yval_result;
      ast->sym = ast->rval;
      return 0;
    }

    case PY_yield_from_expr: {
      // issues/014: `yield from EXPR` delegates to a sub-generator.
      // pyc's iterator model is peek-then-fetch (__pyc_more__/
      // __next__), not exception-based, for ordinary iterables -- this
      // desugaring specifically needs .send(), which only
      // __pyc_generator__ instances (09_generator.py) provide, so
      // delegating to a plain list/range/etc iterable isn't supported
      // (a v1 scope limit, consistent with this issue's other
      // compromises: EXPR must itself be a generator).
      //
      // Desugars (mirrors PEP 380's own reference expansion, minus
      // .throw()/GeneratorExit -- pyc has neither) to:
      //
      //   __yf_sub = EXPR
      //   __yf_val = __yf_sub.__next__()         # may raise StopIteration
      //   [post-call check, as below]
      //   goto Lyield
      // Lloop:
      //   __yf_val = __yf_sub.send(__yf_sent)    # may raise StopIteration
      //   [post-call check, exactly emit_exc_check's own shape --
      //    ANY pending exception jumps to Ldispatch below; __yf_val is
      //    only defined/read on the fallthrough (no-exception) edge]
      // Lyield:
      //   __yf_sent = yield __yf_val
      //   goto Lloop
      // Ldispatch:
      //   __yf_exc = __pyc_exc__
      //   if isinstance(__yf_exc, StopIteration):
      //     __pyc_exc__ = None
      //     result = __yf_exc.value
      //     goto Ldone
      //   else:
      //     goto <outer exception target>        # not ours to handle
      // Ldone:
      //   (this expression's value is `result`)
      //
      // Uses a real ctx.try_stack frame (PycTryFrame{Ldispatch,
      // ctx.fun()}), exactly PY_try_stmt's own mechanism, so the
      // ordinary post-call exception check inserted after the
      // `.send()` call (emit_exc_check, invoked below with no
      // known_callee since this is a dynamic method dispatch) routes
      // here instead of just propagating past this expression.
      build_if1_pyda(n->children[0], ctx);
      PycAST *sub_ast = getAST(n->children[0], ctx);
      if1_gen(if1, &ast->code, sub_ast->code);
      Sym *sub = sub_ast->rval;

      Sym *sendcell = ctx.fun()->is_generator ? ctx.gen_retcell.get(ctx.fun()) : nullptr;
      Sym *sent = new_sym(ast);

      Label *Lloop = if1_alloc_label(if1);
      Label *Lyield = if1_alloc_label(if1);
      Label *Ldispatch = if1_alloc_label(if1);
      Label *Ldone = if1_alloc_label(if1);

      Sym *val = new_sym(ast);
      if (!sendcell)
        fail("error line %d, internal: `yield from` needs a generator object to receive what is sent, and this "
             "generator has none (issues/172, 181)",
             ctx.lineno);
      // issues/172: start the sub-generator with next(), as PEP 380 does,
      // not send(None). A send stores its value in the sub-generator's
      // cell, so send(None) put a None there that the priming resume never
      // delivers (__pyc_resume_none__, python_ifa_main.cc).
      ctx.try_stack.add(PycTryFrame{Ldispatch, ctx.fun()});
      call_method(&ast->code, ast, sub, make_symbol("__next__"), val, 0);
      emit_exc_check(&ast->code, ast, ctx);
      ctx.try_stack.n--;
      if1_goto(if1, &ast->code, Lyield)->ast = ast;

      if1_label(if1, &ast->code, ast, Lloop);
      ctx.try_stack.add(PycTryFrame{Ldispatch, ctx.fun()});
      call_method(&ast->code, ast, sub, make_symbol("send"), val, 1, sent);
      emit_exc_check(&ast->code, ast, ctx);
      ctx.try_stack.n--;
      if1_label(if1, &ast->code, ast, Lyield);
      // issues/226: always true here at run time (next/send returned, so the
      // sub-generator yielded). Where none of its yields is live the field is
      // the constant False, and then neither is this re-yield.
      Sym *sub_yielded = new_sym(ast);
      if1_send(if1, &ast->code, 4, 1, sym_operator, sub, sym_period, if1_make_symbol(if1, "yielded"), sub_yielded)
          ->ast = ast;
      Code *yifc = if1_if_goto(if1, &ast->code, sub_yielded, ast);
      Label *Lreyield = if1_alloc_label(if1);
      if1_if_label_true(if1, yifc, Lreyield, ast);
      if1_if_label_false(if1, yifc, Ldispatch, ast);
      if1_label(if1, &ast->code, ast, Lreyield);

      // Fallthrough: .send() returned normally (no exception pending)
      // -- yield the delegated value out to OUR OWN caller, then feed
      // whatever THEY send back into the sub-generator next iteration.
      // `yield from` re-yields the sub-generator's values, so it stores
      // them exactly like a direct yield.
      gen_yield_store(val, ast, ctx);
      Sym *thrown = nullptr;
      Label *Lthrown = nullptr;
      gen_suspend(val, ast, ctx, &thrown, &Lthrown);
      // issues/172: what our caller sent arrives in our own cell, as for a
      // plain `x = yield v` (PY_yield_expr).
      Sym *new_sent = new_sym(ast);
      if1_send(if1, &ast->code, 4, 1, sym_operator, sendcell, sym_period, if1_make_symbol(if1, "sendval"), new_sent)
          ->ast = ast;
      if1_move(if1, &ast->code, new_sent, sent, ast);
      if1_goto(if1, &ast->code, Lloop)->ast = ast;

      // What is thrown into this generator while it delegates is thrown into
      // the sub-generator, which may yield again, return or raise.
      if (Lthrown) {
        if1_label(if1, &ast->code, ast, Lthrown);
        ctx.try_stack.add(PycTryFrame{Ldispatch, ctx.fun()});
        call_method(&ast->code, ast, sub, make_symbol("__pyc_delegate_throw__"), val, 1, thrown);
        emit_exc_check(&ast->code, ast, ctx);
        ctx.try_stack.n--;
        if1_goto(if1, &ast->code, Lyield)->ast = ast;
      }

      if1_label(if1, &ast->code, ast, Ldispatch);
      Sym *exc = new_sym(ast);
      if1_move(if1, &ast->code, exc_slot(ctx), exc, ast);
      int silvl = 0;
      PycSymbol *si_cls_ps = find_PycSymbol(ctx, cannonicalize_string("StopIteration"), &silvl);
      if (!si_cls_ps || !si_cls_ps->sym)
        fail("error line %d, internal: StopIteration not found (issues/014)", ctx.lineno);
      Sym *is_si = new_sym(ast);
      if1_send(if1, &ast->code, 4, 1, sym_primitive, make_symbol("isinstance"), exc, si_cls_ps->sym, is_si)->ast = ast;
      Code *ifc = if1_if_goto(if1, &ast->code, is_si, ast);
      Label *Lmatch = if1_alloc_label(if1);
      Label *Lpropagate = if1_alloc_label(if1);
      if1_if_label_true(if1, ifc, Lmatch, ast);
      if1_if_label_false(if1, ifc, Lpropagate, ast);

      Sym *result = new_sym(ast);
      if1_label(if1, &ast->code, ast, Lmatch);
      if1_move(if1, &ast->code, sym_nil, exc_slot(ctx), ast);
      // issues/171 #7: the result is the SUB-GENERATOR's return value,
      // asked of the sub-generator itself. Reading `exc.value` went through
      // the global exception slot, where every StopIteration in the program
      // meets -- the library iterators' value-less ones included -- so a
      // generator returning an int met None there and could not be typed.
      Sym *retval = new_sym(ast);
      call_method(&ast->code, ast, sub, make_symbol("__pyc_return_value__"), retval, 0);
      if1_move(if1, &ast->code, retval, result, ast);
      if1_goto(if1, &ast->code, Ldone)->ast = ast;

      if1_label(if1, &ast->code, ast, Lpropagate);
      goto_exc_target(&ast->code, ast, ctx, exc_transfer_target(ctx));

      if1_label(if1, &ast->code, ast, Ldone);
      ast->rval = result;
      ast->sym = ast->rval;
      return 0;
    }

    case PY_subscriptlist: {
      // `t[a, b]` is `t[(a, b)]`: the index is a tuple (sunfish's
      // `self.tp_score[pos, (depth, root)] = Entry(...)`). This node used
      // to build its children and produce no value, so the subscript's
      // index was empty: a store keyed `t[1, 2]` was never found by
      // `t.get((1, 2))`, and sunfish's transposition table read back only
      // None. A slice inside the list (`a[1:2, 3]`, numpy's form) keeps the
      // old path.
      bool has_slice = false;
      for (auto c : n->children.values())
        if (c->kind == PY_slice) has_slice = true;
      if (has_slice) {
        for (auto c : n->children.values()) build_if1_pyda(c, ctx);
        return 0;
      }
      for (auto c : n->children.values()) {
        build_if1_pyda(c, ctx);
        if1_gen(if1, &ast->code, getAST(c, ctx)->code);
      }
      Code *send = if1_send1(if1, &ast->code, ast);
      if1_add_send_arg(if1, send, sym_primitive);
      if1_add_send_arg(if1, send, sym_make);
      if1_add_send_arg(if1, send, unify_seq_enabled() ? sym_list : sym_tuple);
      for (auto c : n->children.values()) if1_add_send_arg(if1, send, getAST(c, ctx)->rval);
      ast->rval = new_sym(ast);
      if1_add_send_result(if1, send, ast->rval);
      return 0;
    }

    case PY_slice:
    case PY_dotted_name:
    case PY_dotted_as_name:
    case PY_import_as_name:
    default:
      for (auto c : n->children.values()) build_if1_pyda(c, ctx);
      return 0;
  }
}

int build_if1_module_pyda(PyDAST *mod, PycCompiler &ctx, Code **code) {
  // Imports splice the imported module's code into &getAST(ctx.node)->code
  // (see build_import_if1), so ctx.node must be restored on the way out:
  // without this, any import AFTER the first one (later statement or same
  // comma-separated statement) captures the previously imported module's
  // dead PycAST stream and its top-level code is silently dropped.
  void *saved_node = ctx.node;
  ctx.node = mod;
  enter_scope(ctx);  // re-enters module scope created during build_syms
  build_if1_statements(mod, ctx, code);
  // issue 011: the module's unhandled-exception block, reached by
  // module-level raises/checks with no enclosing try. Placed after
  // the module's statements behind a skip-goto so normal completion
  // falls through to the next module's code.
  if (ctx.module_unhandled) {
    PycAST *mast = getAST(mod, ctx);
    Label *skip = if1_alloc_label(if1);
    if1_goto(if1, code, skip);
    if1_label(if1, code, mast, ctx.module_unhandled);
    Sym *uh = resolve_global_class("__pyc_unhandled_exception__", ctx);
    Code *send = if1_send1(if1, code, mast);
    if1_add_send_arg(if1, send, uh);
    if1_add_send_result(if1, send, new_sym(mast));
    if1_label(if1, code, mast, skip);
    ctx.module_unhandled = nullptr;
  }
  exit_scope(ctx);
  ctx.node = saved_node;
  return 0;
}
