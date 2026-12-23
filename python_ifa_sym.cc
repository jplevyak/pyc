// SPDX-License-Identifier: BSD-3-Clause
#include "python_ifa_int.h"
#include "optimize/dom.h"  // ifa/issues/050 3b: Dom::is_dominated_by
#include <algorithm>
#include <set>
#include <string>

PycSymbol *new_PycSymbol(cchar *name) {
  PycSymbol *s = new PycSymbol;
  s->sym = new Sym;
  s->sym->asymbol = s;
  if1_register_sym(if1, s->sym, name);
  return s;
}

PycSymbol *new_PycSymbol(cchar *name, PycCompiler &ctx) {
  PycSymbol *s = new_PycSymbol(name);
  s->filename = ctx.filename;
  return s;
}

PycSymbol *PycSymbol::copy() {
  PycSymbol *s = new PycSymbol;
  s->sym = sym->copy();
  s->sym->asymbol = s;
  if (s->sym->type_kind != Type_NONE) s->sym->type = s->sym;
  return s;
}

Sym *PycCompiler::new_Sym(cchar *name) { return new_PycSymbol(name)->sym; }

Sym *new_sym(cchar *name, int global) {
  Sym *s = new_PycSymbol(name)->sym;
  if (!global) s->nesting_depth = LOCALLY_NESTED;
  return s;
}

Sym *new_sym(PycAST *ast, int global) {
  Sym *s = new_PycSymbol(0)->sym;
  s->ast = ast;
  s->is_local = !global;
  if (s->is_local) s->nesting_depth = LOCALLY_NESTED;
  return s;
}

Sym *new_sym(PycAST *ast, cchar *name, int global) {
  Sym *s = new_PycSymbol(name)->sym;
  s->ast = ast;
  s->is_local = !global;
  if (s->is_local) s->nesting_depth = LOCALLY_NESTED;
  return s;
}

Sym *new_global(PycAST *ast, cchar *name) {
  Sym *sym = new_PycSymbol(name)->sym;
  sym->ast = ast;
  sym->nesting_depth = 0;
  return sym;
}

Sym *new_base_instance(Sym *c, PycAST *ast) {
  if (c->type_kind == Type_PRIMITIVE) {
    if (c->num_kind) return if1_const(if1, c, "0");
    if (c == sym_string) return if1_const(if1, c, "");
    if (c == sym_bytes) return if1_const(if1, c, "");
  }
  if (c == sym_nil_type) return sym_nil;
  if (c == sym_list) return sym_empty_list;
  if (c == sym_tuple) return sym_empty_tuple;
  if (c == sym_any || c == sym_anytype || c == sym_function || c == sym_closure) return NULL;
  fail("no instance for type '%s' found", c->name);
  return 0;
}

void build_builtin_symbols() {
#define S(_x) sym_##_x = if1_make_symbol(if1, #_x);
#include "pyc_symbols.h"

  cannonical_self = cannonicalize_string("self");

  init_default_builtin_types();

  new_builtin_global_variable(sym___main__, "__main__");

  // override default sizes
  sym_int->alias = sym_int64;
  sym_float->alias = sym_float64;
  sym_complex->alias = sym_complex64;
  sym_size->alias = sym_int64;
  sym_char->alias = sym_string;

  // override default names
  sym_string->name = cannonicalize_string("str");
  sym_nil->name = cannonicalize_string("None");
  sym_nil_type->name = cannonicalize_string("__pyc_None_type__");
  sym_unknown->name = cannonicalize_string("__pyc_unknown__");
  sym_true->name = cannonicalize_string("True");
  sym_false->name = cannonicalize_string("False");
  sym_any->name = cannonicalize_string("__pyc_any_type__");

  // new types and objects
  new_builtin_primitive_type(sym_list, "list");
  new_builtin_primitive_type(sym_tuple, "tuple");
  new_builtin_primitive_type(sym_ellipsis_type, "Ellipsis_type");
  new_builtin_unique_object(sym_ellipsis, "Ellipsis", sym_ellipsis_type);
  sym_ellipsis_type->is_unique_type = 1;

#define B(_x) builtin_functions.set_add(sym_##_x);
#include "pyc_symbols.h"

  sym_list->element = new_sym();
  sym_vector->element = new_sym();
  // ifa/issues/104: give `tuple` the same element/per-index duality
  // `list` has. Without an element sym a tuple CreationSet has NO generic
  // element AVar at all -- get_element_avar() returns 0, tuple_able() is
  // therefore always false for tuples, and nothing can ask "is this tuple
  // monomorphic?". That is the prerequisite for letting homogeneous
  // tuples of DIFFERENT ARITY share one list representation instead of
  // being distinct record types (shedskin's variable-length `tuple<T>`
  // versus its fixed `tuple2<A,B>`). Measured target: 109/172/117 split
  // partitions on plcfrs/rdb/sudoku5 hold same-element different-arity
  // tuples.
  // ifa/issues/109: ON by default. This is no longer just the 104
  // experiment's prerequisite -- `tuple.__pyc_getslice__` reads
  // `sizeof_element`, so without an element sym a tuple slice SEGFAULTS
  // the compiler. With it, `(1,2,3,4)[0:2]` gives `(1, 2)` and a runtime
  // range works too, because populating the element makes tuple_able()
  // false and clone.cc gives the CreationSet list layout -- the same
  // "unknown arity, known element type" representation a list has.
  // PYC_TUPELEM=0 restores the old no-element tuple.
  if (getenv("PYC_TUPELEM") ? atoi(getenv("PYC_TUPELEM")) : 1) sym_tuple->element = new_sym();
}

// A def's default expressions, keyed by the formal position of the
// parameter each belongs to. The parameters are the LAST formals of `fn`
// (after the callee and any hidden formal), in source order. issues/182: a
// default need not be in the tail -- `def f(a, b=2, *args, k=3, **kw)`.
static void put_default_args(Sym *fn, PyDAST *varargslist, PycAST *a) {
  Vec<int> index;
  int nparams = param_indices_pyda(varargslist, index);
  int base = fn->has.n - nparams;
  assert(base >= 0);
  for (int i = 0; i < varargslist->children.n; i++) {
    PyDAST *c = varargslist->children[i];
    if (c->kind != PY_arg_default) continue;
    MPosition p;
    p.push(base + index[i] + 1);
    // issues/217: `p=__pyc_call_site__` is pyc's intrinsic for the caller's
    // (pathname, lineno, funcName), filled per call site (call_site_location).
    PyDAST *d = c->children[1];
    if (d->kind == PY_name && d->str_val && !strcmp(d->str_val, "__pyc_call_site__")) d->is_call_site_default = 1;
    fn->fun->default_args.put(cannonicalize_mposition(p), getAST(d, a));
  }
}

static void finalize_function(Fun *f) {
  Sym *fn = f->sym;
  if (!f->ast) return;  // __main__
  PycAST *a = (PycAST *)f->ast;
  // Handle pyda path
  if (a->xpyd) {
    PyDAST *funcnode = a->xpyd;
    if (funcnode->kind == PY_classdef || funcnode->kind == PY_decorated) {
      // ___init___ or __new__ wrapper from gen_class_pyda.
      // For __new__ functions, fn->init is the __init__ sym; get defaults from it.
      if (!fn->init || !fn->init->ast) return;
      PycAST *init_ast = (PycAST *)fn->init->ast;
      if (init_ast->xpyd) {
        PyDAST *init_funcnode = init_ast->xpyd;
        if (init_funcnode->kind != PY_funcdef) return;
        PyDAST *varargslist = nullptr;
        if (init_funcnode->children.n >= 2) {
          PyDAST *params = init_funcnode->children[1];
          if (params->children.n > 0) varargslist = params->children[0];
        }
        if (varargslist) put_default_args(fn, varargslist, init_ast);
      }
      return;
    }
    PyDAST *varargslist = nullptr;
    if (funcnode->kind == PY_funcdef && funcnode->children.n >= 2) {
      PyDAST *params = funcnode->children[1];  // PY_parameters
      if (params->children.n > 0) varargslist = params->children[0];
    } else if (funcnode->kind == PY_lambda) {
      if (funcnode->children.n > 0 && funcnode->children[0]->kind == PY_varargslist)
        varargslist = funcnode->children[0];
    }
    if (varargslist) put_default_args(fn, varargslist, a);
    return;
  }
}

void PycCompiler::finalize_functions() {
  for (auto fun : pdb->funs.values()) {
    // ROADMAP 6.1, issues/182: where a def's `*args`, keyword-only and
    // `**kw` formals are. The matcher routes each call of a function with
    // `*args` or `**kw` through a signature_wrapper.
    if (fun && fun->sym)
      for (int i = 0; i < fun->sym->has.n; i++) {
        Sym *a = fun->sym->has[i];
        if (star_formals.set_in(a)) fun->rest_pos = i + 1;
        if (dstar_formals.set_in(a)) fun->kw_pos = i + 1;
        if (kwonly_formals.set_in(a) && !fun->kwonly_pos) fun->kwonly_pos = i + 1;
      }
    if (fun && (fun->rest_pos || fun->kw_pos)) fun->is_varargs = 1;
    finalize_function(fun);
  }
}

Sym *new_fun(PycAST *ast, Sym *fun) {
  if (!fun)
    fun = new_sym(ast, 1);
  else
    fun->ast = ast;
  if (!fun->name && ast->rval && ast->rval->name) fun->name = ast->rval->name;
  fun->is_fun = 1;
  fun->cont = new_sym(ast);
  fun->ret = new_sym(ast);
  return fun;
}

// issues/198: every wrapper below forwards its actuals with a fresh send,
// and the matcher resolves that send from scratch. For a METHOD the callee
// slot is the selector, so the send dispatches on the receiver's class --
// and a call that named its target statically, `Base.m(self)` or
// `super().m()` (whose receiver carries Sym::aspect, python_ifa_build_if1.cc),
// lost that and reached the receiver's own override: a subclass's
// `__init__(self, s=1)` calling `B.__init__(self)` called itself. A wrapper
// exists for exactly one `f`, so its receiver formal dispatches as f's class
// (the aspect mechanism those calls use) and the forwarding send can reach
// only `f`.
static void pin_wrapped_receiver(Fun *f, int i, Sym *a) {
  Sym *self = f->sym->self;
  if (self && i >= 0 && i < f->sym->has.n && f->sym->has[i] == self && self->must_specialize)
    a->aspect = self->must_specialize;
}

// issues/217: `def f(..., p=__pyc_call_site__)`. Like C++'s
// `std::source_location::current()` as a default, the value is the CALLER's:
// the tuple (pathname, lineno, funcName) that CPython's logging reads off
// the stack frame (`findCaller`), known here at compile time per call. An
// explicit actual (`p=p`) forwards it, which is how one call reaches through
// a library's own layers with the user's location.
static bool is_call_site_default(IFAAST *d) {
  PycAST *a = (PycAST *)d;
  return a && a->xpyd && a->xpyd->is_call_site_default;
}

bool PycCompiler::has_call_site_default(Fun *f) {
  typedef MapElem<MPosition *, IFAAST *> DefaultElem;
  form_Map(DefaultElem, x, f->default_args) if (is_call_site_default(x->value)) return true;
  return false;
}

// CPython's names: the enclosing def, `<lambda>`, a class body's class, or
// `<module>`. Comprehensions are inlined (3.12, PEP 709); a generator
// expression is the def `<genexpr>` (python_parse.cc's rewrite_genexprs).
static cchar *call_site_function_name(PyDAST *n) {
  for (; n; n = n->parent) {
    if (n->kind == PY_lambda) return "<lambda>";
    if ((n->kind == PY_funcdef || n->kind == PY_classdef) && n->children.n && n->children[0]->str_val)
      return n->children[0]->str_val;
  }
  return "<module>";
}

// issues/217: the forwarding call of a per-call-site wrapper names the
// user's call, so the call it makes fills `__pyc_call_site__` with that
// location, not the wrapper's. A fresh node: the user's own keeps its pnodes.
static PycAST *call_site_ast(PycAST *cs) {
  PycAST *a = new PycAST;
  a->xpyd = cs->xpyd;
  a->filename = cs->filename;
  a->parent = cs->parent;
  return a;
}

// The source text of line `lineno` of `path`, stripped as CPython's
// warnings.formatwarning strips it ("" when unreadable).
static cchar *call_site_source_line(cchar *path, int lineno) {
  if (!path || !path[0] || lineno <= 0) return "";
  FILE *fp = fopen(path, "r");
  if (!fp) return "";
  std::string line;
  int n = 1, c;
  while ((c = fgetc(fp)) != EOF) {
    if (n == lineno && c != '\n') line.push_back((char)c);
    if (c == '\n' && ++n > lineno) break;
  }
  fclose(fp);
  size_t b = line.find_first_not_of(" \t\r\f\v"), e = line.find_last_not_of(" \t\r\f\v");
  return b == std::string::npos ? "" : dupstr(line.substr(b, e - b + 1).c_str());
}

// The default's value at `call_site`: a (str, int, str, bool, str) tuple
// built in the wrapper's body, the same type as the definition's own
// default: (pathname, lineno, funcName) as findCaller reports them, then
// whether the call is in the __main__ module and, if it is, the call's
// stripped source line -- what CPython's default warning filter needs (a
// DeprecationWarning is shown only when triggered from __main__).
static Sym *call_site_location(IF1 *if1, Code **body, PycAST *ast, IFAAST *call_site, cchar *main_path) {
  PycAST *cs = (PycAST *)call_site;
  cchar *path = cs && cs->pathname() ? cs->pathname() : "";
  char *abs = path[0] ? realpath(path, nullptr) : nullptr;  // CPython's co_filename is absolute
  cchar *pathname = abs ? dupstr(abs) : path;
  free(abs);
  char *mabs = main_path && main_path[0] ? realpath(main_path, nullptr) : nullptr;
  bool in_main = mabs && !strcmp(mabs, pathname);
  free(mabs);
  int lineno = cs ? cs->line() : 0;
  Sym *tup = new_sym(ast);
  Code *mk = if1_send1(if1, body, ast);
  if1_add_send_arg(if1, mk, sym_primitive);
  if1_add_send_arg(if1, mk, sym_make);
  if1_add_send_arg(if1, mk, sym_tuple);
  if1_add_send_arg(if1, mk, make_string(pathname));
  if1_add_send_arg(if1, mk, int64_constant(lineno));
  if1_add_send_arg(if1, mk, make_string(call_site_function_name(cs ? cs->xpyd : nullptr)));
  if1_add_send_arg(if1, mk, in_main ? sym_true : sym_false);
  if1_add_send_arg(if1, mk, make_string(in_main ? call_site_source_line(pathname, lineno) : ""));
  if1_add_send_result(if1, mk, tup);
  return tup;
}

Fun *PycCompiler::default_wrapper(Fun *f, Vec<MPosition *> &default_args, IFAAST *call_site) {
  PycAST *ast = (PycAST *)f->ast;
  Sym *fn = new_fun(ast);
  fn->nesting_depth = f->sym->nesting_depth;
  // ifa/issues/045: hard per-constant contour separation
  // (entry_set_compatibility) keys on the MATCHED Fun's sym; calls
  // relying on defaults match the wrapper, so it must carry the flag.
  fn->clone_methods_per_cs = f->sym->clone_methods_per_cs;
  Vec<Sym *> as;
  // The positions to default are exactly `default_args` -- NOT
  // necessarily a contiguous tail. A keyword argument can provide a
  // LATER positional while an earlier default goes unfilled
  // (`pack(circles, damping=0.1, exclude=None)` called as
  // `pack([c], exclude=c)` defaults position 3 but receives position
  // 4). The old tail-based construction (forward the first
  // has.n - defaults.n positions, append defaults) silently SWAPPED
  // arguments in that case: the kwarg's value landed in the
  // defaulted slot and the wrong default landed in the kwarg's slot
  // (issue 025, circle.py: damping bound to a Circle). The matcher's
  // contract (pattern.cc fixup_maps_for_defaults) is: wrapper
  // formals = the non-defaulted positions in original order,
  // compacted; the inner send re-expands them around the default
  // expressions at their true positions.
  Vec<MPosition *> defaults_set;
  defaults_set.set_union(default_args);
  MPosition pos;
  pos.push(1);
  Code *body = 0;
  // issues/195: a default flagged is_default_factory (a dataclass field's
  // default_factory) is a callable, called on every call that omits it.
  // The stored value is the factory, evaluated once where the def runs.
  Map<MPosition *, Sym *> made;
  for (MPosition *cp : defaults_set) {
    if (!cp) continue;
    PycAST *d = (PycAST *)f->default_args.get(cp);
    if (call_site && is_call_site_default(d)) {  // issues/217
      made.put(cp, call_site_location(if1, &body, ast, call_site, modules && modules->n > 1 ? modules->v[1]->filename : nullptr));
      continue;
    }
    if (!d->xpyd || !d->xpyd->is_default_factory) continue;
    Sym *v = new_sym(ast);
    Code *call = if1_send(if1, &body, 1, 1, d->sym, v);
    call->ast = ast;
    made.put(cp, v);
  }
  Sym *ret = new_sym(ast);
  Code *send = if1_send(if1, &body, 0, 1, ret);
  send->ast = ast;
  for (int i = 0; i < f->sym->has.n; i++) {
    MPosition *cp = cannonicalize_mposition(pos);
    // issues/182: a keyword-only formal takes no positional actual, so this
    // send names the ones it passes.
    cchar *kwname = f->kwonly_pos && i + 1 >= f->kwonly_pos ? f->sym->has[i]->name : nullptr;
    if (defaults_set.set_in(cp)) {
      Sym *m = made.get(cp);
      if1_add_send_arg(if1, send, m ? m : ((PycAST *)f->default_args.get(cp))->sym, kwname);
    } else {
      Sym *a = new_sym(ast);
      // Inherit clone_for_constants from the wrapped formal:
      // edge_constant_compatible_with_entry_set reads the flag off
      // the MATCHED fun's formal syms, which for a defaulted call are
      // these wrapper formals (ifa/issues/045).
      Sym *orig = f->arg_syms.get(cp);
      if (orig) {
        a->clone_for_constants = orig->clone_for_constants;
        // ifa/issues/087: carry the wrapped formal's own name through onto
        // the wrapper's fresh formal. A further wrapper layered on top of
        // this one (order_wrapper, when a call needs both a default fill
        // and a reorder) forwards through an anonymous SEND whose callee
        // value resolves back to the ORIGINAL (unwrapped) function -- the
        // matcher re-resolves that inner send from scratch, and without a
        // name to key on it falls back to raw position, silently
        // mismatching once this wrapper's compacted position order no
        // longer lines up with the original's. Keeping the name intact
        // lets that re-resolution route by name instead, which is
        // position-order-independent and already proven correct.
        a->name = orig->name;
      }
      pin_wrapped_receiver(f, i, a);
      as.add(a);
      if1_add_send_arg(if1, send, a, kwname);
    }
    pos.inc();
  }
  if1_move(if1, &body, ret, fn->ret, ast);
  if1_send(if1, &body, 4, 0, sym_primitive, sym_reply, fn->cont, fn->ret)->ast = ast;
  if1_closure(if1, fn, body, as.n, as.v);
  install_new_fun(fn);
  fn->fun->wraps = f;
  return fn->fun;
}

// ROADMAP 6.1, issues/182: `*args` and `**kw`. A call of a function that
// has either is routed by the matcher (pattern.cc Matcher::build) to this
// wrapper, one per call shape: `npositional` positional actuals (the callee
// is the first, as in every wrapper here), then one keyword actual per name
// in `keywords`. The wrapper takes exactly those and binds them as CPython
// does: positionals to the plain formals in order, the surplus into the
// `*args` tuple, each keyword to the formal of that name, the keywords no
// formal has into the `**kw` dict, and a default for whatever is left. It
// then calls `f` with one positional actual per formal. The tuple's and the
// dict's syms are marked `is_rest`, which is how the matcher knows that call
// from one that still needs wrapping -- a user passing an ordinary tuple in
// the rest position is wrapped, as CPython packs it.
//
// A call CPython raises TypeError for has no wrapper: too many positionals
// with no `*args`, a keyword no formal has with no `**kw`, two values for one
// formal, or a formal left with neither a value nor a default.
Fun *PycCompiler::signature_wrapper(Fun *f, int npositional, Vec<cchar *> &keywords, IFAAST *call_site) {
  PycAST *ast = (PycAST *)f->ast;
  int n = f->sym->has.n;
  int star = f->star_pos();
  int nplain = star ? star - 1 : n;  // the formals a positional can bind, callee included
  auto is_plain_or_kwonly = [&](int i) { return i + 1 != f->rest_pos && i + 1 != f->kw_pos; };
  Vec<Sym *> as, bound, surplus, extra_vals;
  Vec<cchar *> extra_names;
  bound.fill(n);
  for (int i = 0; i < npositional; i++) {
    Sym *a = new_sym(ast);
    as.add(a);
    if (i < nplain) {
      a->clone_for_constants = f->sym->has[i]->clone_for_constants;
      a->name = f->sym->has[i]->name;
      pin_wrapped_receiver(f, i, a);
      bound[i] = a;
    } else if (f->rest_pos)
      surplus.add(a);
    else
      return nullptr;
  }
  for (cchar *k : keywords.values()) {
    Sym *a = new_sym(ast);
    as.add(a);
    int at = -1;
    for (int i = 1; i < n && at < 0; i++)
      if (is_plain_or_kwonly(i) && f->sym->has[i]->name == k) at = i;
    if (at >= 0) {
      if (bound[at]) return nullptr;
      a->clone_for_constants = f->sym->has[at]->clone_for_constants;
      bound[at] = a;
    } else if (f->kw_pos) {
      extra_names.add(k);
      extra_vals.add(a);
    } else
      return nullptr;
  }
  Code *body = 0;
  for (int i = 1; i < n; i++) {
    if (bound[i]) continue;
    if (i + 1 == f->rest_pos) {
      Sym *tup = bound[i] = new_sym(ast);
      tup->is_rest = 1;
      Code *mk = if1_send1(if1, &body, ast);
      if1_add_send_arg(if1, mk, sym_primitive);
      if1_add_send_arg(if1, mk, sym_make);
      if1_add_send_arg(if1, mk, sym_tuple);
      for (Sym *a : surplus.values()) if1_add_send_arg(if1, mk, a);
      if1_add_send_result(if1, mk, tup);
    } else if (i + 1 == f->kw_pos) {
      // Marked on a copy of the reference: a marked actual binds only a
      // `**kw` formal, and the dict is first the receiver of __setitem__.
      Sym *d = emit_kwargs_dict(*this, ast, &body, extra_names, extra_vals);
      bound[i] = new_sym(ast);
      bound[i]->is_rest = 1;
      if1_move(if1, &body, d, bound[i], ast);
    } else {
      MPosition p;
      p.push(i + 1);
      PycAST *d = (PycAST *)f->default_args.get(cannonicalize_mposition(p));
      if (!d) return nullptr;
      bound[i] = call_site && is_call_site_default(d) ? call_site_location(if1, &body, ast, call_site, modules && modules->n > 1 ? modules->v[1]->filename : nullptr) : d->sym;
    }
  }
  Sym *fn = new_fun(ast);
  fn->nesting_depth = f->sym->nesting_depth;
  fn->clone_methods_per_cs = f->sym->clone_methods_per_cs;
  Sym *ret = new_sym(ast);
  Code *send = if1_send(if1, &body, 0, 1, ret);
  send->ast = ast;
  for (int i = 0; i < n; i++) if1_add_send_arg(if1, send, bound[i]);
  if1_move(if1, &body, ret, fn->ret, ast);
  if1_send(if1, &body, 4, 0, sym_primitive, sym_reply, fn->cont, fn->ret)->ast = ast;
  if1_closure(if1, fn, body, as.n, as.v);
  install_new_fun(fn);
  fn->fun->wraps = f;
  return fn->fun;
}

// issues/189: `f(*t)` where `t` binds named parameters, not (only) the
// callee's whole `*args`. The matcher routes such a call here, one wrapper
// per shape and tuple arity. The wrapper takes the call's actuals as they
// are -- positionals, the tuple, keywords, a `**d` -- reads the tuple's
// `arity` elements, and calls again with them in the tuple's place. That
// call is an ordinary one: its positionals bind named formals, then
// `*args`; defaults fill the rest; one left unbound is CPython's
// TypeError, reported there. The `**d` actual keeps its mark, so it still
// binds only a `**kw` formal.
Fun *PycCompiler::unpack_wrapper(Fun *f, int star_at, int arity, Vec<cchar *> &names, IFAAST *call_site) {
  PycAST *ast = (PycAST *)f->ast;
  Vec<Sym *> as, inner;
  Vec<cchar *> inner_names;
  Code *body = 0;
  for (int i = 0; i < names.n; i++) {
    Sym *a = new_sym(ast);
    as.add(a);
    if (i + 1 == star_at) {
      for (int j = 0; j < arity; j++) {
        Sym *e = new_sym(ast);
        call_method(&body, ast, a, sym___getitem__, e, 1, int64_constant(j));
        inner.add(e);
        inner_names.add(nullptr);
      }
    } else if (names[i]) {
      inner.add(a);
      inner_names.add(names[i]);
    } else if (i + 1 > star_at) {
      Sym *d = new_sym(ast);  // the `**d` dict, after the keywords
      d->is_rest = 1;
      if1_move(if1, &body, a, d, ast);
      inner.add(d);
      inner_names.add(nullptr);
    } else {
      if (i + 1 < star_at) pin_wrapped_receiver(f, i, a);
      inner.add(a);
      inner_names.add(nullptr);
    }
  }
  Sym *fn = new_fun(ast);
  fn->nesting_depth = f->sym->nesting_depth;
  fn->clone_methods_per_cs = f->sym->clone_methods_per_cs;
  Sym *ret = new_sym(ast);
  Code *send = if1_send(if1, &body, 0, 1, ret);
  send->ast = call_site ? call_site_ast((PycAST *)call_site) : ast;
  for (int i = 0; i < inner.n; i++) if1_add_send_arg(if1, send, inner[i], inner_names[i]);
  if1_move(if1, &body, ret, fn->ret, ast);
  if1_send(if1, &body, 4, 0, sym_primitive, sym_reply, fn->cont, fn->ret)->ast = ast;
  if1_closure(if1, fn, body, as.n, as.v);
  install_new_fun(fn);
  fn->fun->wraps = f;
  return fn->fun;
}

// ifa/issues/087: out-of-order keyword arguments (`f(high=9, low=2)`
// against `def f(low, high)`) matched fine all the way through
// pattern.cc's Matcher (find_all_matches/find_best_cs_match/
// covers_formals/verify_args all correctly remap actual<->formal
// position via PMatch::actual_to_formal_position, confirmed by direct
// instrumentation) but Matcher::build() then detected the reordering
// (to_actual(p, m) != p for some formal position p) and called this
// callback to synthesize an adapter -- which, before this fix, was
// IFACallbacks's base-class stub (`return 0`), silently dropping the
// match and surfacing far downstream as a runtime "matching function
// not found" trap. pyc never needed this before: it's the ONLY one of
// order/coercion/promotion_wrapper actually exercised by pyc's own
// type system (coercion/promotion go through a separate mechanism,
// AVar::num_coerce, and stay unimplemented stubs same as order_wrapper
// always was -- confirmed no other caller of any of the three exists).
//
// `substitutions` is keyed by FORMAL position -> its ACTUAL (call-
// site) position, for every one of f's has-positions (pattern.cc's
// build_arg_positions treats has[0], the function's own selector sym,
// as position 1 as uniformly as every real parameter -- confirmed by
// direct instrumentation: position 1 always self-maps, since the
// callee slot never reorders). Mirrors default_wrapper's exact shape
// (one fresh formal per has-position, a single forwarding send marked
// `wraps`) with the opposite indexing: default_wrapper's wrapper
// formals are in F's OWN declared order (defaulted positions filled
// from the default expression instead); this wrapper's formals must
// be in ACTUAL (call-site) order instead, since it's what the ORIGINAL
// call site's arguments get forwarded to positionally -- codegen never
// re-runs keyword matching, it just calls whatever Fun the matcher
// settled on with the original send's rvals, unchanged, in order.
Fun *PycCompiler::order_wrapper(Fun *f, Map<MPosition *, MPosition *> &substitutions) {
  PycAST *ast = (PycAST *)f->ast;
  Sym *fn = new_fun(ast);
  fn->nesting_depth = f->sym->nesting_depth;
  fn->clone_methods_per_cs = f->sym->clone_methods_per_cs;
  int n = f->sym->has.n;
  Vec<MPosition *> formal_positions;
  Vec<Sym *> as;
  as.fill(n);
  MPosition pos;
  pos.push(1);
  for (int i = 0; i < n; i++) {
    MPosition *fcp = cannonicalize_mposition(pos);
    formal_positions.add(fcp);
    MPosition *acp = substitutions.get(fcp);
    if (!acp) acp = fcp;
    int ai = (int)Position2int(acp->last()) - 1;
    Sym *a = new_sym(ast);
    // Inherit clone_for_constants from the wrapped formal, same as
    // default_wrapper -- entry_set_compatibility (ifa/issues/045)
    // reads the flag off the MATCHED fun's formal syms, which for a
    // reordered call are these wrapper formals.
    Sym *orig = f->arg_syms.get(fcp);
    if (orig) a->clone_for_constants = orig->clone_for_constants;
    pin_wrapped_receiver(f, i, a);
    as[ai] = a;
    pos.inc();
  }
  Code *body = 0;
  Sym *ret = new_sym(ast);
  Code *send = if1_send(if1, &body, 0, 1, ret);
  send->ast = ast;
  for (int i = 0; i < n; i++) {
    MPosition *fcp = formal_positions[i];
    MPosition *acp = substitutions.get(fcp);
    if (!acp) acp = fcp;
    int ai = (int)Position2int(acp->last()) - 1;
    // ifa/issues/087: name this forwarded arg after f's OWN formal at
    // fcp. The callee value flowing into this send's position-1 slot is
    // f's underlying (possibly further-unwrapped) symbol, so the matcher
    // re-resolves this send from scratch against that symbol's real
    // signature; a name lets it route by name (order-independent, already
    // proven correct) instead of falling back to raw position, which is
    // wrong here precisely because this send's args are in ACTUAL
    // (call-site) order, not f's order. See the matching comment in
    // default_wrapper for why the plain-position path silently
    // mismatches once reordering and default-compaction combine.
    Sym *orig = f->arg_syms.get(fcp);
    if1_add_send_arg(if1, send, as[ai], orig ? orig->name : 0);
  }
  if1_move(if1, &body, ret, fn->ret, ast);
  if1_send(if1, &body, 4, 0, sym_primitive, sym_reply, fn->cont, fn->ret)->ast = ast;
  if1_closure(if1, fn, body, as.n, as.v);
  install_new_fun(fn);
  fn->fun->wraps = f;
  return fn->fun;
}

// Issue 026 third bug: promote a single (cs, field_name)
// from unknown_vars to var_map.  Reuses an existing field
// Sym from cs->sym->has if one already exists for this
// name (so two CSs of the same class don't create
// duplicate has entries for the same field).
static bool promote_field_one(CreationSet *cs, Sym *field_sym, cchar *name) {
  if (cs->var_map.get(name)) return false;
  AVar *iv = unique_AVar(field_sym->var, cs);
  add_var_constraint(iv);
  cs->vars.add(iv);
  cs->var_map.put(name, iv);
  // Issue 026 layer 2 (COMPLETE): Enqueue ALL EntrySets that contain
  // an AVar whose `out` type includes this CreationSet.
  // This ensures that `prim_period` consumers in different functions
  // re-run their constraint setup and form backwards liveness links.
  for (EntrySet *es : fa->ess) {
    if (!es || es->in_es_worklist) continue;
    bool found = false;
    for (Var *v : es->fun->fa_Vars) {
      AVar *av = make_AVar(v, es);
      if (av->out && av->out->sorted.set_in(cs)) {
        found = true;
        break;
      }
    }
    if (found) {
      es->in_es_worklist = 1;
      fa->es_worklist.enqueue(es);
    }
  }
  return true;
}

// issues/128 step 2: promoted fields are DERIVED state. A write "discovers"
// a field (P_prim_setter -> unknown_vars -> promote_field), but the write may
// have come through a union that only existed on an early pass: on chull all
// 777 promoting writes were at pass 0, through a union gone by pass 1, and
// two unrelated classes kept each other's fields at colliding offsets. So a
// promotion is re-checked at every fixed point (retract_derived_state): a
// promoted field that received no value in the converged pass is withdrawn.
//
// Termination: a field withdrawn and then promoted AGAIN is pinned. Its
// evidence reappeared once the field was gone, so the field is real; it is
// never withdrawn twice, so the retraction can fire at most once per field.
static Vec<Sym *> promoted_field_syms;            // every field promote_field created
static std::set<std::pair<int, std::string>> retracted_fields, pinned_fields;  // (class id, name)

// Promote `name` on `cs` only.  Reuses an existing field
// Sym from `cs->sym->has` if one already exists for this
// name so two CSs of the same class don't create
// duplicate has entries.  Sibling CSs of the same class
// are intentionally NOT touched — they may legitimately
// have different field sets (writes that landed on this
// CS but not others), and `determine_basic_clones`
// correctly marks CSs with different `vars.n` as
// not_equiv so they get distinct struct types and clones.
static bool promote_field(CreationSet *cs, cchar *name) {
  if (!cs || !cs->sym || cs->sym->type_kind != Type_RECORD) return false;
  if (cs->var_map.get(name)) return false;
  if (retracted_fields.count({cs->sym->id, name})) pinned_fields.insert({cs->sym->id, name});
  Sym *field_sym = nullptr;
  for (Sym *h : cs->sym->has) {
    if (h && h->name && !strcmp(h->name, name)) {
      field_sym = h;
      break;
    }
  }
  if (!field_sym) {
    field_sym = new_PycSymbol(name)->sym;
    field_sym->var = new Var(field_sym);
    // IFA_DBG_LAYOUT prints the slot each promoted field lands on. This
    // is the probe that found issues/121 -- two sibling subclasses
    // showing the same names at different indices is the whole bug,
    // visible in one line each.
    if (getenv("IFA_DBG_LAYOUT"))
      fprintf(stderr, "PROMOTE %s.%s -> index %d\n", cs->sym->name ? cs->sym->name : "?", name, cs->sym->has.n);
    // issues/128 step 1: which CreationSet's evidence actually produced this
    // field. IFA_DBG_PROMOTE reports the WRITES whose receiver was a union;
    // this reports the promotions that RESULT. A (class, field) pair that
    // appears here and not there was recorded from a single-class receiver,
    // which is a different path and is what step 1 is looking for.
    if (getenv("IFA_DBG_PROMOTED"))
      fprintf(stderr, "[promoted] cs=%d %s.%s\n", cs->id, cs->sym->name ? cs->sym->name : "?", name);
    cs->sym->has.add(field_sym);
    promoted_field_syms.set_add(field_sym);
  }
  return promote_field_one(cs, field_sym, name);
}

bool PycCompiler::retract_derived_state() {
  static int off = -1;
  if (off < 0) off = getenv("PYC_NORETRACT") ? atoi(getenv("PYC_NORETRACT")) : 0;
  if (off || !promoted_field_syms.n) return false;
  static bool dbg = getenv("IFA_DBG_RETRACT") != nullptr;
  AType *bottom = fa->type_world.bottom_type;
  // Evidence is per CLASS, not per CreationSet. A field is part of the
  // class's layout, and every clone of the class must agree on it: dropping
  // it from one CreationSet while a sibling keeps it gave two clones of
  // `Column` different slots (kanoodle: "'Column' is blind-cast to 'Column'
  // ... member width differs"). So a promoted field is withdrawn only when NO
  // CreationSet of its class received a value for it in the converged pass.
  Vec<Sym *> classes;
  for (CreationSet *cs : fa->all_creation_sets)
    if (cs && cs->sym && cs->sym->type_kind == Type_RECORD) classes.set_add(cs->sym);
  // Issue 035: a set_add Vec iterates in heap-layout order. Retracting is
  // per class and order-independent, but the [retract] lines a test pins
  // are not; walk classes by Sym id.
  classes.set_to_vec();
  std::sort(classes.begin(), classes.end(), [](Sym *a, Sym *b) { return a->id < b->id; });
  bool any = false;
  for (Sym *c : classes) if (c) {
    Vec<Sym *> drop;
    for (Sym *h : c->has) {
      if (!h || !h->name || !promoted_field_syms.set_in(h) || pinned_fields.count({c->id, h->name})) continue;
      bool evidence = false;
      for (CreationSet *cs : c->creators) {
        if (!cs) continue;
        AVar *iv = cs->var_map.get(h->name);
        if (iv && iv->var->sym == h && iv->out && iv->out != bottom && iv->out->n) { evidence = true; break; }
      }
      if (!evidence) drop.add(h);
    }
    if (!drop.n) continue;
    any = true;
    Vec<Sym *> has;
    for (Sym *h : c->has) if (!drop.in(h)) has.add(h);
    c->has.move(has);
    for (Sym *h : drop) {
      retracted_fields.insert({c->id, h->name});
      // No pass number: tests/promoted_field_retracted.py pins this line.
      if (dbg) fprintf(stderr, "[retract] class %s drops %s\n", c->name, h->name);
    }
    for (CreationSet *cs : c->creators) {
      if (!cs) continue;
      Vec<AVar *> keep;
      bool changed = false;
      for (AVar *iv : cs->vars)
        if (iv && drop.in(iv->var->sym)) changed = true;
        else keep.add(iv);
      if (!changed) continue;
      cs->vars.move(keep);
      cs->var_map.clear();
      for (AVar *iv : cs->vars)
        if (iv && iv->var->sym->name) cs->var_map.put(iv->var->sym->name, iv);
    }
  }
  return any;
}

// issues/121: promote a CreationSet's pending fields in a CANONICAL
// (name-sorted) order.
//
// `unknown_vars` is a hash set, so its iteration order varies between
// two CreationSets that acquired the same names. promote_field appends
// to `cs->sym->has`, and that index IS the emitted struct's `eN` suffix
// -- so two SIBLING SUBCLASSES of one base ended up with the same
// fields at DIFFERENT slots. Measured on a 22-line program: S1 got
// (a,b,c) at e15..e17 and S2 got (c,b,a), and since every access casts
// a union receiver to ONE struct type, S2's fields read back reversed
// with no diagnostic at all.
//
// determine_layouts (clone.cc) already walks fields NAME-SORTED to
// compute byte offsets, which is what prim_period_offset validates --
// so the check passed on an ordering the emitter did not use. Sorting
// here makes the two agree for classes that share a field set.
static void sorted_unknown_vars(CreationSet *cs, Vec<cchar *> &out) {
  for (auto i : cs->unknown_vars.values()) if (i) out.add(i);
  if (out.n > 1)
    qsort(out.v, out.n, sizeof(out[0]), [](const void *a, const void *b) {
      return strcmp(*(cchar *const *)a, *(cchar *const *)b);
    });
}

bool PycCompiler::reanalyze(Vec<ATypeViolation *> &type_violations) {
  bool again = false;
  // ifa/issues/055 probe: PYC_NOPROMOTE=1 skips both field-promotion
  // paths (keeping the numeric coercion), to measure how much of
  // plcfrs's non-convergence is promotion-driven.
  static int nopromote = -1;
  if (nopromote < 0) nopromote = getenv("PYC_NOPROMOTE") ? atoi(getenv("PYC_NOPROMOTE")) : 0;
  int n_notype_promote = 0, n_eager_promote = 0;  // ifa/issues/111 M1 probe
  // (1) NOTYPE-violation-driven promotion (legacy path).
  // Some reads through union receivers don't bubble up
  // a NOTYPE (the union has SOME types even if specific
  // CSs are missing the field), so this path alone misses
  // CSs that received writes from inside-function Node
  // creation patterns — issue 026's third bug.
  bool do_promote = !nopromote && ifa_reanalyze_phase != 2;
  bool do_coerce = ifa_reanalyze_phase != 1;
  // ifa/issues/112: iterate violations in a STABLE order. The raw Vec is
  // set_add-populated, so its order follows heap layout and moves between
  // runs -- and promotion order decides struct slot assignment
  // (issues/121), so this changes results, not just diagnostics.
  Vec<ATypeViolation *> ordered_violations;
  fa_sorted_type_violations(type_violations, ordered_violations);
  if (do_promote) for (auto v : ordered_violations) if (v) {
    if (v->kind == ATypeViolation_kind::NOTYPE) {
      if (!v->av->var->def || v->av->var->def->rvals.n < 2) continue;
      AVar *av = make_AVar(v->av->var->def->rvals[1], (EntrySet *)v->av->contour);
      for (auto cs : av->out->sorted.values()) {
        Vec<cchar *> names;
        sorted_unknown_vars(cs, names);
        for (cchar *i : names) {
          if (promote_field(cs, i)) { again = true; ++n_notype_promote; }
        }
      }
    }
  }
  // (2) Eagerly walk every CreationSet and promote any
  // pending unknown_vars regardless of read context.  A
  // write that lands in `cs->unknown_vars` is enough
  // evidence on its own that the field exists on this CS;
  // we shouldn't wait for a downstream read to notice it.
  // Without this, the value-iv on a Node created inside a
  // function and stored into another Node's field (e.g.
  // `set_next(node, v): node.next = Node(v)`) never makes
  // it into var_map, so the dispatch over union receivers
  // at the read site sees only the outer-scope Node's
  // value contribution and constant-folds.
  if (do_promote) for (CreationSet *cs : fa->css) {
    if (!cs) continue;
    Vec<cchar *> names;
    sorted_unknown_vars(cs, names);
    for (cchar *i : names) {
      if (promote_field(cs, i)) { again = true; ++n_eager_promote; }
    }
  }
  // (3) Numeric-confluence coercion (issue 025 numeric
  // unification): a variable whose converged type mixes a numeric
  // constant with a wider numeric (`x = 0` meeting a float in a
  // loop or branch join) gets the Go/Dart untyped-constant
  // treatment -- annotate the AVar so the re-run materializes the
  // constant in the wider type at that flow point (0 -> 0.0).
  // Flow- and contour-sensitive (per AVar); int-only contours of
  // the same code keep int. NOTE the deliberate CPython
  // divergence, inherent to static typing without boxing: on a
  // path where the variable would still hold the original int at
  // runtime (e.g. the loop never ran), it now holds the float
  // (prints 0.0, not 0) -- the shedskin-style compromise.
  // ifa/issues/156: split int from float where possible, coerce only as a
  // last resort. A numeric mix at a contour shared by int-seeded and
  // float-seeded call sites is split there first; coercion runs only on a
  // quiescence where nothing more splits (a genuinely temporal mix).
  if (do_coerce && fa_split_numeric_confluences()) return true;
  // issues/172: a generator's send cell that converged to {None, scalar}
  // only because next() can deliver None (pyc_record_send_none_cells).
  // Reads converged types, so it runs with the coercion.
  if (do_coerce && pyc_record_send_none_cells()) return true;
  bool coerced = do_coerce && fa_coerce_numeric_confluences(type_violations);
  if (coerced) again = true;
  // ifa/issues/111 M1: which path keeps the outer loop alive? The
  // closure probe showed passes with ZERO split marks still costing a
  // full re-analysis, which means they are reanalyze()-driven, not
  // splitter-driven. Attribute them. Probe only (IFA_DBG_CLOSURE).
  if (getenv("IFA_DBG_CLOSURE"))
    fprintf(stderr, "REANALYZE again=%d notype_promote=%d eager_promote=%d coerce=%d\n",
            again ? 1 : 0, n_notype_promote, n_eager_promote, coerced ? 1 : 0);
  return again;
}

// issue 011/050 (Tier 3a): FA's own P_prim_isinstance transfer
// function (analysis/fa.cc) calls this before its normal
// CreationSet-intersection logic, for EVERY isinstance() check FA
// analyzes -- so this must recognize ONLY the exact pattern
// emit_exc_check (python_ifa_build_if1.cc) builds and stay
// conservative (return nullptr) for anything else, including a
// genuine user `isinstance(x, SomeNoneUnion)`. Mirrors
// ifa/optimize/exc_check_fold.cc's exc_check_operand_provably_safe
// (Tier 2, post-clone, reads Fun::calls) but pre-clone, over the
// live ES/AEdge graph FA's OWN fixed point maintains -- see
// EntrySet::can_raise (fa.h) and compute_es_can_raise() (fa.cc).
cchar *PycCompiler::class_display_name(Sym *s) {
  if (s == sym_int64) return "int";
  if (s == sym_float64) return "float";
  if (s == sym_complex64) return "complex";
  if (s == sym_nil_type) return "NoneType";
  return s->name;
}

AType *PycCompiler::provably_constant_isinstance(AVar *operand_av, EntrySet *es, PNode *send_pnode) {
  if (!operand_av || !operand_av->var || !es || !send_pnode) return nullptr;
  PNode *def = operand_av->var->def;
  if (!def || !def->code || def->code->kind != Code_MOVE) return nullptr;
  if (!def->rvals.n || !def->rvals[0]->sym || !def->rvals[0]->sym->name) return nullptr;
  if (strcmp(def->rvals[0]->sym->name, "__pyc_exc__")) return nullptr;
  if (!def->code->ast) return nullptr;
  IFAAST *ast = def->code->ast;
  // Every CALL this check can follow, from the static IF1 (the AST's own
  // PNodes, complete from pass 0), each with the edges resolved for it in
  // this contour SO FAR. The answer is "no exception" until one of them
  // reaches a contour that can raise, and it only ever WIDENS: update_gen
  // unions, and FA re-runs this test whenever such an edge arrives
  // (requeue_exc_check, fa.cc) and resets fully on a pass after any
  // EntrySet gained can_raise. issues/175 step 2: this used to answer
  // "unknown" for a call not resolved YET, which is most of them when the
  // test runs, so the exceptional arm was walked in nearly every contour --
  // FA paid for every operator check (hq2x: 17.6 s to 66 s) before the
  // post-FA fold removed it. A call that never resolves in this contour
  // never runs in it. (Before requeue_exc_check, reading the edges so far
  // lost a `yield from`'s StopIteration, issues/172: nothing re-ran the
  // test once the `send`'s edge arrived.)
  bool found_any = false;
  for (PNode *n : ast->pnodes) {
    // issues/219: a checked attribute read is a primitive that can raise
    // (its raiser edge, apply_prim_raiser); any other primitive cannot.
    if (!n || !n->code || n->code->kind != Code_SEND || (n->prim && !n->prim->raiser)) continue;
    found_any = true;
    Vec<AEdge *> *m = es->out_edge_map.get(n);
    if (m)
      for (AEdge *e : *m) {
        if (!e || !es->out_edges.set_in(e)) continue;
        if (!e->to || e->to->can_raise) return nullptr;  // raising -- the normal test
      }
  }
  if (!found_any) return nullptr;  // no call at all -- not a check this recognizes
  return fa->type_world.true_type;
}

// issues/175: a generator body runs when `_CG_generator_advance` resumes it
// (__pyc__/09_generator.py), a runtime call with no FA edge to the body. The
// callee of a C call is the runtime function its constant names: that is
// its identity, as a Sym is a def's.
bool PycCompiler::resumes_generator(Fun *f) {
  static Map<Fun *, int> memo;  // 1 = no, 2 = yes
  if (int m = memo.get(f)) return m == 2;
  Vec<PNode *> ps;
  f->collect_PNodes(ps);
  bool yes = false;
  for (PNode *p : ps)
    if (p && p->code && p->code->kind == Code_SEND && p->rvals.n > 3 && p->rvals[1] &&
        p->rvals[1]->sym == sym___pyc_c_call__ && p->rvals[3] && p->rvals[3]->sym &&
        p->rvals[3]->sym->constant && !strcmp(p->rvals[3]->sym->constant, "_CG_generator_advance"))
      yes = true;
  memo.put(f, yes ? 2 : 1);
  return yes;
}

// ifa/issues/050 (3b, stage 1): resolve a load from a module-level data
// cell to the store it provably sees.
//
// A global cell's AVar lives in the single shared GLOBAL_CONTOUR (fa.h),
// so FA's type for a read is the union of EVERY store in the program --
// `g = 0` then `g = "five"` makes every read {int64, str} even though the
// second store obviously kills the first. issues/031 step 2 gave each
// READ an EntrySet-contoured temp; the stores still share the cell, and
// this closes that half for the case where the answer is intraprocedural.
//
// The rule, deliberately narrow so it is sound with no mod/ref analysis:
// fold to the nearest dominating store IFF **every** store to that cell
// in the whole program is in the same Fun as the load and dominates it.
// Then no other store can reach -- in particular no call can write the
// cell, because a call that did would BE a store in another Fun and would
// have failed the test. When a program-wide mod-set exists (050 stage 2)
// that relaxes to "no intervening call may write the cell"; the
// interprocedural case (050 stage 3) stays conservative here.
//
// STABILITY is the contract that makes a transfer-function fold legal at
// all: update_gen() unions rather than replaces, so an answer that
// sharpens across passes is permanent poison rather than a refinement.
// The store set is therefore built from Fun::collect_PNodes -- the static
// IF1 graph, complete from pass 0 -- and NOT from Fun::fa_move_PNodes,
// which is filled lazily per Fun as EntrySets are reached and so grows
// during analysis. Measured: with the lazy list, an early pass folds to
// int64 and a later one to str, and the load ends up holding both.
struct PycGlobalStore {
  PNode *p;
  Fun *f;
};
static Map<Var *, Vec<PycGlobalStore> *> *pyc_cell_stores = nullptr;

static Vec<PycGlobalStore> *pyc_stores_for_cell(Var *cell) {
  // Rebuild whenever the Fun set changes: an early call can arrive before
  // fa->funs is populated, and a map memoized from an EMPTY world would
  // report "no stores anywhere" forever. Rebuilding on a changed count
  // keeps the answer derived from the whole program rather than from
  // however much of it existed at the first call -- which is the
  // stability the transfer-function contract requires.
  // Built from if1->allclosures, NOT from fa->funs: fa->funs is populated
  // as analysis proceeds and is EMPTY on the first call, and a map
  // memoized from an empty world reports "no stores anywhere" forever --
  // worse, the un-folded path then runs on pass 0 and update_gen() unions
  // the whole-program type into the load temp permanently. allclosures is
  // the static closure list, complete before analyze() is entered, so the
  // answer is the same on every pass. That is the stability the
  // transfer-function contract requires (see ifa.h).
  if (!pyc_cell_stores) {
    pyc_cell_stores = new Map<Var *, Vec<PycGlobalStore> *>();
    for (Sym *fs : if1->allclosures) {
      Fun *g = fs ? fs->fun : nullptr;
      if (!g || !g->entry) continue;
      Vec<PNode *> ps;
      g->collect_PNodes(ps);
      for (PNode *p : ps) {
        if (!p || !p->code || p->code->kind != Code_MOVE || !p->lvals.n) continue;
        Var *lv = p->lvals[0];
        if (!lv || !lv->sym || !is_module_data_var(lv->sym)) continue;
        Vec<PycGlobalStore> *v = pyc_cell_stores->get(lv);
        if (!v) {
          v = new Vec<PycGlobalStore>();
          pyc_cell_stores->put(lv, v);
        }
        PycGlobalStore gs;
        gs.p = p;
        gs.f = g;
        v->add(gs);
      }
    }
  }
  return pyc_cell_stores->get(cell);
}

AType *PycCompiler::provably_constant_load(AVar *src_av, EntrySet *es, PNode *move_pnode, AVar **out_src) {
  if (!src_av || !src_av->var || !es || !es->fun || !move_pnode) return nullptr;
  // Only the shared cell itself: a load temp or a local is already
  // contoured and needs nothing from here.
  if (src_av->contour != GLOBAL_CONTOUR) return nullptr;
  Var *cell = src_av->var;
  if (!cell->sym || !is_module_data_var(cell->sym)) return nullptr;
  if (!move_pnode->dom) return nullptr;
  Vec<PycGlobalStore> *stores = pyc_stores_for_cell(cell);
  if (getenv("PYC_DBG_GLOADS") && cell->sym->name)
    fprintf(stderr, "[gload] %s stores=%d\n", cell->sym->name, stores ? stores->n : -1);
  if (!stores || !stores->n) return nullptr;
  PNode *best = nullptr;
  for (int i = 0; i < stores->n; i++) {
    PNode *sp = (*stores)[i].p;
    if ((*stores)[i].f != es->fun) return nullptr;                       // a store elsewhere
    if (!sp->dom || !move_pnode->dom->is_dominated_by(sp->dom)) return nullptr;  // may reach another way
    if (!best || sp->dom->is_dominated_by(best->dom)) best = sp;         // nearest = deepest
  }
  if (getenv("PYC_DBG_GLOADS") && cell->sym->name)
    fprintf(stderr, "[gload] %s FOLD best=%p\n", cell->sym->name, (void *)best);
  if (!best || !best->rvals.n) return nullptr;
  AVar *stored = make_AVar(best->rvals[0], es);
  if (!stored || !stored->out || stored->out == fa->type_world.bottom_type) return nullptr;
  if (out_src) *out_src = stored;  // ifa/146 B: let the caller flow, not snapshot
  return stored->out;
}

bool PycCompiler::c_codegen_pre_file(FILE *fp) {
  for (int i = 0; i < c_code.n; i++) {
    fputs(c_code[i], fp);
    fputs("\n", fp);
  }
  return true;
}
void enter_scope(PycCompiler &ctx, Sym *in) {
  PycScope *c = ctx.saved_scopes.get(ctx.node);
  if (!c) {
    c = new PycScope;
    c->in = in;
    if (ctx.scope_stack.n) {
      c->fun = ctx.scope_stack.last()->fun;
      c->cls = ctx.scope_stack.last()->cls;
    }
    if (in) {
      if (in->is_fun || (in->alias && in->alias->is_fun))
        c->fun = in;
      else
        c->cls = in;
    }
    ctx.saved_scopes.put(ctx.node, c);
  }
  ctx.scope_stack.add(c);
  TEST_SCOPE printf("enter scope level %d\n", ctx.scope_stack.n);
}


void exit_scope(PycCompiler &ctx) {
  TEST_SCOPE printf("exit scope level %d\n", ctx.scope_stack.n);
  ctx.scope_stack.pop();
}


// PyDAST scope helpers
void enter_scope(PyDAST *n, PycCompiler &ctx, Sym *in) {
  ctx.node = n;
  enter_scope(ctx, in);
}

static cchar *pyc_scoping_names[] = {"use", "local", "global", "nonlocal"};

PycSymbol *find_PycSymbol(PycCompiler &ctx, cchar *name, int *level, int *type) {
  PycSymbol *l = 0;
  int i = ctx.scope_stack.n - 1, xtype = 0;
  int end = -ctx.imports.n;
  for (; i >= end; i--) {
    bool top = i == ctx.scope_stack.n - 1;
    PycScope *s = i >= 0 ? ctx.scope_stack[i] : ctx.imports.v[-i - 1];
    // Python scoping: a CLASS body is not an enclosing scope for the
    // functions defined in it -- from inside a method, a bare name
    // skips the class's bindings and resolves at module level (only
    // code directly in the class body, i.e. when the class scope is
    // the CURRENT scope, sees them). Without this skip, a method
    // named like an imported module shadowed the module inside every
    // sibling method: genetic2's `import copy` + `Individual.copy()`
    // made `copy.deepcopy(...)` inside Individual.copy resolve
    // `copy` to the METHOD, untyping the whole call chain (pyc
    // issues/025). Guards: i > 0 keeps the module scope (whose
    // enter_scope also lands in the `cls` branch) walkable; the
    // is_module test keeps imported-module scopes walkable if one
    // ever appears mid-stack.
    if (!top && i > 0 && s->in && s->in == s->cls && !s->in->is_module) continue;
    if ((l = s->map.get(name))) {
      if (l == NONLOCAL_USE || l == NONLOCAL_DEF) {
        if (top) xtype = (l == NONLOCAL_DEF) ? EXPLICITLY_MARKED : IMPLICITLY_MARKED;
        continue;
      }
      if (l == GLOBAL_USE || l == GLOBAL_DEF) {
        assert(i > end);
        if (top) xtype = (l == GLOBAL_DEF) ? EXPLICITLY_MARKED : IMPLICITLY_MARKED;
        i = i > 1 ? 1 : i;
        continue;
      }
      break;
    }
  }
  if (level) *level = i;
  if (type) *type = xtype;
  return l;
}

// static PycSymbol *find_PycSymbol(PycCompiler &ctx, PyObject *o, int *level = 0, int *type = 0) {
//  return find_PycSymbol(ctx, cannonicalize_string(PyString_AS_STRING(o)), level, type);
//}

// issues/107: report names that were used but bound nowhere. Deferred to
// the end of the module so forward references resolve first. CPython
// raises `NameError: name 'X' is not defined` at RUNTIME; pyc knows it
// statically and reports it as a compile error, which is strictly
// better -- and, critically, replaces the previous behaviour of warning
// ("'X' has no type"), exiting 0, and emitting a binary that segfaults.
// CPython builtins pyc does not implement. Reporting these as "not
// defined" would be misleading -- the user did not misspell anything,
// pyc simply lacks them -- so they get their own wording. Reaching one
// is still an error: the program cannot work.
static bool is_unimplemented_builtin(cchar *name) {
  static cchar *kNames[] = {
      "divmod", "property", "EOFError", "staticmethod", "classmethod", "eval", "exec", "compile",
      "globals", "locals", "vars", "dir", "setattr", "delattr", "callable",
      "memoryview", "bytearray", "complex", "format", "hash", "id", "iter", "next",
      "object", "repr", "reversed", "slice", "super", "OverflowError", "RecursionError",
      "NotImplementedError", "UnicodeDecodeError", "FileNotFoundError", "PermissionError", nullptr};
  for (int i = 0; kNames[i]; i++)
    if (!strcmp(name, kNames[i])) return true;
  return false;
}

int report_import_errors(PycCompiler &ctx) {
  check_forward_imports(ctx);
  int n = ctx.import_errors.n;
  for (cchar *e : ctx.import_errors) fprintf(stderr, "%s\n", e);
  ctx.import_errors.clear();
  // A failed import leaves names unbound, so the undefined-name pass
  // would fire too and bury the real cause. Exit here instead, the way
  // report_undefined_names does.
  if (n) fail("%d import error%s", n, n == 1 ? "" : "s");
  return n;
}

int report_undefined_names(PycCompiler &ctx) {
  int n = 0;
  for (cchar *name : ctx.pending_order) {
    if (!name || ctx.bound_names.get(name)) continue;
    int line = ctx.pending_uses.get(name);
    cchar *file = ctx.pending_files.get(name);
    if (!file) file = ctx.mod && ctx.mod->filename ? ctx.mod->filename : ctx.filename;
    if (is_unimplemented_builtin(name))
      fprintf(stderr, "%s:%d: error: builtin '%s' is not supported by pyc\n", file ? file : "?", line, name);
    else
      fprintf(stderr, "%s:%d: error: name '%s' is not defined\n", file ? file : "?", line, name);
    ++n;
  }
  ctx.pending_uses.clear();
  ctx.pending_files.clear();
  ctx.bound_names.clear();
  ctx.pending_order.clear();
  // Exit the way every other frontend error does. Returning a code here
  // instead left the caller to unwind into a half-built IF1 and the
  // COMPILER ITSELF segfaulted (rc=139) after printing the diagnostic --
  // precisely the failure mode issues/107 exists to remove.
  if (n) fail("%d undefined name%s", n, n == 1 ? "" : "s");
  return n;
}

PycSymbol *make_PycSymbol(PycCompiler &ctx, cchar *n, PYC_SCOPINGS scoping) {
  cchar *name = cannonicalize_string(n);
  TEST_SCOPE printf("make_PycSymbol %s '%s'\n", pyc_scoping_names[(int)scoping], name);
  int level = 0, type = 0;
  PycSymbol *l = find_PycSymbol(ctx, name, &level, &type), *previous = l;
  bool local = l && (ctx.scope_stack.n - 1 == level);  // implies !explicitly && !implicitly
  bool global = l && !level;
  bool nonlocal = l && !global && !local;
  bool explicitly = type == EXPLICITLY_MARKED;
  bool implicitly = type == IMPLICITLY_MARKED;
  bool isfun = l && (l->sym->is_fun || (l->sym->alias && l->sym->alias->is_fun));
  bool unresolved_use = false;
  switch (scoping) {
    case PYC_USE: {
      if (!l) {
        // issues/107: record the unresolved use, then fall through to
        // Lglobal exactly as before. The name may still be bound later
        // in the module (a forward reference), so the verdict is
        // deferred to report_undefined_names() at end of module.
        // `_` is the match-statement WILDCARD (`case _:`), not a name
        // reference, and is conventionally a throwaway elsewhere. Never
        // report it.
        if (strcmp(name, "_") && !ctx.in_kwarg_key && !ctx.pending_uses.get(name)) {
          ctx.pending_uses.put(name, ctx.lineno);
          ctx.pending_files.put(name, ctx.mod && ctx.mod->filename ? ctx.mod->filename : ctx.filename);
          ctx.pending_order.add(name);
        }
        unresolved_use = true;
        goto Lglobal;  // not found
      }
      if (!local && !explicitly) {
        if (global)
          ctx.scope_stack.last()->map.put(name, GLOBAL_USE);
        else
          ctx.scope_stack.last()->map.put(name, NONLOCAL_USE);
      }
      break;
    }
    case PYC_LOCAL:
      if ((local || explicitly) && !isfun) {
        if (ctx.scope_stack.n == 1) {
          ctx.bound_names.put(name, 1);  // issues/107, module scope only
          note_module_binding(l);        // issues/196
        }
        break;
      }
      if (implicitly && !isfun) fail("error line %d, '%s' redefined as local", ctx.lineno, name);
      ctx.scope_stack.last()->map.put(name, (l = new_PycSymbol(name, ctx)));
      if (local && previous) l->previous = previous;
      // issues/107: ONLY a module-scope binding can resolve an earlier
      // unresolved USE that fell through to the module. A local inside
      // some other function must not -- that is scope-insensitivity, and
      // it is exactly the bug that let a 212-line plcfrs reduction pass
      // the reducer's own name check while `parse()` read `tolabel`,
      // bound only as a local of `splitgrammar`.
      if (ctx.scope_stack.n == 1) ctx.bound_names.put(name, 1);
      break;
    case PYC_GLOBAL:
    Lglobal:;
      if (l && !global && (local || explicitly || implicitly))
        fail("error line %d, '%s' redefined as global", ctx.lineno, name);
      if (!global) {
        PycSymbol *g = ctx.scope_stack[0]->map.get(name);
        if (!g) ctx.scope_stack[0]->map.put(name, (l = new_PycSymbol(name, ctx)));
      }
      if (!unresolved_use) note_module_binding(l ? l : ctx.scope_stack[0]->map.get(name));  // issues/196
      // issues/107: a REAL `global x` / definition binds the name; the
      // PYC_USE fallthrough above does not.
      if (!unresolved_use) ctx.bound_names.put(name, 1);  // module scope by construction
      if (!explicitly && !(ctx.scope_stack.n == 1)) ctx.scope_stack.last()->map.put(name, GLOBAL_DEF);
      break;
    case PYC_NONLOCAL:
      if (!l || (!nonlocal && (local || explicitly || implicitly)))
        fail("error line %d, '%s' nonlocal redefined or not found", ctx.lineno, name);
      ctx.scope_stack.last()->map.put(name, NONLOCAL_DEF);
      break;
  }
  return l;
}
