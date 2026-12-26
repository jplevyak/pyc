// SPDX-License-Identifier: BSD-3-Clause
#include "python_ifa_int.h"

/* TODO
   move static variables into an object
   "__bases__" "__class__" "lambda"
   decorators (functions applied to functions)
   division and floor division correctly
   Eq and Is correctly
   exceptions
   __radd__ etc. see __pyc__.py
*/

int scope_id = 0;

// -- Globals --
Map<PyDAST *, PycAST *> pydmap;

#define S(_x) Sym *sym_##_x = 0;
#include "pyc_symbols.h"

cchar *cannonical_self = 0;
// Syms whose ->aspect was set by super()'s lowering and still needs
// the deferred superclass hop in fixup_aspect (deferred because
// dispatch_types isn't built until after if1). Aspects set anywhere
// else -- issue 027's class-qualified static dispatch -- are FINAL
// and deliberately not registered here.
Vec<Sym *> super_aspect_syms;
Vec<Sym *> super_class_aspect_syms;
Vec<Sym *> builtin_functions;
// issue 011: set during build_syms when ANY module contains a
// `raise` statement; gates the post-call pending-exception checks so
// exception-free programs build byte-identical IF1.
bool pyc_program_has_raise = false;

PycCallbacks::~PycCallbacks() {}

// issues/185: `if x:` is `x.__pyc_to_bool__()` (and a user class's
// `__bool__` under it), which keep x's truth; `not x` is `x.__not__()`,
// which inverts it. Any other zero-argument method (`it.__next__()`, a
// loop's `__pyc_more__`) is not a wrapper of the operand's truth.
int PycCallbacks::narrowing_wrapper_polarity(Sym *selector) {
  if (!selector) return 0;
  if (selector == if1_make_symbol(if1, "__not__")) return -1;
  if (selector == if1_make_symbol(if1, "__pyc_to_bool__") || selector == if1_make_symbol(if1, "__bool__")) return 1;
  return 0;
}

PycSymbol::PycSymbol() : filename(0), previous(0) {}

void PycCompiler::init() {
  lineno = -1;
  node = 0;
  mod = package = 0;
  modules = 0;
  search_path = 0;
  module_unhandled = 0;
}

cchar *cannonicalize_string(cchar *s) { return if1_cannonicalize_string(if1, s); }

// True iff a decorator's dotted_name string equals `want`, tolerating
// trailing whitespace (DParser non-terminal str_vals can include it --
// same reason build_import_syms rtrims module names).
bool decorator_name_is(cchar *s, cchar *want) {
  if (!s) return false;
  size_t n = strlen(want);
  if (strncmp(s, want, n)) return false;
  for (cchar *p = s + n; *p; p++)
    if (!isspace((unsigned char)*p)) return false;
  return true;
}

Sym *PycSymbol::clone() { return copy()->sym; }

cchar *PycSymbol::pathname() {
  if (filename) return filename;
  if (sym->ast) return sym->ast->pathname();
  return 0;
}

int PycSymbol::column() {
  PycAST *a = (PycAST *)sym->ast;
  if (!a) return 0;
  if (a->xpyd) return a->xpyd->line;
  return 0;
}

int PycSymbol::line() {
  PycAST *a = (PycAST *)sym->ast;
  if (!a) return 0;
  if (a->xpyd) return a->xpyd->line;
  return 0;
}

int PycSymbol::source_line() {
  if (sym->ast /* && !((PycAST*)sym->ast)->is_builtin */)  // print them all for now
    return line();
  else
    return 0;
}

int PycSymbol::ast_id() { return 0; }

PycAST::PycAST()
    : xpyd(0),
      filename(0),
      parent(0),
      code(0),
      sym(0),
      rval(0),
      closure_cls(0), member_class(nullptr),
      is_builtin(0),
      is_member(0),
      is_object_index(0),
      is_slice(0),
      is_staticmethod(0),
      is_classmethod(0),
      is_metamethod(0) {
  label[0] = label[1] = 0;
}

cchar *PycAST::pathname() { return filename; }

int PycAST::column() {
  if (xpyd) return xpyd->col;
  return 0;
}

int PycAST::line() {
  if (xpyd) return xpyd->line;
  return 0;
}

int PycAST::source_line() {
  if (is_builtin) return 0;
  return line();
}

Sym *PycAST::symbol() {
  if (rval) return rval;
  return sym;
}

IFAAST *PycAST::copy_node(ASTCopyContext *context) {
  PycAST *a = new PycAST(*this);
  if (context)
    for (int i = 0; i < a->pnodes.n; i++) a->pnodes[i] = context->nmap->get(a->pnodes.v[i]);
  return a;
}

IFAAST *PycAST::copy_tree(ASTCopyContext *context) {
  PycAST *a = (PycAST *)copy_node(context);
  for (int i = 0; i < a->children.n; i++) a->children[i] = (PycAST *)a->children.v[i]->copy_tree(context);
  return a;
}

Vec<Fun *> *PycAST::visible_functions(Sym *arg0) {
  Vec<Fun *> *v = 0;
  if (arg0->fun) {
    Fun *f = arg0->fun;
    v = new Vec<Fun *>;
    v->add(f);
    return v;
  }
  return NULL;
}

static void ast_html(PycAST *a, FILE *fp, Fun *f, int indent) {
  Sym *s = a->sym && a->sym->name ? a->sym : a->rval;
  if (a->xpyd) {
    fprintf(fp, "<li>node %s\n", s && s->name ? s->name : "");
  }
  if (a->children.n > 0) fprintf(fp, "<ul>\n");
  for (int i = 0; i < a->children.n; i++) ast_html(a->children[i], fp, f, indent + 1);
  if (a->children.n > 0) fprintf(fp, "</ul>\n");
  fprintf(fp, "</li>\n");
}

void PycAST::html(FILE *fp, Fun *f) { ast_html(this, fp, f, 0); }
