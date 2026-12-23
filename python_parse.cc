// SPDX-License-Identifier: BSD-3-Clause
// Python DParser integration: parse Python source files using python.g tables.
#include "defs.h"
#include "python_parse.h"
#include "dparse.h"
#include <string.h>

extern D_ParserTables parser_tables_python;
extern int dparser_python_user_size;
extern int dparser_python_globals_size;
extern void python_whitespace(D_Parser *, d_loc_t *, void **);

static D_Parser *make_python_parser(const char *filename, const char *buf, int len) {
  D_Parser *p = new_D_Parser(&parser_tables_python, dparser_python_user_size);
  p->loc.pathname = (char *)filename;
  p->loc.line = 1;
  p->loc.col = 0;
  p->save_parse_tree = 1;
  p->initial_white_space_fn = (D_WhiteSpaceFn)python_whitespace;
  // About 260 KB, one per parse (each f-string is a parse): off-page, or the
  // collector's large-block warning reaches stderr (DefaultAlloc, defalloc.h).
  // `initial_globals` holds its start.
  PythonGlobals *pg = (PythonGlobals *)DefaultAlloc::alloc(dparser_python_globals_size);
  memset(pg, 0, dparser_python_globals_size);
  pg->current_indent = &pg->indent_stack[2];  // required by python_whitespace
  p->initial_globals = (Globals *)pg;
  return p;
}

// CPython's tokenizer synthesizes a NEWLINE at end of input, so a source
// file whose last line has no '\n' is perfectly legal Python. python.g's
// `file_input: (NL | stmt)*` has no equivalent rule, so DParser reported
// "syntax error after ..." on the FINAL statement and pyc rejected a
// program CPython accepts. dparse_builtin_dir below already appends
// exactly this separator when it concatenates the builtin files; this
// does the same for a single file.
//
// A LEADING sentinel too. The grammar's indent actions (python.g's
// py_node_indent / py_header_indent) find a token's column by scanning
// BACKWARD from it over spaces and tabs to the previous '\n', with no lower
// bound. For a token on the first line, `s - 1` is before the buffer, and
// the scan reads whatever the allocator placed there -- if that happens to
// be spaces or tabs it keeps going, into an unmapped page. That was an
// intermittent pyc SIGSEGV (tonyjpegdecoder in two corpus sweeps, ~1 in 50
// compiles under load), caught with a backtrace in
// inject_tuple_methods -> dparse_python_buf_to_ast -> py_node_indent.
// Every buffer handed to dparse now has a '\n' immediately before it, so
// the scan always stops inside our own allocation. The returned pointer is
// interior to the allocation, which the GC keeps alive.
//
// issues/124: universal newlines (PEP 278), as CPython reads source: "\r\n"
// and a lone "\r" become "\n" before the tokenizer sees them. Without it a
// string literal spanning lines in a CRLF file kept the "\r" -- `len()` one
// larger per line and `==` against "\n" text False, silently. Returns the
// normalized length; `dst` may be `src` (the output never outgrows it).
static int normalize_newlines(char *dst, const char *src, int len) {
  int n = 0;
  for (int i = 0; i < len; i++) {
    if (src[i] == '\r') {
      dst[n++] = '\n';
      if (i + 1 < len && src[i + 1] == '\n') i++;
    } else
      dst[n++] = src[i];
  }
  return n;
}

static char *prepare_parse_buffer(const char *buf, int *len) {
  char *mem = (char *)MALLOC(*len + 4);
  mem[0] = '\n';
  char *copy = mem + 1;
  *len = normalize_newlines(copy, buf, *len);
  bool nl = *len > 0 && copy[*len - 1] == '\n';
  if (!nl) copy[(*len)++] = '\n';
  copy[*len] = 0;
  copy[*len + 1] = 0;
  return copy;
}

int dparse_python_file(const char *filename) {
  char *buf = 0;
  int len = 0;
  // issues/113: `< 0`, not `<= 0`. buf_read returns -1 only when open()
  // fails; a length of 0 is a successful read of an EMPTY file, and it
  // still hands back a NUL-terminated buffer. An empty `__init__.py` is
  // both legal and the common case for a package (minilight's ml/,
  // quameon's jastrow/ and orbital/), and this rejected every one of
  // them with "unable to read".
  if (buf_read(filename, &buf, &len) < 0) {
    fprintf(stderr, "dparse: unable to read '%s'\n", filename);
    return -1;
  }
  buf = prepare_parse_buffer(buf, &len);
  D_Parser *p = make_python_parser(filename, buf, len);
  D_ParseNode *pn = dparse(p, buf, len);
  int ok = pn && !p->syntax_errors;
  if (!ok)
    fprintf(stderr, "dparse: parse error in '%s' near line %d\n", filename, p->loc.line);
  if (pn) free_D_ParseNode(p, pn);
  free_D_Parser(p);
  return ok ? 0 : -1;
}


// A generator expression is lazy (issues/196): CPython compiles
//
//     (ELT for T in A if C for U in B)
//
// as a hidden generator function called on the first iterable, which the
// enclosing scope evaluates:
//
//     def <genexpr>(.0):
//         for T in .0:
//             if C:
//                 for U in B:
//                     yield ELT
//     <genexpr>(A)
//
// The rewrite builds exactly that, so nothing downstream knows about
// generator expressions: the def is an ordinary nested generator (a closure
// carrier if it reads enclosing locals) and the call an ordinary call. The
// PY_genexpr node keeps its place in the tree and becomes [A, def, call].
// A belongs to the enclosing scope (in a class body it reads class
// attributes); the def and the call get an inline scope so the def's name
// binds there, never in the enclosing function or class body. `<genexpr>` and `.0` are CPython's
// own names and no identifier can spell them. Before this a generator
// expression was materialized as a list, which next() could not take and
// which ran the whole loop however little of it the consumer read.
static PyDAST *gx_node(PyASTKind kind, PyDAST *like) {
  PyDAST *n = new PyDAST();
  n->kind = kind;
  n->filename = like->filename;
  n->line = like->line;
  n->col = like->col;
  return n;
}

static PyDAST *gx_name(cchar *s, PyDAST *like) {
  PyDAST *n = gx_node(PY_name, like);
  n->str_val = s;
  return n;
}

static void gx_adopt(PyDAST *p, PyDAST *c) {
  p->children.add(c);
  c->parent = p;
}

// The body for the comprehension clauses from `it` on (a PY_comp_for or
// PY_comp_if, or null for none), ending in `yield ELT`.
static PyDAST *gx_body(PyDAST *it, PyDAST *elt, PyDAST *like) {
  PyDAST *suite = gx_node(PY_suite, like);
  if (!it) {
    PyDAST *y = gx_node(PY_yield_stmt, elt);
    gx_adopt(y, elt);
    gx_adopt(suite, y);
  } else if (it->kind == PY_comp_for) {
    PyDAST *f = gx_node(PY_for_stmt, it);
    gx_adopt(f, it->children[0]);
    gx_adopt(f, it->children[1]);
    gx_adopt(f, gx_body(it->children.n > 2 ? it->children[2] : nullptr, elt, it));
    gx_adopt(suite, f);
  } else {
    PyDAST *i = gx_node(PY_if_stmt, it);
    gx_adopt(i, it->children[0]);
    gx_adopt(i, gx_body(it->children.n > 1 ? it->children[1] : nullptr, elt, it));
    gx_adopt(suite, i);
  }
  return suite;
}

static void rewrite_genexprs(PyDAST *n) {
  if (!n) return;
  for (PyDAST *c : n->children) rewrite_genexprs(c);
  if (n->kind != PY_genexpr || n->children.n != 2 || n->children[1]->kind != PY_comp_for) return;
  PyDAST *elt = n->children[0], *cf = n->children[1];
  cchar *fname = "<genexpr>", *it = ".0";
  PyDAST *outer = gx_node(PY_for_stmt, cf);
  gx_adopt(outer, cf->children[0]);
  gx_adopt(outer, gx_name(it, cf));
  gx_adopt(outer, gx_body(cf->children.n > 2 ? cf->children[2] : nullptr, elt, cf));
  PyDAST *body = gx_node(PY_suite, n);
  gx_adopt(body, outer);
  PyDAST *vargs = gx_node(PY_varargslist, n);
  gx_adopt(vargs, gx_name(it, n));
  PyDAST *params = gx_node(PY_parameters, n);
  gx_adopt(params, vargs);
  PyDAST *def = gx_node(PY_funcdef, n);
  gx_adopt(def, gx_name(fname, n));
  gx_adopt(def, params);
  gx_adopt(def, body);
  // The argument is a placeholder standing for A's value: A itself is the
  // node's first child, built in the enclosing scope (see the comment
  // above), and the placeholder's value is set to A's by build_if1.
  PyDAST *args = gx_node(PY_arglist, n);
  gx_adopt(args, gx_node(PY_invalid, n));
  PyDAST *call = gx_node(PY_call, n);
  gx_adopt(call, args);
  PyDAST *power = gx_node(PY_power, n);
  gx_adopt(power, gx_name(fname, n));
  gx_adopt(power, call);
  PyDAST *a = cf->children[1];
  n->children.clear();
  gx_adopt(n, a);
  gx_adopt(n, def);
  gx_adopt(n, power);
}

static PyDAST *dparse_buf_to_ast_impl(const char *label, char *buf, int len) {
  buf = prepare_parse_buffer(buf, &len);
  D_Parser *p = make_python_parser(label, buf, len);
  dparse(p, buf, len);
  PythonGlobals *pg = (PythonGlobals *)p->initial_globals;
  PyDAST *ast = nullptr;
  if (!p->syntax_errors) {
    ast = pg->root_ast;
    rewrite_genexprs(ast);
  } else
    fprintf(stderr, "dparse: parse error in '%s' near line %d\n", label, p->loc.line);
  free_D_Parser(p);
  return ast;
}

// Every source file the compile reads, for `pyc -x`'s cache manifest: the
// program, its imports, pyc_lib modules and the builtin library.
Vec<cchar *> pyc_source_files;

PyDAST *dparse_python_to_ast(const char *filename) {
  char *buf = 0;
  int len = 0;
  // See dparse_python_file above: 0 is an empty file, not a failure.
  if (buf_read(filename, &buf, &len) < 0) {
    fprintf(stderr, "dparse: unable to read '%s'\n", filename);
    return nullptr;
  }
  pyc_source_files.add(dupstr(filename));
  return dparse_buf_to_ast_impl(filename, buf, len);
}

PyDAST *dparse_python_buf_to_ast(const char *label, const char *buf, int len) {
  // GC-managed copy with trailing NUL padding (dparse's scanner may probe
  // past the nominal content length; mirrors dparse_builtin_dir's buffer
  // preparation below).
  char *copy = (char *)MALLOC(len + 2);
  memcpy(copy, buf, len);
  copy[len] = 0;
  copy[len + 1] = 0;
  return dparse_buf_to_ast_impl(label, copy, len);
}

PyDAST *dparse_builtin_dir(const char *dirname) {
  struct dirent **namelist = nullptr;
  int n = scandir(dirname, &namelist, nullptr, alphasort);
  if (n < 0) {
    fprintf(stderr, "dparse: cannot scan directory '%s'\n", dirname);
    return nullptr;
  }
  // First pass: collect file contents
  Vec<char *> file_bufs;
  Vec<int> file_lens;
  int total = 0;
  for (int i = 0; i < n; i++) {
    const char *name = namelist[i]->d_name;
    int nlen = (int)strlen(name);
    if (nlen < 3 || strcmp(name + nlen - 3, ".py") != 0) continue;
    char path[1024];
    snprintf(path, sizeof(path), "%s/%s", dirname, name);
    char *fbuf = nullptr;
    int flen = 0;
    if (buf_read(path, &fbuf, &flen) > 0) {
      pyc_source_files.add(dupstr(path));  // pyc -x manifest
      flen = normalize_newlines(fbuf, fbuf, flen);  // issues/124
      file_bufs.add(fbuf);
      file_lens.add(flen);
      total += flen + 1;  // +1 for newline separator
    }
  }
  if (!total) return nullptr;
  // Allocate GC-managed buffer (must outlive the AST since nodes reference it)
  // +1 leading '\n' sentinel: see prepare_parse_buffer.
  char *mem = (char *)MALLOC(total + 3);
  mem[0] = '\n';
  char *buf = mem + 1;
  int pos = 0;
  for (int i = 0; i < file_bufs.n; i++) {
    memcpy(buf + pos, file_bufs[i], file_lens[i]);
    pos += file_lens[i];
    if (pos > 0 && buf[pos - 1] != '\n') buf[pos++] = '\n';
  }
  buf[pos] = 0;
  buf[pos + 1] = 0;
  // AST nodes retain this pathname for error reporting (fail.cc's
  // get_file_line re-opens it to print source context). dirname itself is a
  // real directory, not a file -- open()+read() on it fails an assert
  // (EISDIR) the first time a warning inside the concatenated builtin
  // module needs to show source context. Give it a synthetic ".py" name
  // matching the one pyc.cc registers the module under instead.
  char *label = dupstrs(dirname, ".py");
  D_Parser *p = make_python_parser(label, buf, pos);
  dparse(p, buf, pos);
  PythonGlobals *pg = (PythonGlobals *)p->initial_globals;
  PyDAST *ast = nullptr;
  if (!p->syntax_errors)
    ast = pg->root_ast;
  else
    fprintf(stderr, "dparse: parse error in builtin dir '%s' near line %d\n", dirname, p->loc.line);
  free_D_Parser(p);
  return ast;
}
