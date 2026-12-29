// SPDX-License-Identifier: BSD-3-Clause
// Internal header shared between python_ifa_util.cc, python_ifa_sym.cc,
// python_ifa_build_syms.cc, python_ifa_build_if1.cc, and python_ifa_main.cc.
#pragma once
#include "defs.h"
#include "dirent.h"
#include "python_ast.h"

#define TEST_SCOPE if (debug_level && (!test_scoping || !ctx.is_builtin()))

typedef MapElem<cchar *, PycSymbol *> MapCharPycSymbolElem;

extern int scope_id;

struct PycScope : public gc {
  int id;
  Sym *in;
  Sym *cls, *fun;
  Label *lbreak, *lcontinue, *lreturn, *lyield;
  // issues/021: HashMap (content-hashed via StringHashFns) instead of the
  // plain Map (which hashes on the cchar* key's pointer value -- varies by
  // GC/heap layout between processes, making scope-map iteration order,
  // and therefore any codegen that walks a scope without an explicit sort,
  // non-reproducible across runs of byte-identical input).
  HashMap<cchar *, StringHashFns, PycSymbol *> map;
  // issues/116: set on a CLASS scope whose body defines CPython's
  // `__next__` but not pyc's `__pyc_more__`. Such a class gets the
  // __pyc_iterator__ bridge as a base, and its own `__next__` is
  // installed under `__pyc_user_next__` so the bridge's peek-then-fetch
  // pair can sit in front of it. Read by PY_funcdef while emitting the
  // method's class setter, which is why it lives on the scope.
  bool iter_bridge;
  // A comprehension's scope (list, set, dict, generator expression): it
  // binds its own names but is lowered inline into the enclosing function,
  // so it is not a level of function nesting. A function defined inside it
  // (a lambda in the element or the iterable) nests in the enclosing
  // function, as its display does.
  bool inline_scope;
  // issues/169: closure conversion of a FUNCTION-LOCAL class. Its body and
  // its methods may read the enclosing function's locals. The class-body
  // function receives each such value as an extra formal (cap_formals, on
  // the class scope, in class_caps order) and stores it on the prototype
  // under a hidden name; a method reads it back as self.<field>
  // (cap_fields and cap_self, on the method scope).
  Map<Sym *, Sym *> cap_formals;
  Vec<Sym *> class_caps;
  Map<Sym *, cchar *> cap_fields;
  Sym *cap_self;
  PycScope()
      : in(0), cls(0), fun(0), lbreak(0), lcontinue(0), lreturn(0), lyield(0), iter_bridge(false), inline_scope(false), cap_self(0) {
    id = scope_id++;
  }
};

// -- Globals defined in python_ifa_util.cc --
extern Map<PyDAST *, PycAST *> pydmap;
#define S(_x) extern Sym *sym_##_x;
#include "pyc_symbols.h"
#include <string>
extern cchar *cannonical_self;
extern Vec<Sym *> super_aspect_syms;
// Those whose receiver is a class value: super() in a @classmethod (issues/261).
extern Vec<Sym *> super_class_aspect_syms;
extern Vec<Sym *> builtin_functions;
extern bool pyc_program_has_raise;
// issues/172: the send-cell decision (python_ifa_main.cc), taken from reanalyze.
bool pyc_record_send_none_cells();

// -- PycCompiler: combines PycCallbacks + former PycContext state --

struct WithCleanup {
  Sym *cm_rval;  // null for a `try` with a `finally`
  int loop_depth;
  Sym *fun;       // the function the statement is in: a def in its body is not
  int try_depth;  // try_stack.n outside the statement
  // A `finally`: where its suite is, the variable that says how the
  // statement is being left (python_ifa_build_if1.cc, emit_leave), and where
  // the `return`, `break` or `continue` that leaves it goes on to.
  Label *finally = nullptr;
  Sym *how = nullptr;
  Label *leave_to[3] = {nullptr, nullptr, nullptr};
};

// issue 011 (exception handling, option C): a lexically-enclosing
// `try` in the CURRENT function. `raise` and the post-call
// pending-exception checks jump to the innermost frame whose fun
// matches ctx.fun(); frames of enclosing FUNCTIONS are unreachable
// by goto (a raise in a nested def propagates by returning, and the
// caller's post-call check routes it here).
struct PycTryFrame {
  Label *dispatch;
  Sym *fun;
};

bool is_module_data_var(Sym *s);  // python_ifa_build_if1.cc

struct FieldLoad : public gc {  // issues/226: PycCompiler::field_loads
  Sym *value;
  int steps;  // how many of the chain's fields it covers
};

class PycCompiler : public PycCallbacks {
 public:
  // --- State (formerly PycContext) ---
  cchar *filename;
  int lineno;
  int loop_depth = 0;
  // issues/023/024: true while build_if1_assign_target's initial
  // build_if1_pyda(tgt, ctx) pre-builds an assignment TARGET tree
  // (populating ->code/->rval/->sym/->is_member for emit_assign_to_target
  // to read back -- the target's own "make tuple/list" SEND that pass
  // produces is thrown away, only sub-node fields matter). A target
  // tuple/list can contain a PY_star_expr (issue 024's `a, *b = ...`)
  // that build_if1_pyda's ordinary PY_list/PY_tuple case would
  // otherwise reject (issues/023's defensive check for the SAME node
  // shape used as a genuine, unsupported list/tuple-literal-unpacking
  // VALUE) -- this flag lets that check tell the two contexts apart.
  bool building_assign_target = false;
  // issues/166: a `del` target is built with building_assign_target set,
  // because it needs the STORE shape of a subscript -- but a slice `del`
  // is not a store. This tells the two apart at the one place it matters,
  // so `del o[i:j:k]` emits __pyc_delslice__ rather than a __pyc_setslice__
  // of an empty list (which cannot express a strided delete: CPython
  // REMOVES the selected elements, where `o[::2] = []` is a ValueError).
  bool building_del_target = false;
  // issues/043: building the target of `o[i:j] op= x`. The slice STORE
  // then reads the slice instead of storing, and records where to write
  // back, so the bounds are evaluated once.
  bool building_augassign_target = false;
  Sym *aug_slice_obj = nullptr, *aug_slice_l = nullptr, *aug_slice_u = nullptr, *aug_slice_s = nullptr;
  Sym *aug_slice_ol = nullptr, *aug_slice_ou = nullptr, *aug_slice_os = nullptr;
  void *node;
  PycModule *mod, *package;
  Vec<PycModule *> *modules;
  Vec<cchar *> *search_path;
  Vec<PycScope *> scope_stack;
  // issues/107: names used but bound nowhere. A PYC_USE that resolves to
  // nothing falls through to Lglobal and MINTS a module global, so an
  // undefined name silently becomes a never-assigned symbol with no type
  // -- which warns, compiles with exit 0, and segfaults at runtime. The
  // check must be DEFERRED to the end of the module, because forward
  // references (`def f(): return g()` before `def g()`) legitimately take
  // the same path: `g` is unbound when f's body is walked and bound
  // later. `pending_uses` records name -> first-use line; `bound_names`
  // records every name a real binding created. Anything left over at the
  // end of the module was never defined.
  HashMap<cchar *, StringHashFns, int> pending_uses;
  HashMap<cchar *, StringHashFns, int> bound_names;
  Vec<cchar *> pending_order;  // deterministic report order
  // The file of that first use: the report runs after the module that
  // imported it, so the module current then is the wrong one.
  HashMap<cchar *, StringHashFns, cchar *> pending_files;
  // issues/113: import failures, reported BEFORE the undefined-name
  // pass. An import that cannot be satisfied was silently dropped, and
  // the user saw the consequence -- "name 'entry' is not defined" --
  // rather than the cause. Accumulated as formatted lines so several
  // bad imports are all reported in one run, like undefined names.
  Vec<cchar *> import_errors;
  int in_kwarg_key = 0;        // issues/107: suppress reporting for kwarg names
  Vec<WithCleanup> with_stack;
  Vec<cchar *> c_code;
  Map<void *, PycScope *> saved_scopes;
  Map<int, Sym *> tuple_types;
  Vec<PycScope *> imports;
  // issues/007 split identity: public-name variable Sym -> internal
  // function Sym for every non-method def. Used by PY_name's load
  // path to redirect a function's own-name reference INSIDE its own
  // body to the internal Sym (value self-identity), so recursion
  // neither routes through ifa's stack-disciplined display machinery
  // nor becomes a spurious self-capture. A DECORATED def is not linked:
  // its public name holds the decorator's result (issues/171 #12).
  Map<Sym *, Sym *> def_internal_fn;
  // issues/171 #12: public names of DECORATED nested defs that the def's
  // own body reads (recursion). The carrier holds the decorated value in a
  // field written once, after decoration -- CPython's cell, provided nothing
  // rebinds the name later, so a later store to one of these is refused.
  Vec<Sym *> decorated_self_refs;
  // ifa/177: module-level variables that some function declares `global`.
  // A call can store one of these, so a load of it is never reused across
  // code that might call (build_if_pyda's guarded-branch reuse).
  Vec<Sym *> globals_declared_in_functions;
  // issues/196: modules' `__name__` syms (PycModule::name_sym) that some
  // code stores to. A comparison of an unstored one with a str literal is
  // folded at lowering (fold_module_name_compare).
  Vec<Sym *> stored_module_names;
  // ifa/177: active reuse of a guard's load inside its true branch:
  // reads of `reuse_var[i]` in scope `reuse_scope[i]` use `reuse_temp[i]`.
  Vec<Sym *> reuse_var, reuse_temp;
  Vec<PycScope *> reuse_scope;
  // issues/226 (python_ifa_fieldload.cc): reads of `x.f...` that use a load a
  // guard made, and what decides it: the fields stored outside construction,
  // and the names some function declares `nonlocal`.
  Map<PyDAST *, FieldLoad *> field_loads;
  Vec<cchar *> stored_fields, nonlocal_names;
  bool field_reuse = false;  // compute_stored_fields has run

  // issue 025 module subsystem phase 2: for `import X`, X is bound to
  // a module-marker Sym (is_module set). This maps that marker to the
  // imported PycModule so build_if1's PY_power handler can resolve
  // `X.attr` to the module's member symbol at compile time (modules
  // are compile-time-known namespaces, not runtime objects).
  Map<Sym *, PycModule *> module_syms;

  // issues/115: per generator METHOD's coroutine-body Fun, the
  // __pyc_generator__ wrapper Fun installed into the class under the
  // method's name in its place. Created in build_syms (the setter that
  // installs it is emitted there, before the body exists); its body is
  // filled in by build_if1 once gen_fun_pyda has built the coroutine.
  // Empty for a plain def, whose wrapper is built entirely in build_if1
  // and needs no cross-pass handoff.
  Map<Sym *, Sym *> gen_method_wrapper;
  // Classes whose body defines an `@__pyc_metamethod__ def __call__`: a call
  // of the class (or of a subclass) goes to it, as to a metaclass __call__,
  // and gen_class_pyda builds no __new__ wrapper for them.
  Vec<Sym *> meta_call_classes;
  // issues/242: a builtin class's `__init__`s, latest first (dict's and set's
  // take a source too, in a program that subclasses them): a subclass without
  // its own constructor takes them all.
  Map<Sym *, Vec<Sym *> *> init_overloads;
  // The builtin classes whose storage `__new__` makes, before any __init__
  // (`__pyc_storage__`, inject_container_bases).
  Vec<Sym *> storage_classes;

  // Per plain-def GENERATOR's coroutine-body Fun, its __pyc_generator__
  // wrapper Fun -- created BEFORE the body is walked, so a recursive
  // reference to the generator's own name inside its body (which
  // def_internal_fn redirects to the internal Sym) can be pointed at the
  // wrapper instead. The internal Sym is the coroutine body, which returns
  // the raw handle: `for x in count(n - 1)` looped over an int
  // (shedskin_examples/sudoku5's recursive `solve`).
  Map<Sym *, Sym *> gen_def_wrapper;
  // issues/261: a class method's function for instances -> the method
  // (build_instance_forwarder). finalize_functions makes it Fun::forwards,
  // by which the analysis knows it (period_bindings).
  Map<Sym *, Sym *> instance_forwarders;
  // issues/171 #7: per wrapped generator's coroutine-body Fun, a hidden
  // formal (has[1]) bound to its own __pyc_generator__ object. `return X`
  // stores X in that object's `retval`, so the return value has its own
  // channel -- typed per generator, never through the yield channel
  // (fn->ret) or an int. Created before the body is walked, under exactly
  // the conditions that build a wrapper to fill it.
  Map<Sym *, Sym *> gen_retcell;
  Vec<Sym *> bool_vals;  // expression results known to be a bool: `isinstance` tests (issues/226), folded comparisons (ifa/224)
  // The `*args` formal of every def that has one (ROADMAP 6.1).
  // finalize_function marks its Fun `is_varargs`; the matcher then routes
  // each call through rest_wrapper.
  Vec<Sym *> star_formals;
  // issues/182: the keyword-only formals (those after `*` or `*args`) and
  // the `**kw` formal of every def, and the `dict` class a `**kw` dict is
  // made from. finalize_functions turns them into Fun::rest_pos /
  // kwonly_pos / kw_pos.
  Vec<Sym *> kwonly_formals;
  Vec<Sym *> dstar_formals;
  Sym *kwargs_dict_cls = nullptr;

  // issue 011 (exception handling, option C):
  Vec<PycTryFrame> try_stack;  // enclosing trys (see PycTryFrame)
  Vec<Sym *> handler_exc;      // innermost handler's saved exception temp (bare re-raise)
  Label *module_unhandled;     // per-module unhandled-exception block, lazily allocated
  // issues/196: every imported module's init_flag, set to False before
  // any code runs (ast_to_if1_extend).
  Vec<Sym *> module_init_flags;

  // --- Accessors (formerly PycContext methods) ---
  bool is_builtin() { return mod->is_builtin; }
  Sym *fun() { return scope_stack.last()->fun; }
  Sym *cls() { return scope_stack.last()->cls; }
  Label *&lbreak() { return scope_stack.last()->lbreak; }
  Label *&lcontinue() { return scope_stack.last()->lcontinue; }
  // The scope whose code this is: a comprehension's is the enclosing one's.
  PycScope *code_scope() {
    int i = scope_stack.n - 1;
    while (i > 0 && scope_stack[i]->inline_scope) i--;
    return scope_stack[i];
  }
  Label *&lreturn() { return code_scope()->lreturn; }
  Label *&lyield() { return scope_stack.last()->lyield; }
  bool in_class() { return (cls() && scope_stack.last()->in == cls()); }

  void init();
  PycCompiler() { init(); }

  // --- PycCallbacks overrides ---
  void finalize_functions();
  Sym *new_Sym(cchar *name = 0);
  Fun *default_wrapper(Fun *, Vec<MPosition *> &defaults, IFAAST *call_site = nullptr);
  Fun *signature_wrapper(Fun *, int npositional, Vec<cchar *> &keywords, IFAAST *call_site = nullptr);
  bool has_call_site_default(Fun *);
  Fun *unpack_wrapper(Fun *, int star_at, int arity, Vec<cchar *> &names, IFAAST *call_site = nullptr);
  Fun *order_wrapper(Fun *, Map<MPosition *, MPosition *> &substitutions);
  bool reanalyze(Vec<ATypeViolation *> &type_violations);
  bool retract_derived_state();  // issues/128 step 2
  bool c_codegen_pre_file(FILE *);
  // issue 011/050 (Tier 3a: native can_raise inside FA's own fixed
  // point). See ifa.h's declaration for the general contract; see
  // this method's definition (python_ifa_sym.cc) for the specific
  // __pyc_exc__ pattern it recognizes.
  cchar *class_display_name(Sym *s);
  AType *provably_constant_isinstance(AVar *operand_av, EntrySet *es, PNode *send_pnode);
  bool resumes_generator(Fun *f) override;
  // ifa/issues/050 (3b, stage 1): resolve a load from a module-level data
  // cell to the single store it provably sees. See ifa.h's declaration
  // for the contract, python_ifa_sym.cc for the rule.
  AType *provably_constant_load(AVar *src_av, EntrySet *es, PNode *move_pnode, AVar **out_src = nullptr);

  // --- Entry point ---
  int run(Vec<PycModule *> &mods);
};

// -- Inline helpers (each TU gets its own copy) --

static inline char *read_file_to_string(cchar *fn, uint64 n = 0, int *pfd = 0) {
#ifndef O_NOATIME
#define O_NOATIME 0
#endif
  int fd = open(fn, O_RDONLY | O_NOATIME, 00660);
  if (fd < 0) fprintf(stderr, "unable to open: %s\n", fn);
  assert(fd > 0);
  if (!n) {
    n = (uint64)::lseek(fd, 0, SEEK_END);
    ::lseek(fd, 0, SEEK_SET);
  }
  char *m = (char *)MALLOC(n + 1);
  m[n] = 0;
  ssize_t nn = ::read(fd, m, n);
  if (nn != (ssize_t)n) perror("read");
  if (pfd) *pfd = fd;
  return m;
}

static inline PycAST *getAST(PyDAST *n, PycCompiler &ctx) {
  PycAST *ast = pydmap.get(n);
  if (ast) return ast;
  ast = new PycAST;
  ast->filename = n->filename ? n->filename : ctx.filename;
  ast->is_builtin = ctx.is_builtin();
  ast->xpyd = n;
  pydmap.put(n, ast);
  return ast;
}

static inline PycAST *getAST(PyDAST *n, PycAST *a) {
  PycAST *ast = pydmap.get(n);
  if (ast) return ast;
  ast = new PycAST;
  ast->filename = a->filename;
  ast->is_builtin = a->is_builtin;
  ast->xpyd = n;
  pydmap.put(n, ast);
  return ast;
}


// Scope classification
enum PYC_SCOPINGS { PYC_USE, PYC_LOCAL, PYC_GLOBAL, PYC_NONLOCAL };

// Scope marking constants (used in find_PycSymbol and build_syms)
#define EXPLICITLY_MARKED 1
#define IMPLICITLY_MARKED 2
#define GLOBAL_USE ((PycSymbol *)(intptr_t)1)
#define NONLOCAL_USE ((PycSymbol *)(intptr_t)2)
#define GLOBAL_DEF ((PycSymbol *)(intptr_t)3)
#define NONLOCAL_DEF ((PycSymbol *)(intptr_t)4)
#define MARKED(_x) (((uintptr_t)(_x)) < 5)

// -- Cross-file function declarations --

// From python_ifa_util.cc:
cchar *cannonicalize_string(cchar *s);
bool decorator_name_is(cchar *s, cchar *want);
bool pyc_is_setter_name(cchar *name);   // issues/188 (python_ifa_main.cc)
void pyc_add_setter_name(cchar *name);
void pyc_add_property_name(cchar *name);
void pyc_ffi_bind_exports(PycCompiler &ctx);  // issues/188 item 1 (python_ifa_ctypes.cc)
bool pyc_is_deleter_name(cchar *name);  // issues/007
bool pyc_has_property_names();
bool pyc_uses_notimplemented();  // issues/228 (python_ifa_main.cc)
Sym *pyc_notimplemented_value(PycCompiler &ctx);  // (python_ifa_build_if1.cc)
bool pyc_is_real_property_name(cchar *name);  // a property somewhere, not only a class attribute
bool pyc_is_property_name(cchar *name);  // issues/171 #13 (python_ifa_main.cc)
bool pyc_is_class_attr_name(cchar *name);
// ifa/185: dispatch constraints on a formal of a GENERATED method, keyed on
// the parameter's PyDAST. Python annotations are dropped by the grammar, so
// the tuple-method generator (python_ifa_main.cc) records them here and
// gen_fun_pyda applies them to the formal's Sym. `arity` is
// Sym::dispatch_arity's value (-1 none); `class_typed` constrains the formal
// to the enclosing class, as `self` always is.
struct PycFormalDispatch {
  int arity;
  bool class_typed;
  bool slice_typed;  // to `slice` (inject_slice_key_methods)
};
PycFormalDispatch *pyc_formal_dispatch(PyDAST *param);  // python_ifa_main.cc

// From python_ifa_sym.cc:
PycSymbol *new_PycSymbol(cchar *name);
PycSymbol *new_PycSymbol(cchar *name, PycCompiler &ctx);
Sym *new_base_instance(Sym *c, PycAST *ast);
void build_builtin_symbols();
Sym *new_sym(cchar *name = 0, int global = 0);
Sym *new_sym(PycAST *ast, int global = 0);
Sym *new_sym(PycAST *ast, cchar *name, int global = 0);
Sym *new_global(PycAST *ast, cchar *name = 0);
Sym *new_fun(PycAST *ast, Sym *fun = 0);
void enter_scope(PycCompiler &ctx, Sym *in = 0);
void enter_scope(PyDAST *n, PycCompiler &ctx, Sym *in = 0);
void exit_scope(PycCompiler &ctx);
PycSymbol *find_PycSymbol(PycCompiler &ctx, cchar *name, int *level = 0, int *type = 0);
PycSymbol *make_PycSymbol(PycCompiler &ctx, cchar *n, PYC_SCOPINGS scoping);
// issues/107: end-of-module check for names used but never bound.
int report_undefined_names(PycCompiler &ctx);
// issues/113: report accumulated import failures; call before
// report_undefined_names so a bad import is blamed on the import.
int report_import_errors(PycCompiler &ctx);
// issues/196: a function-local `from M import name` while M is still being
// built (a circular import) creates name's symbol in M ahead of M's own
// binding. note_module_binding records that M bound it;
// check_forward_imports reports, as an import error, each M never bound.
void note_module_binding(PycSymbol *s);
void check_forward_imports(PycCompiler &ctx);

// From python_ifa_build_syms.cc:
PycModule *get_module(cchar *name, PycCompiler &ctx);
// `M.attr` where M is a module marker (`Sym::is_module`): the member's Sym,
// or null when M is not a module or has no such name.
Sym *pyc_module_member(Sym *mod, cchar *attr, PycCompiler &ctx);
// issues/113: PEP 328 -- turn a dot-prefixed relative module name into
// an absolute dotted one, against the importing module's package.
cchar *resolve_relative_module(cchar *mod, PycCompiler &ctx);
// Parse every module reachable by import from mods[1..] ahead of
// build_syms (ASTs appended to `out`, and reused by import_file).
// python_ifa_ctypes.cc: lower the static ctypes subset to pyc Python plus a C
// shim, before build_syms. pyc_ffi_shim is the shim's text, or null.
void lower_ctypes(Vec<PycModule *> &mods, Vec<PyDAST *> &imported);
bool mentions_name(PyDAST *n, cchar *name);  // python_ifa_main.cc
void lower_typing_and_dataclasses(Vec<PycModule *> &mods, Vec<PyDAST *> &imported);  // issues/195
// The abstract methods a class cannot be instantiated with (issues/207).
void pyc_abstract_methods(PyDAST *cdef, Sym *cls, Vec<Sym *> &mro, Vec<cchar *> &out);
std::string pyc_abstract_message(Sym *cls, Vec<cchar *> &abstract);
void pyc_dataclass_check(PycCompiler &ctx);  // issues/195, after build_syms
void pyc_enum_check(PycCompiler &ctx);       // issues/208, after build_syms
extern cchar *pyc_ffi_shim;
void prescan_imported_modules(Vec<PycModule *> &mods, Vec<cchar *> &roots, Vec<PyDAST *> &out);
void prescan_added_imports(Vec<PycModule *> &mods, Vec<PyDAST *> &imported, Vec<cchar *> &roots, Vec<PyDAST *> &out);
int build_syms(PycModule *x, PycCompiler &ctx);
void scope_sym(PycCompiler &ctx, Sym *sym, cchar *name = 0);
Sym *make_string(cchar *s, int len = -1);
Sym *make_bytes(cchar *s, int len = -1);
void call_method(Code **code, PycAST *ast, Sym *o, Sym *m, Sym *r, int n, ...);
Sym *make_symbol(cchar *name);
// pyda path (from python_ifa_build_syms.cc):
void get_syms_args_pyda(PycAST *ast, PyDAST *varargslist, Vec<Sym *> &has, PycCompiler &ctx);
int param_indices_pyda(PyDAST *varargslist, Vec<int> &index);
// issues/182: a new dict {names[i]: vals[i]}, the value of a `**kw` formal.
Sym *emit_kwargs_dict(PycCompiler &ctx, PycAST *ast, Code **code, Vec<cchar *> &names, Vec<Sym *> &vals);
void gen_fun_pyda(PyDAST *n, PycAST *ast, PycCompiler &ctx);
void gen_lambda_pyda(PyDAST *n, PycAST *ast, PycCompiler &ctx);
void gen_class_pyda(PyDAST *n, PycAST *ast, PycCompiler &ctx, char *vector_size = nullptr, bool derive_compare = false);
// issues/169: the value of `s` as read in `scope` -- `s` itself, or the
// captured copy a local class's body or method, or a closure carrier,
// reads instead -- emitting any read into `code`.
Sym *pyc_read_captured(PycScope *scope, Sym *s, Code **code, PycAST *ast, PycCompiler &ctx);
// The hidden prototype field a local class keeps captured `s` in.
cchar *local_class_cap_field(Sym *s);
// Symbol-table pass entry point, exposed so python_ifa_build_if1.cc can run
// it over freshly-parsed expression ASTs that never went through the
// whole-module build_syms pass (f-string interpolation sub-expressions).
int build_syms_pyda(PyDAST *n, PycCompiler &ctx);
// issue 011: per-callee can-raise gating -- computes Sym::can_raise
// (ifa/if1/sym.h) for every function found across `mods`. Run once
// over the builtin module (ast_to_if1_baseline) and once over user
// modules (ast_to_if1_extend); see its definition for why the split.
void compute_can_raise(Vec<PycModule *> &mods, PycCompiler &ctx);
// issues/196: functions that never return normally (pyc_no_return_funs).
void compute_no_return(Vec<PycModule *> &mods, PycCompiler &ctx);
// issues/011/049: call once, from ast_to_if1_baseline, after the
// builtin module's own build_if1 has run (Sym::direct_raise needs
// PY_raise_stmt to have been walked) -- collects every builtin
// method/function name whose OWN body directly raises, for
// user_code_reaches_raise's method-call-by-name matching below. See
// that function's comment (python_ifa_build_syms.cc) for the full
// story.
void collect_builtin_raise_names(PyDAST *builtin_pymod, PycCompiler &ctx);
// issues/219 (python_ifa_unset.cc): the fields each user class sets at
// construction, and whether a read of attribute `name` must be checked.
// issues/262: may the attribute step `power->children[i]`, in function `fn`, be
// of an object that is None, in a program that can catch the AttributeError?
bool pyc_attr_call_may_raise(PyDAST *n);
extern bool pyc_user_text_methods, pyc_user_format_method;  // issues/267
extern bool pyc_user_truth_methods, pyc_user_hash_methods;  // issues/272
bool pyc_protocol_may_raise(PyDAST *n);
bool pyc_is_fstring(PyDAST *n);
extern bool pyc_program_catches;  // does user code catch exceptions?
bool pyc_none_checked_attribute(PyDAST *power, int i, Sym *fn, PycCompiler &ctx);
void compute_construction_set_fields(Vec<PycModule *> &mods, PycCompiler &ctx);
// issues/226 (python_ifa_fieldload.cc): `region` runs after `test`, just
// lowered, came out as `sense`: its reads of a field the test loaded reuse
// that load where nothing can have changed the field. `operands`: the region
// is the later operands of an `and` / `or`, whose truth is taken too.
void compute_stored_fields(Vec<PycModule *> &mods, PycCompiler &ctx);
void pyc_reuse_field_loads(PyDAST *test, bool sense, Vec<PyDAST *> &region, bool operands, PycCompiler &ctx);
// The same for the statements after suite->children[i], an `assert` or an
// `if` whose body always leaves.
void pyc_reuse_field_loads_after(PyDAST *suite, int i, PycCompiler &ctx);
bool pyc_unset_check_name(cchar *name);
// issues/011/049: whole-program precise scan -- true if user code
// (module top level or inside any def/lambda/method) directly raises,
// or calls something whose target directly raises (a plain call
// resolved to a Sym with direct_raise, or a method call whose
// attribute name matches collect_builtin_raise_names's set). Call
// once, after collect_builtin_raise_names, to arm pyc_program_has_raise
// for the ordinary-call-into-a-builtin-raiser gap the 5 AST-shape arms
// in build_syms_pyda don't cover (see this function's definition,
// python_ifa_build_syms.cc, for why Sym::can_raise itself is too
// broad for this).
bool user_code_reaches_raise(Vec<PycModule *> &mods, PycCompiler &ctx);

// From python_ifa_build_if1.cc:
// issues/175: the operator method names an operator node (PY_binop,
// PY_unaryop, PY_augassign, PY_compare) sends -- the same names
// build_if1 lowers it to -- for user_code_reaches_raise.
void pyc_operator_method_names(PyDAST *n, Vec<cchar *> &out);
int build_if1_module_pyda(PyDAST *mod, PycCompiler &ctx, Code **code);

// From python_ifa_main.cc:
void build_module_attributes_if1(PycModule *mod, PycCompiler &ctx, Code **code);
void install_new_fun(Sym *f);
