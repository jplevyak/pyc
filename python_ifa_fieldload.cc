// SPDX-License-Identifier: BSD-3-Clause
// Reuse of a guard's load of a field (pyc issues/226).
//
// Each read of `x.f` is a load of its own, and FA narrows the value a test
// loaded, not the field. So in
//
//     if isinstance(x.f, A):
//         g(x.f.a)
//
// the second `x.f` still held every class the field can, and `.a` read them
// all. ifa/177 has the same problem with module variables and the same
// answer: reuse the guard's load where nothing can have changed the field.
// That is redundant-load elimination, so what the program does is CPython's.
//
// `x.f` (or `x.f.g`), x a plain variable, is unchanged until
//   - x is bound again;
//   - a store or `del` of a field named f (or g), on any object: which
//     object it is on is not known here;
//   - a call, or an operator that may be one, unless every store of f in the
//     whole program is `self.f = ...` in an `__init__` on its own `self`.
//     Such a field is set while its object is made and never again, so no
//     call can change it. pyc has no setattr, `__dict__` or vars() to store
//     a field in another way;
//   - a `yield` or `await` (a constructor may resume in between), or a
//     mention of `__init__` (it may run a second time).
// A property is a call, and its name is never reused.
//
// The names here are field selectors: the comparison over-approximates "may
// store this field", so a coincidence only loses a reuse.

#include "python_ifa_int.h"

namespace {

cchar *canon(cchar *s) { return s ? if1_cannonicalize_string(if1, s) : nullptr; }

cchar *attr_name(PyDAST *n) {
  return n && n->kind == PY_attribute && n->children.n ? canon(n->children[0]->str_val) : nullptr;
}

cchar *first_param(PyDAST *def) {
  PyDAST *params = def->children.n > 1 ? def->children[1] : nullptr;
  PyDAST *list = params && params->children.n ? params->children[0] : nullptr;
  PyDAST *p0 = list && list->kind == PY_varargslist && list->children.n ? list->children[0] : list;
  return p0 && p0->kind == PY_name ? canon(p0->str_val) : nullptr;
}

struct StoreScan {
  PycCompiler &ctx;
  Vec<cchar *> constructor_fields;
  bool reinit = false;  // an `__init__` call that is not a constructor's of its base

  void store(PyDAST *power, cchar *init_self) {
    cchar *f = attr_name(power->children.last());
    if (!f) return;
    PyDAST *o = power->children[0];
    bool own = init_self && power->children.n == 2 && o->kind == PY_name && canon(o->str_val) == init_self;
    (own ? constructor_fields : ctx.stored_fields).set_add((char *)f);
  }

  // `super().__init__(...)`, or `Base.__init__(self, ...)`.
  bool base_init(PyDAST *power, int i, cchar *init_self) {
    if (!init_self || i + 1 >= power->children.n || power->children[i + 1]->kind != PY_call) return false;
    PyDAST *o = power->children[0];
    if (i == 2 && o->kind == PY_name && o->str_val && !strcmp(o->str_val, "super")) return true;
    PyDAST *args = power->children[i + 1]->children.n ? power->children[i + 1]->children[0] : nullptr;
    PyDAST *a0 = args && args->children.n ? args->children[0] : nullptr;
    return a0 && a0->kind == PY_name && canon(a0->str_val) == init_self;
  }

  void scan(PyDAST *n, cchar *init_self) {
    if (!n) return;
    if (n->kind == PY_funcdef || n->kind == PY_async_funcdef || n->kind == PY_lambda) {
      bool init = n->kind == PY_funcdef && n->children.n && n->children[0]->str_val &&
                  !strcmp(n->children[0]->str_val, "__init__") && !init_self;
      init_self = init ? first_param(n) : nullptr;
      // A constructor that binds its `self` again stores on something else.
      if (init_self && rebinds(n->children.last(), init_self)) init_self = nullptr;
    }
    if (n->kind == PY_nonlocal_stmt)
      for (PyDAST *c : n->children) ctx.nonlocal_names.set_add((char *)canon(c->str_val));
    if (n->kind == PY_augassign && n->children.n >= 3 && n->children[0]->kind == PY_power) store(n->children[0], init_self);
    if (n->kind == PY_power) {
      if (n->ctx != PY_LOAD) store(n, init_self);
      for (int i = 1; i < n->children.n; i++)
        if (cchar *f = attr_name(n->children[i]))
          if (!strcmp(f, "__init__") && !base_init(n, i, init_self)) reinit = true;
    }
    for (PyDAST *c : n->children) scan(c, init_self);
  }

  static bool rebinds(PyDAST *n, cchar *name) {
    if (!n) return false;
    if (n->kind == PY_name && n->ctx != PY_LOAD && canon(n->str_val) == name) return true;
    for (PyDAST *c : n->children)
      if (rebinds(c, name)) return true;
    return false;
  }
};

// Walks code in evaluation order from a load of a path, and gives the reads
// of the same path the loaded value while nothing can have changed it.
struct Reuse {
  PycCompiler &ctx;
  Sym *var;
  cchar *name;
  Vec<cchar *> path;
  Sym *value;
  bool constructed_only;     // no call can store any field of `path`
  PyDAST *start = nullptr;   // nothing counts until this node
  bool give = false;         // record the reads
  bool changed = false;

  Reuse(PycCompiler &c, PyDAST *load) : ctx(c) {
    PycAST *a = getAST(load->children[0], ctx);
    var = a->sym;
    name = canon(load->children[0]->str_val);
    value = getAST(load, ctx)->rval;
    constructed_only = true;
    for (int i = 1; i < load->children.n; i++) {
      path.add(attr_name(load->children[i]));
      if (ctx.stored_fields.set_in((char *)path.last())) constructed_only = false;
    }
  }

  void change() { if (!start) changed = true; }
  void call() { if (!constructed_only) change(); }

  void children(PyDAST *n, int from = 0) {
    for (int i = from; i < n->children.n; i++) visit(n->children[i]);
  }

  bool is_isinstance(PyDAST *n) {
    if (n->kind != PY_power || n->children.n != 2 || n->children[1]->kind != PY_call) return false;
    PyDAST *f = n->children[0];
    if (f->kind != PY_name || !f->str_val || strcmp(f->str_val, "isinstance")) return false;
    PycSymbol *s = make_PycSymbol(ctx, "isinstance", PYC_USE);
    return s && getAST(f, ctx)->sym == s->sym;
  }

  // Its truth is a bool the test itself made: no `__bool__` runs.
  bool plain_test(PyDAST *n) {
    if (n->kind == PY_bool_and || n->kind == PY_bool_or || n->kind == PY_bool_not) {
      for (PyDAST *c : n->children) if (!plain_test(c)) return false;
      return true;
    }
    return n->kind == PY_compare ? identity(n) : is_isinstance(n);
  }
  static bool identity(PyDAST *n) {
    for (int i = 1; i < n->children.n; i += 2)
      if (n->children[i]->op != PY_CMP_IS && n->children[i]->op != PY_CMP_IS_NOT) return false;
    return true;
  }
  void test(PyDAST *n) {
    visit(n);
    if (!plain_test(n)) call();
  }

  void power(PyDAST *n) {
    PyDAST *o = n->children[0];
    if (n == start) {
      start = nullptr;
      return;
    }
    int last = n->children.n - 1;
    bool store = n->ctx != PY_LOAD;
    if (give && !changed && !start && o->kind == PY_name && o->ctx == PY_LOAD && getAST(o, ctx)->sym == var &&
        path.n <= (store ? last - 1 : last)) {
      bool same = true;
      for (int i = 0; i < path.n; i++)
        if (attr_name(n->children[i + 1]) != path[i]) same = false;
      if (same) {
        FieldLoad *was = ctx.field_loads.get(n);
        if (!was || was->steps <= path.n) {
          FieldLoad *f = new FieldLoad;
          f->value = value;
          f->steps = path.n;
          ctx.field_loads.put(n, f);
        }
      }
    }
    visit(o);
    for (int i = 1; i <= last; i++) {
      PyDAST *t = n->children[i];
      if (cchar *f = attr_name(t)) {
        if (!strcmp(f, "__init__")) change();
        if (pyc_is_property_name(f)) call();
        if (store && i == last && path.in(f)) change();
      } else {
        children(t);
        if (!(i == 1 && is_isinstance(n))) call();
      }
    }
  }

  void visit(PyDAST *n) {
    if (!n || changed) return;
    switch (n->kind) {
      case PY_name:
        if (n->str_val && canon(n->str_val) == name && (n->ctx != PY_LOAD || getAST(n, ctx)->sym != var)) change();
        return;
      case PY_number:
      case PY_string:
      case PY_pass_stmt:
      case PY_break_stmt:
      case PY_continue_stmt:
      case PY_cmp_op:
        return;
      case PY_yield_expr:
      case PY_yield_stmt:
      case PY_yield_from_expr:
      case PY_await_expr:
      case PY_async_for_stmt:
      case PY_async_with_stmt:
        change();
        return;
      case PY_funcdef:  // defined here, run by a call; no `nonlocal` binds the variable (add)
      case PY_async_funcdef:
        if (n->children.n && n->children[0]->str_val && canon(n->children[0]->str_val) == name) change();
        call();
        return;
      case PY_power:
        power(n);
        return;
      case PY_suite:
      case PY_else_clause:
      case PY_expr_stmt:
      case PY_return_stmt:
      case PY_arglist:
      case PY_star_arg:
      case PY_tuple:
      case PY_list:
      case PY_testlist:
      case PY_exprlist:
        children(n);
        return;
      case PY_keyword_arg:
        children(n, 1);
        return;
      case PY_bool_and:
      case PY_bool_or:
      case PY_bool_not:
        for (PyDAST *c : n->children) test(c);
        return;
      case PY_compare:
        children(n);
        if (!identity(n)) call();
        return;
      case PY_if_stmt:
      case PY_elif_clause:
      case PY_assert_stmt:
        test(n->children[0]);
        children(n, 1);
        return;
      case PY_ternary:
        test(n->children[1]);
        visit(n->children[0]);
        visit(n->children[2]);
        return;
      case PY_binop:
      case PY_unaryop:
        children(n);
        call();
        return;
      case PY_assign:
        visit(n->children.last());
        for (int i = 0; i < n->children.n - 1; i++) visit(n->children[i]);
        return;
      default:
        rest(n);
        return;
    }
  }

  // Anything else, loops included: a change anywhere in it can come before
  // any read in it.
  void rest(PyDAST *n) {
    if (start) {  // the load is somewhere inside
      children(n);
      change();
      return;
    }
    bool g = give;
    give = false;
    children(n);
    call();
    give = g && n->kind != PY_lambda && n->kind != PY_classdef && n->kind != PY_listcomp && n->kind != PY_genexpr &&
           n->kind != PY_dict && n->kind != PY_set;  // a scope of its own, or a comprehension that may be one
    if (give && !changed) children(n);
    give = g;
  }
};

// The field loads that have run whenever `n` came out as `sense`.
void loads_of(PyDAST *n, bool sense, PycCompiler &ctx, Vec<PyDAST *> &out) {
  if (!n) return;
  switch (n->kind) {
    case PY_bool_not:
      loads_of(n->children[0], !sense, ctx, out);
      return;
    case PY_bool_and:
    case PY_bool_or: {
      bool all = sense == (n->kind == PY_bool_and);
      for (int i = 0; i < (all ? n->children.n : 1); i++) loads_of(n->children[i], sense, ctx, out);
      return;
    }
    case PY_compare:
      for (int i = 0; i < n->children.n && i < 3; i += 2) loads_of(n->children[i], true, ctx, out);
      return;
    case PY_call:
    case PY_arglist:
      for (PyDAST *c : n->children) loads_of(c, true, ctx, out);
      return;
    case PY_power: {
      PyDAST *o = n->children[0];
      bool path = n->ctx == PY_LOAD && n->children.n > 1 && o->kind == PY_name && o->ctx == PY_LOAD;
      for (int i = 1; i < n->children.n && path; i++) {
        cchar *f = attr_name(n->children[i]);
        if (!f || !strncmp(f, "__", 2) || pyc_is_property_name(f)) path = false;
      }
      if (!path) {
        for (PyDAST *c : n->children) loads_of(c, true, ctx, out);
        return;
      }
      Sym *v = getAST(o, ctx)->sym;
      if (!v || v->is_module || v->is_fun || v->type_kind || v->is_builtin || v->is_external) return;
      if (ctx.nonlocal_names.set_in((char *)canon(o->str_val)) || ctx.globals_declared_in_functions.set_in(v)) return;
      Sym *in = ctx.scope_stack.last()->in;
      if (in && in->type_kind == Type_RECORD) return;  // a class body
      if (getAST(n, ctx)->rval) out.add(n);
      return;
    }
    default:
      return;  // it may not evaluate every operand
  }
}

bool leaves(PyDAST *n) {
  if (!n) return false;
  if (n->kind == PY_suite) return n->children.n && leaves(n->children.last());
  return n->kind == PY_return_stmt || n->kind == PY_raise_stmt || n->kind == PY_break_stmt ||
         n->kind == PY_continue_stmt;
}

}  // namespace

void compute_stored_fields(Vec<PycModule *> &mods, PycCompiler &ctx) {
  StoreScan s{ctx};
  for (PycModule *m : mods) if (m) s.scan(m->pymod, nullptr);
  if (s.reinit)
    for (cchar *f : s.constructor_fields) if (f) ctx.stored_fields.set_add((char *)f);
  ctx.field_reuse = true;
}

void pyc_reuse_field_loads(PyDAST *test, bool sense, Vec<PyDAST *> &region, bool operands, PycCompiler &ctx) {
  static int enabled = -1;
  if (enabled < 0) { const char *v = getenv("PYC_FIELDREUSE"); enabled = v ? atoi(v) : 1; }
  if (!enabled || !ctx.field_reuse) return;
  Vec<PyDAST *> loads;
  loads_of(test, sense, ctx, loads);
  for (PyDAST *load : loads) {
    Reuse r(ctx, load);
    r.start = load;
    r.visit(test);  // what the test itself does after the load
    if (r.start || r.changed) continue;
    r.give = true;
    for (PyDAST *n : region) operands ? r.test(n) : r.visit(n);
  }
}

void pyc_reuse_field_loads_after(PyDAST *suite, int i, PycCompiler &ctx) {
  if (!ctx.field_reuse || i + 1 >= suite->children.n) return;
  PyDAST *n = suite->children[i];
  bool sense;
  if (n->kind == PY_assert_stmt)
    sense = true;
  else if (n->kind == PY_if_stmt && n->children.n == 2 && leaves(n->children[1]))
    sense = false;
  else
    return;
  Vec<PyDAST *> region;
  for (int j = i + 1; j < suite->children.n; j++) region.add(suite->children[j]);
  pyc_reuse_field_loads(n->children[0], sense, region, false, ctx);
}
