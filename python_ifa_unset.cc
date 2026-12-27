// SPDX-License-Identifier: BSD-3-Clause
// issues/219: which fields of a user class are set when its construction
// returns.
//
// CPython raises AttributeError reading an attribute an instance does not
// have. pyc gives every instance every field its class ever writes, so a
// field read before it is assigned used to read a zero. The fields that
// cannot be read unset need no run-time state; this pass finds them.
//
// A field is SET AT CONSTRUCTION when it is a class attribute (the class
// body, or a base's, puts it in the prototype every instance is cloned
// from), or when the __init__ that runs assigns it on every path before
// `self` escapes. Escaping is anything that lets code this pass does not
// follow see the object: `self` passed, stored or returned, a bound method
// taken, a base __init__ or method this pass cannot read. A method called
// on `self` with arguments that do not mention it is followed into its
// body, and so is a base `__init__` / `super().__init__`.
//
// The method a call on `self` reaches is the one CPython's attribute
// lookup finds: the first class in the C3 MRO of the class being
// constructed that defines the name. That is the language's own lookup on
// a receiver whose exact class is known (it is being constructed), not an
// inference from a name. A name that is also a field the class writes is
// not followed (an instance attribute would shadow the method).
//
// The result goes on the prototype Sym (construction_set_fields), where
// the analysis (fa_prims.cc, P_prim_period) asks it per receiver class,
// and codegen asks it per field. Every other field of the class may be
// read unset; such a read is lowered with a raiser (prim_period_checked).
// Measured on the corpus by issues/219-measure-unset-fields.py, which
// this follows.

#include "python_ifa_int.h"

#include <vector>

namespace {

struct DAState {
  Vec<cchar *> a;  // fields assigned on every path to here
  bool dead = false;
  DAState() {}
  DAState(const DAState &o) : a(o.a), dead(o.dead) {}
  DAState &operator=(const DAState &o) {
    if (this != &o) a.copy(o.a), dead = o.dead;
    return *this;
  }
};

static bool set_has(Vec<cchar *> &s, cchar *x) { return s.set_in((char *)x) != nullptr; }

static void intersect_into(Vec<cchar *> &into, Vec<cchar *> &with) {
  Vec<cchar *> r;
  for (cchar *x : into)
    if (x && set_has(with, x)) r.set_add((char *)x);
  into.move(r);
}

static DAState join(const DAState &x, const DAState &y) {
  if (x.dead) return y;
  if (y.dead) return x;
  DAState r = x;
  intersect_into(r.a, (Vec<cchar *> &)y.a);
  return r;
}

static cchar *canon(cchar *s) { return s ? if1_cannonicalize_string(if1, s) : nullptr; }

struct ClassInfo {
  Sym *cls;
  PyDAST *cdef;
  Vec<cchar *> members;       // names the class body defines (methods, data)
  Vec<cchar *> methods;       // of those, plain `def`s
  Map<cchar *, PyDAST *> defs;  // method name -> funcdef (undecorated only)
  Vec<cchar *> self_stores;   // `self.X = ...` targets in its methods
  Vec<cchar *> values;        // of the members, those the body last binds by assignment
};

struct Analysis {
  PycCompiler &ctx;
  Map<Sym *, ClassInfo *> info;
  ClassInfo *target = nullptr;  // the class being constructed
  Vec<Sym *> mro;               // its MRO
  Vec<cchar *> observed;        // intersection of A at every escape / exit
  bool any_observed = false;
  Vec<cchar *> read_unset;      // fields read where they may be unset
  Vec<PyDAST *> following;      // the bodies being followed (no recursion)
  Vec<cchar *> stored;          // names some code stores on something other than `self`
  Vec<cchar *> data_fields;     // fields the target's MRO writes on self

  explicit Analysis(PycCompiler &c) : ctx(c) {}

  void observe(DAState &st) {
    if (st.dead) return;
    if (!any_observed) {
      observed.copy(st.a);
      any_observed = true;
    } else
      intersect_into(observed, st.a);
    st.dead = true;  // nothing after an escape is credited
  }

  // One frame of a followed body: its self name and the class that
  // defines it (for super()).
  struct Frame {
    cchar *self;
    Sym *defining;
    std::vector<DAState> *returns;
  };

  bool is_self(PyDAST *n, Frame &fr) {
    return n && n->kind == PY_name && n->str_val && fr.self && !strcmp(n->str_val, fr.self);
  }

  static cchar *attr_name(PyDAST *n) {
    if (!n || n->kind != PY_attribute || !n->children.n || !n->children[0]->str_val) return nullptr;
    return canon(n->children[0]->str_val);
  }

  // The method `name` resolves to on the class being constructed, and the
  // class defining it. Null: not a plain method this pass can read.
  PyDAST *lookup_method(cchar *name, Sym **defining, int start = 0) {
    for (int i = start; i < mro.n; i++) {
      ClassInfo *ci = info.get(mro[i]);
      if (!ci) {
        // A library class: anything it defines is opaque, and `object`
        // defines nothing that matters here but __init__ (handled by the
        // caller).
        Sym *k = mro[i];
        for (Sym *m : k->has)
          if (m && m->name && canon(m->name) == name) return nullptr;
        continue;
      }
      if (set_has(ci->members, name)) {
        if (defining) *defining = mro[i];
        return ci->defs.get(name);
      }
    }
    return nullptr;
  }

  bool is_class_member(cchar *name) {
    for (Sym *k : mro) {
      ClassInfo *ci = info.get(k);
      if (ci ? set_has(ci->members, name) : false) return true;
      if (!ci)
        for (Sym *m : k->has)
          if (m && m->name && canon(m->name) == name) return true;
    }
    return false;
  }

  bool is_method(cchar *name) {
    for (Sym *k : mro) {
      ClassInfo *ci = info.get(k);
      if (ci) {
        if (set_has(ci->members, name)) return set_has(ci->methods, name);
        continue;
      }
      for (Sym *m : k->has)
        if (m && m->name && canon(m->name) == name) return m->alias && m->alias->is_fun;
    }
    return false;
  }

  static bool has_yield(PyDAST *n) {
    if (!n) return false;
    if (n->kind == PY_yield_stmt || n->kind == PY_yield_expr || n->kind == PY_yield_from_expr) return true;
    if (n->kind == PY_funcdef || n->kind == PY_lambda || n->kind == PY_classdef) return false;
    for (PyDAST *c : n->children) if (has_yield(c)) return true;
    return false;
  }

  bool mentions_self(PyDAST *n, Frame &fr) {
    if (!n) return false;
    if (is_self(n, fr)) return true;
    for (PyDAST *c : n->children) if (mentions_self(c, fr)) return true;
    return false;
  }

  // Follow `def` body `fd` with `self` bound to the instance.
  DAState follow(PyDAST *fd, Sym *defining, DAState st) {
    if (!fd || following.in(fd) || following.n >= 8 || has_yield(fd)) {
      observe(st);
      return st;
    }
    PyDAST *params = fd->children.n > 1 ? fd->children[1] : nullptr;
    PyDAST *vl = params && params->children.n ? params->children[0] : nullptr;
    PyDAST *p0 = vl && vl->children.n ? vl->children[0] : nullptr;
    if (!p0 || p0->kind != PY_name || !p0->str_val) {
      observe(st);
      return st;
    }
    following.add(fd);
    std::vector<DAState> returns;
    Frame fr{p0->str_val, defining, &returns};
    DAState end = exec(fd->children.last(), st, fr);
    for (DAState &r : returns) end = join(end, r);
    following.pop();
    return end;
  }

  // `self.m(args)`, `B.__init__(self, args)`, `super().__init__(args)`:
  // the call is followed. True if `n` was one of those (state updated).
  bool call(PyDAST *n, DAState &st, Frame &fr) {
    if (!n || n->kind != PY_power) return false;
    auto args_of = [](PyDAST *c) -> PyDAST * { return c && c->kind == PY_call && c->children.n ? c->children[0] : nullptr; };
    auto eval_args = [&](PyDAST *al, int skip) {
      if (!al) return true;
      for (int i = skip; i < al->children.n && !st.dead; i++) {
        PyDAST *a = al->children[i];
        if (a->kind == PY_keyword_arg && a->children.n == 2) a = a->children[1];
        if (a->kind == PY_star_arg || a->kind == PY_dstar_arg) {
          eval(a, st, fr);
          continue;
        }
        eval(a, st, fr);
      }
      return !st.dead;
    };
    // self.m(args)
    if (n->children.n == 3 && is_self(n->children[0], fr) && n->children[1]->kind == PY_attribute &&
        n->children[2]->kind == PY_call) {
      cchar *m = attr_name(n->children[1]);
      if (!m || set_has(data_fields, m)) return false;
      Sym *def = nullptr;
      PyDAST *fd = lookup_method(m, &def);
      if (!fd) return false;
      PyDAST *al = args_of(n->children[2]);
      if (al && al->kind != PY_arglist) {  // a single argument
        eval(al, st, fr);
      } else if (!eval_args(al, 0))
        return true;
      if (st.dead) return true;
      st = follow(fd, def, st);
      return true;
    }
    // B.__init__(self, args) with B a class of the MRO
    if (n->children.n == 3 && n->children[0]->kind == PY_name && n->children[1]->kind == PY_attribute &&
        n->children[2]->kind == PY_call && attr_name(n->children[1]) == canon("__init__")) {
      PycAST *ba = getAST(n->children[0], ctx);
      Sym *b = ba ? ba->sym : nullptr;
      int bi = b ? mro.index(b) : -1;
      if (bi < 0) return false;
      PyDAST *al = args_of(n->children[2]);
      PyDAST *first = al ? (al->kind == PY_arglist ? (al->children.n ? al->children[0] : nullptr) : al) : nullptr;
      if (!is_self(first, fr)) return false;
      if (al->kind == PY_arglist && !eval_args(al, 1)) return true;
      return init_from(bi, st, fr), true;
    }
    // super().__init__(args) / super(C, self).__init__(args)
    if (n->children.n == 4 && n->children[0]->kind == PY_name && n->children[0]->str_val &&
        !strcmp(n->children[0]->str_val, "super") && n->children[1]->kind == PY_call &&
        n->children[2]->kind == PY_attribute && attr_name(n->children[2]) == canon("__init__") &&
        n->children[3]->kind == PY_call) {
      PyDAST *sa = args_of(n->children[1]);
      if (sa) {  // super(C, self): C must be the defining class
        if (sa->kind != PY_arglist || sa->children.n != 2 || !is_self(sa->children[1], fr)) return false;
        PycAST *ca = getAST(sa->children[0], ctx);
        if (!ca || ca->sym != fr.defining) return false;
      }
      int di = mro.index(fr.defining);
      if (di < 0) return false;
      PyDAST *al = args_of(n->children[3]);
      if (al) {
        if (al->kind != PY_arglist) eval(al, st, fr);
        else if (!eval_args(al, 0)) return true;
      }
      if (st.dead) return true;
      init_from(di + 1, st, fr);
      return true;
    }
    return false;
  }

  // Run the __init__ that the MRO from index `i` resolves.
  void init_from(int i, DAState &st, Frame &) {
    static cchar *init = canon("__init__");
    for (; i < mro.n; i++) {
      Sym *k = mro[i];
      if (k == sym_object) return;  // object.__init__ does nothing
      ClassInfo *ci = info.get(k);
      if (!ci) {
        observe(st);  // a library class's __init__: not read here
        return;
      }
      if (set_has(ci->members, init)) {
        PyDAST *fd = ci->defs.get(init);
        if (!fd) {
          observe(st);
          return;
        }
        st = follow(fd, k, st);
        return;
      }
    }
  }

  // Evaluate expression `n`: reads of fields, calls followed, escapes.
  void eval(PyDAST *n, DAState &st, Frame &fr) {
    if (!n || st.dead) return;
    if (is_self(n, fr)) {  // a bare `self`: it escapes
      observe(st);
      return;
    }
    switch (n->kind) {
      case PY_lambda:
      case PY_genexpr:
      case PY_funcdef:
      case PY_classdef:
        if (mentions_self(n, fr)) observe(st);
        return;
      case PY_power:
        if (call(n, st, fr)) return;
        if (n->children.n >= 2 && is_self(n->children[0], fr)) {
          cchar *x = attr_name(n->children[1]);
          if (!x) {  // self[i], self(...)
            observe(st);
            return;
          }
          if (is_method(x)) {  // a bound method or property: it escapes
            observe(st);
            return;
          }
          if (!set_has(st.a, x) && !is_class_member(x)) read_unset.set_add((char *)x);
          for (int i = 2; i < n->children.n && !st.dead; i++) eval(n->children[i], st, fr);
          return;
        }
        break;
      default:
        break;
    }
    for (PyDAST *c : n->children) {
      if (st.dead) return;
      eval(c, st, fr);
    }
  }

  void assign_target(PyDAST *t, DAState &st, Frame &fr) {
    if (!t || st.dead) return;
    if (t->kind == PY_tuple || t->kind == PY_testlist || t->kind == PY_exprlist || t->kind == PY_list) {
      for (PyDAST *c : t->children) assign_target(c, st, fr);
      return;
    }
    if (t->kind == PY_power && t->children.n == 2 && is_self(t->children[0], fr)) {
      if (cchar *x = attr_name(t->children[1])) {
        st.a.set_add((char *)x);
        return;
      }
    }
    if (is_self(t, fr)) {  // `self = ...` rebinds it
      observe(st);
      return;
    }
    if (t->kind == PY_name) return;
    eval(t, st, fr);  // `self.a.b = v`, `x[self.i] = v`: reads
  }

  DAState exec_suite(PyDAST *s, DAState st, Frame &fr) {
    if (!s) return st;
    if (s->kind != PY_suite) return exec(s, st, fr);
    for (PyDAST *c : s->children) {
      if (st.dead) break;
      st = exec(c, st, fr);
    }
    return st;
  }

  DAState exec(PyDAST *n, DAState st, Frame &fr) {
    if (!n || st.dead) return st;
    switch (n->kind) {
      case PY_suite:
        return exec_suite(n, st, fr);
      case PY_pass_stmt:
      case PY_global_stmt:
      case PY_nonlocal_stmt:
      case PY_import_name:
      case PY_import_from:
        return st;
      case PY_expr_stmt:
        for (PyDAST *c : n->children) eval(c, st, fr);
        return st;
      case PY_assign: {
        if (n->children.n < 2) return st;
        eval(n->children.last(), st, fr);
        for (int i = 0; i < n->children.n - 1; i++) assign_target(n->children[i], st, fr);
        return st;
      }
      case PY_annassign: {
        if (n->children.n < 3) return st;  // a bare annotation assigns nothing
        eval(n->children.last(), st, fr);
        assign_target(n->children[0], st, fr);
        return st;
      }
      case PY_augassign: {
        if (n->children.n < 2) return st;
        eval(n->children.last(), st, fr);
        eval(n->children[0], st, fr);  // reads the target first
        assign_target(n->children[0], st, fr);
        return st;
      }
      case PY_assert_stmt:
        for (PyDAST *c : n->children) eval(c, st, fr);
        return st;
      case PY_if_stmt: {
        eval(n->children[0], st, fr);
        DAState out = exec(n->children.n > 1 ? n->children[1] : nullptr, st, fr);
        bool has_else = false;
        for (int i = 2; i < n->children.n; i++) {
          PyDAST *c = n->children[i];
          if (c->kind == PY_elif_clause && c->children.n >= 2) {
            eval(c->children[0], st, fr);
            DAState b = exec(c->children[1], st, fr);
            out = join(out, b);
          } else if (c->kind == PY_else_clause && c->children.n) {
            DAState b = exec(c->children[0], st, fr);
            out = join(out, b);
            has_else = true;
          }
        }
        if (!has_else) out = join(out, st);
        return out;
      }
      case PY_while_stmt:
      case PY_for_stmt: {
        // The body may run no times: what it assigns is not credited after
        // the loop. Its reads and escapes count, on its first iteration
        // (the least assigned).
        bool is_for = n->kind == PY_for_stmt;
        if (is_for) eval(n->children.n > 1 ? n->children[1] : nullptr, st, fr);
        else eval(n->children[0], st, fr);
        if (st.dead) return st;
        DAState body = st;
        if (is_for) assign_target(n->children[0], body, fr);
        exec(n->children.n > (is_for ? 2 : 1) ? n->children[is_for ? 2 : 1] : nullptr, body, fr);
        PyDAST *els = n->children.last();
        if (els && els->kind == PY_else_clause && els->children.n) {
          DAState e = exec(els->children[0], st, fr);
          return join(st, e);
        }
        return st;
      }
      case PY_break_stmt:
      case PY_continue_stmt:
        st.dead = true;  // the body's effects are not credited anyway
        return st;
      case PY_return_stmt:
        for (PyDAST *c : n->children) eval(c, st, fr);
        if (!st.dead) fr.returns->push_back(st);
        st.dead = true;
        return st;
      case PY_raise_stmt:
        // The object is discarded: the exception leaves the constructor.
        for (PyDAST *c : n->children) eval(c, st, fr);
        st.dead = true;
        return st;
      default:
        // try, with, match, del, nested definitions: not modelled. Anything
        // after them is not credited.
        observe(st);
        return st;
    }
  }

  void collect_class(PyDAST *cdef) {
    PycAST *ca = getAST(cdef, ctx);
    Sym *cls = ca ? ca->sym : nullptr;
    if (!cls || cls->type_kind != Type_RECORD || cls == sym_object || cls->is_vector || !cls->self) return;
    ClassInfo *ci = new ClassInfo{cls, cdef, {}, {}, {}, {}, {}};
    PyDAST *body = cdef->children.last();
    Vec<PyDAST *> stmts;
    if (body->kind == PY_suite)
      for (PyDAST *c : body->children) stmts.add(c);
    else
      stmts.add(body);
    Map<cchar *, int> by_assignment;
    for (PyDAST *c : stmts) {
      PyDAST *d = c->kind == PY_decorated ? c->children.last() : c;
      if ((d->kind == PY_funcdef || d->kind == PY_async_funcdef || d->kind == PY_classdef) && d->children.n &&
          d->children[0]->str_val) {
        // issues/261: a static method is a value too, a plain function.
        Sym *fn = d->kind == PY_funcdef ? getAST(d, ctx)->sym : nullptr;
        by_assignment.put(canon(d->children[0]->str_val), fn && fn->is_static_method);
        if1_make_symbol(if1, canon(d->children[0]->str_val));
      }
      if (d->kind == PY_assign || (d->kind == PY_annassign && d->children.n == 3)) {
        Vec<cchar *> names;
        for (int i = 0; i < (d->kind == PY_assign ? d->children.n - 1 : 1); i++) collect_names(d->children[i], names);
        for (cchar *x : names)
          if (x) {
            by_assignment.put(x, 1);
            if1_make_symbol(if1, x);  // here, in source order: the sets below are in address order
          }
      }
      if ((d->kind == PY_funcdef || d->kind == PY_async_funcdef) && d->children.n && d->children[0]->str_val) {
        cchar *nm = canon(d->children[0]->str_val);
        ci->members.set_add((char *)nm);
        if (c->kind != PY_decorated) {
          ci->methods.set_add((char *)nm);
          if (d->kind == PY_funcdef) ci->defs.put(nm, d);
        }
        PyDAST *params = d->children.n > 1 ? d->children[1] : nullptr;
        PyDAST *vl = params && params->children.n ? params->children[0] : nullptr;
        PyDAST *p0 = vl && vl->children.n ? vl->children[0] : nullptr;
        if (p0 && p0->kind == PY_name && p0->str_val) collect_stores(d->children.last(), p0->str_val, ci->self_stores);
      } else if (d->kind == PY_classdef && d->children.n && d->children[0]->str_val) {
        ci->members.set_add((char *)canon(d->children[0]->str_val));
      } else if (d->kind == PY_assign || d->kind == PY_annassign) {
        int nt = d->kind == PY_assign ? d->children.n - 1 : 1;
        for (int i = 0; i < nt; i++) collect_names(d->children[i], ci->members);
      }
    }
    for (auto &e : by_assignment) if (e.key && e.value) ci->values.set_add((char *)e.key);
    // A class body can bind a name in other ways (a loop, an import):
    // those are class attributes too, and the prototype holds them.
    for (Sym *m : cls->has)
      if (m && m->name) ci->members.set_add((char *)canon(m->name));
    info.put(cls, ci);
  }

  static void collect_names(PyDAST *t, Vec<cchar *> &out) {
    if (!t) return;
    if (t->kind == PY_name && t->str_val) out.set_add((char *)canon(t->str_val));
    if (t->kind == PY_tuple || t->kind == PY_testlist || t->kind == PY_exprlist || t->kind == PY_list)
      for (PyDAST *c : t->children) collect_names(c, out);
  }

  static void collect_stores(PyDAST *n, cchar *self, Vec<cchar *> &out) {
    if (!n) return;
    if (n->kind == PY_power && n->children.n == 2 && n->ctx == PY_STORE && n->children[0]->kind == PY_name &&
        n->children[0]->str_val && !strcmp(n->children[0]->str_val, self))
      if (cchar *x = attr_name(n->children[1])) out.set_add((char *)x);
    for (PyDAST *c : n->children) collect_stores(c, self, out);
  }

  void find_classes(PyDAST *n) {
    if (!n) return;
    if (n->kind == PY_classdef) collect_class(n);
    for (PyDAST *c : n->children) find_classes(c);
  }

  // The fields of `ci`'s instances set when construction returns.
  void analyze(ClassInfo *ci) {
    target = ci;
    mro.clear();
    c3_mro(ci->cls, mro);
    if (!mro.n) mro.add(ci->cls);
    data_fields.clear();
    for (Sym *k : mro)
      if (ClassInfo *ki = info.get(k))
        for (cchar *x : ki->self_stores) if (x) data_fields.set_add((char *)x);
    observed.clear();
    any_observed = false;
    read_unset.clear();
    following.clear();
    std::vector<DAState> returns;
    Frame fr{nullptr, nullptr, &returns};
    DAState st;
    init_from(0, st, fr);
    observe(st);  // construction returns the object
    Sym *proto = ci->cls->self;
    proto->construction_set_fields.clear();
    proto->class_attrs.clear();
    for (Sym *k : mro) {  // class attributes: the prototype holds them
      if (ClassInfo *ki = info.get(k)) {
        for (cchar *x : ki->members) if (x) proto->class_attrs.set_add((char *)x);
      } else
        for (Sym *m : k->has)
          if (m && m->name) proto->class_attrs.set_add((char *)canon(m->name));
    }
    // issues/250: the first class of the MRO that defines the name decides.
    proto->value_attrs.clear();
    proto->bound_value_attrs.clear();
    for (cchar *x : proto->class_attrs) {
      if (!x) continue;
      for (Sym *k : mro) {
        ClassInfo *ki = info.get(k);
        bool defines = ki && set_has(ki->members, x);
        if (!ki)
          for (Sym *m : k->has)
            if (m && m->name && canon(m->name) == x) defines = true;
        if (!defines) continue;
        if (ki && set_has(ki->values, x)) {
          proto->value_attrs.set_add((char *)x);
          if1_make_symbol(if1, x)->is_class_value_name = 1;
          if (!set_has(stored, x) && !set_has(data_fields, x)) proto->bound_value_attrs.set_add((char *)x);
        }
        break;
      }
    }
    for (cchar *x : proto->class_attrs) if (x) proto->construction_set_fields.set_add((char *)x);
    if (any_observed)
      for (cchar *x : observed)
        if (x && !set_has(read_unset, x)) proto->construction_set_fields.set_add((char *)x);
    proto->unset_analyzed = 1;
    if (getenv("PYC_DBG_UNSET")) {
      fprintf(stderr, "unset: class %s set at construction:", ci->cls->name ? ci->cls->name : "?");
      for (cchar *x : observed) if (x && !set_has(read_unset, x)) fprintf(stderr, " %s", x);
      fprintf(stderr, " | may be unset:");
      for (cchar *x : data_fields)
        if (x && !set_has(proto->construction_set_fields, x)) fprintf(stderr, " %s", x);
      fprintf(stderr, "\n");
    }
  }
};

// Attribute names a read must check: a field some user class's methods
// write on `self` that the class does not set at construction, or any
// attribute stored through something other than `self` (it may be any
// class's field, set after construction).
Vec<cchar *> unset_check_names;

static void collect_external_stores(PyDAST *n, Vec<cchar *> &out, cchar *self) {
  if (!n) return;
  if (n->kind == PY_funcdef || n->kind == PY_async_funcdef) {
    PyDAST *params = n->children.n > 1 ? n->children[1] : nullptr;
    PyDAST *vl = params && params->children.n ? params->children[0] : nullptr;
    PyDAST *p0 = vl && vl->children.n ? vl->children[0] : nullptr;
    self = p0 && p0->kind == PY_name ? p0->str_val : nullptr;
  }
  if (n->kind == PY_power && n->ctx == PY_STORE && n->children.n >= 2 &&
      n->children.last()->kind == PY_attribute) {
    bool via_self = n->children.n == 2 && n->children[0]->kind == PY_name && self && n->children[0]->str_val &&
                    !strcmp(n->children[0]->str_val, self);
    if (!via_self)
      if (cchar *x = Analysis::attr_name(n->children.last())) out.set_add((char *)x);
  }
  for (PyDAST *c : n->children) collect_external_stores(c, out, self);
}

}  // namespace

bool pyc_unset_check_name(cchar *name) {
  return name && unset_check_names.set_in((char *)if1_cannonicalize_string(if1, name));
}

// issues/262: does user code catch exceptions, or run code when one passes?
bool pyc_program_catches = false;

static bool catches(PyDAST *n) {
  if (!n) return false;
  if (n->kind == PY_except_clause || n->kind == PY_except_handler || n->kind == PY_finally_clause ||
      n->kind == PY_with_stmt)
    return true;
  for (PyDAST *c : n->children) if (catches(c)) return true;
  return false;
}

// issues/267: does user code define the methods that make an object's text,
// and `__format__` among them? Then making one may run user code, which may
// raise.
bool pyc_user_text_methods = false, pyc_user_format_method = false;
// issues/272: the same for the methods a truth test (`if x:`) and a dict or
// set display call.
// Iteration runs user code where there is an iterator class or a generator.
bool pyc_user_truth_methods = false, pyc_user_hash_methods = false, pyc_user_iterators = false;

bool pyc_protocol_may_raise(PyDAST *n) {
  switch (n->kind) {
    case PY_if_stmt: case PY_elif_clause: case PY_while_stmt: case PY_ternary: case PY_comp_if: case PY_list_if: case PY_bool_or:
    case PY_bool_and: case PY_bool_not: case PY_match_stmt: return pyc_user_truth_methods;
    case PY_dict: case PY_set: return pyc_user_hash_methods;
    case PY_for_stmt: case PY_list_for: case PY_comp_for: return pyc_user_iterators;
    default: return false;
  }
}

static void find_text_methods(PyDAST *n) {
  if (!n) return;
  if (n->kind == PY_funcdef && n->children.n && n->children[0]->str_val) {
    cchar *s = n->children[0]->str_val;
    if (!strcmp(s, "__format__")) pyc_user_format_method = pyc_user_text_methods = true;
    if (!strcmp(s, "__str__") || !strcmp(s, "__repr__")) pyc_user_text_methods = true;
    if (!strcmp(s, "__bool__") || !strcmp(s, "__len__")) pyc_user_truth_methods = true;
    if (!strcmp(s, "__hash__")) pyc_user_hash_methods = true;
    if (!strcmp(s, "__iter__") || !strcmp(s, "__next__") || !strcmp(s, "__getitem__")) pyc_user_iterators = true;
  }
  if (n->kind == PY_genexpr || n->kind == PY_yield_expr || n->kind == PY_yield_stmt) pyc_user_iterators = true;
  for (PyDAST *c : n->children) find_text_methods(c);
}

// The method's own `self`, a module and a class by name are never None, and
// None has the `__x__` attributes every object has. (`A.g(None)` with `self`
// None still ends the program, with CPython's message.)
bool pyc_none_checked_attribute(PyDAST *n, int i, Sym *fn, PycCompiler &ctx) {
  if (!pyc_program_catches) return false;
  PyDAST *t = n->children[i];
  if (t->kind != PY_attribute || !t->children.n || !t->children[0]->str_val) return false;
  if (!strncmp(t->children[0]->str_val, "__", 2)) return false;
  if (n->filename && !strcmp(n->filename, "<property_accessors>")) return false;
  if (i > 1 || n->children[0]->kind != PY_name) return true;
  Sym *s = getAST(n->children[0], ctx)->sym;
  if (!s) return true;
  if (s->is_module || (s->self && s->type_kind)) return false;
  return !(fn && fn->in && !fn->in->is_fun && !fn->is_static_method && fn->has.n > 1 && fn->has[1] == s);
}

void compute_construction_set_fields(Vec<PycModule *> &mods, PycCompiler &ctx) {
  pyc_program_catches = false;
  for (PycModule *m : mods) if (m && !m->is_builtin && catches(m->pymod)) pyc_program_catches = true;
  pyc_user_text_methods = pyc_user_format_method = false;
  pyc_user_truth_methods = pyc_user_hash_methods = pyc_user_iterators = false;
  for (PycModule *m : mods) if (m && !m->is_builtin) find_text_methods(m->pymod);
  if (getenv("PYC_UNSET") && !strcmp(getenv("PYC_UNSET"), "0")) return;
  Analysis an(ctx);
  for (PycModule *m : mods)
    if (m && !m->is_builtin) an.find_classes(m->pymod);
  for (PycModule *m : mods)
    if (m && !m->is_builtin) collect_external_stores(m->pymod, an.stored, nullptr);
  for (auto &e : an.info)
    if (e.key) an.analyze(e.value);
  for (auto &e : an.info) {
    if (!e.key) continue;
    for (cchar *x : e.value->self_stores) {
      // A field the class itself writes but does not set at construction,
      // or that a subclass's construction leaves unset.
      for (auto &f : an.info) {
        if (!f.key || !f.value) continue;
        Vec<Sym *> fm;
        c3_mro(f.key, fm);
        if (!fm.in(e.key)) continue;
        if (!f.key->self->construction_set_fields.set_in((char *)x)) unset_check_names.set_add((char *)x);
      }
    }
  }
  for (PycModule *m : mods)
    if (m && !m->is_builtin) collect_external_stores(m->pymod, unset_check_names, nullptr);
  if (getenv("PYC_DBG_UNSET")) {
    fprintf(stderr, "unset: checked names:");
    for (cchar *x : unset_check_names) if (x) fprintf(stderr, " %s", x);
    fprintf(stderr, "\n");
  }
  if (unset_check_names.count()) pyc_program_has_raise = true;
}
