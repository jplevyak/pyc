/* Grammar from Python 3 Grammar/Grammar, converted to dparser */

{
#include "python_parse.h"
#undef D_ParseNode_Globals
#define D_ParseNode_Globals PythonGlobals

#include "ifadefs.h"
#include "ast_to_if1.h"
#include "make_ast.h"
#include "dparse.h"
#include "dparse_tables.h"

extern D_Symbol d_symbols_python[];

  int python_indent(PythonGlobals *pg);
  int python_dedent(PythonGlobals *pg);
  void python_whitespace(struct D_Parser *p, d_loc_t *loc, void **p_globals);
  int py_node_indent(struct D_Parser *p, const char *s);
  int py_next_indent(struct D_Parser *p);
  int py_header_indent(struct D_Parser *p, const char *s);
  int py_suite_deeper(struct D_Parser *p, const char *hdr, D_ParseNode *suite);
  int dparser_python_user_size = sizeof(D_ParseNode_User);
  int dparser_python_globals_size = sizeof(D_ParseNode_Globals);

  int python_scan_nl(d_loc_t *loc, unsigned char *op_assoc, int *op_priority) {
    char *p = loc->s;
    int matched = 0;
    while (1) {
      if (*p == '\r' && p[1] == '\n') { loc->line++; p += 2; matched = 1; continue; }
      if (*p == '\n') { loc->line++; p++; matched = 1; continue; }
      
      char *q = p;
      while (*q == ' ' || *q == '\t') q++;
      if (*q == '\r' && q[1] == '\n') { loc->line++; p = q + 2; continue; }
      if (*q == '\n') { loc->line++; p = q + 1; continue; }
      if (*q == '#') {
        while (*q && *q != '\n') q++;
        p = q;
        continue;
      }
      break;
    }
    if (matched) {
      loc->s = p;
      return 1;
    }
    return 0;
  }
}

${declare longest_match}
${declare subparser single_input}
${declare subparser eval_input}
${declare whitespace python_whitespace}

file_input: (NL | stmt)* {
  $$.ast = new_pyast_collect(PY_module, &$n);
  ((PythonGlobals *)$g)->root_ast = $$.ast;
};

single_input: NL | simple_stmt | compound_stmt NL;
eval_input: testlist NL*;

decorator: '@' dotted_name ( LP arglist? RP )? NL {
  $$.ast = new_pyast_collect(PY_decorator, &$n);
};
decorators: decorator+ {
  $$.ast = new_pyast_collect(PY_suite, &$n);
};
decorated: decorators (classdef | funcdef) {
  $$.ast = new_pyast_collect(PY_decorated, &$n);
};
funcdef: 'def' NAME parameters ('->' test)? ':' suite [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n5)) return -1;
] {
  $$.ast = new_pyast(PY_funcdef, &$n, $1.ast, $2.ast, $5.ast);
};
parameters: LP varargslist? RP {
  $$.ast = new_pyast_collect(PY_parameters, &$n);
};
varargsarg: fpdef '=' test { $$.ast = new_pyast(PY_arg_default, &$n, $0.ast, $2.ast); }
           | fpdef { $$.ast = $0.ast; };
// issues/182: a bare `*` is a PY_star_arg with no child. The parameters
// after either form of `*` are keyword-only.
star_arg: '*' NAME (':' test)? { $$.ast = new_pyast(PY_star_arg, &$n, $1.ast); }
        | '*' { $$.ast = new_pyast(PY_star_arg, &$n); };
dstar_arg: '**' NAME (':' test)? { $$.ast = new_pyast(PY_dstar_arg, &$n, $1.ast); };
varargslist: varargsarg (',' varargsarg)* (',' (star_arg (',' varargsarg)* (',' dstar_arg)? | dstar_arg))? ','? {
  $$.ast = new_pyast_collect(PY_varargslist, &$n);
}
| star_arg (',' varargsarg)* (',' dstar_arg)? ','? {
  $$.ast = new_pyast_collect(PY_varargslist, &$n);
}
| dstar_arg ','? {
  $$.ast = new_pyast_collect(PY_varargslist, &$n);
};
fpdef: NAME (':' test)? {
  $$.ast = $0.ast;
} | LP fplist RP {
  $$.ast = new_pyast_collect(PY_fpdef, &$n);
};
fplist: fpdef (',' fpdef)* ','? {
  $$.ast = new_pyast_collect(PY_fplist, &$n);
};

stmt: simple_stmt | compound_stmt;
simple_stmt: small_stmt (';' small_stmt)* ';'? NL {
  /* If only one small_stmt, pass through; else wrap in suite */
  $$.ast = pass_or_collect(1, PY_suite, &$n, $0.ast);
};
small_stmt: expr_stmt | del_stmt | pass_stmt | flow_stmt | import_stmt | global_stmt | nonlocal_stmt | assert_stmt;

expr_stmt: testlist (augassign testlist | ('=' testlist)*) {
  $$.ast = new_pyast_collect(PY_expr_stmt, &$n);
  if ($$.ast->children.n >= 2 && $$.ast->children.v[1]->kind == PY_augassign)
    $$.ast->kind = PY_augassign;
  else if ($$.ast->children.n >= 2)
    $$.ast->kind = PY_assign;
}
| testlist '=' yield_expr {
  // issues/014: `x = yield foo` -- the RHS-of-assignment form
  // `.send()` delivers into. testlist's own '=' alternative above
  // can't reach this: `testlist` doesn't include yield_expr (mirrors
  // how the grammar already carves out a separate `LP yield_expr RP`
  // alternative in `atom` rather than folding yield_expr into
  // testlist generally). PY_assign's build_if1_pyda/build_syms_pyda
  // handling (python_ifa_build_if1.cc / python_ifa_build_syms.cc) is
  // already fully generic over its value child's kind, so no
  // downstream change was needed once this shape can parse.
  $$.ast = new_pyast(PY_assign, &$n, $0.ast, $2.ast);
}
| testlist ':' test ('=' testlist)? {
  PyDAST *val = dig_pyast(d_get_child(&$n, 3));
  if (val)
    $$.ast = new_pyast(PY_annassign, &$n, $0.ast, $2.ast, val);
  else
    $$.ast = new_pyast(PY_annassign, &$n, $0.ast, $2.ast);
};
augassign: '+='  { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_ADD); }
         | '-='  { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_SUB); }
         | '*='  { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_MUL); }
         | '/='  { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_DIV); }
         | '%='  { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_MOD); }
         | '&='  { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_BITAND); }
         | '|='  { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_BITOR); }
         | '^='  { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_BITXOR); }
         | '<<=' { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_LSHIFT); }
         | '>>=' { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_RSHIFT); }
         | '**=' { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_POW); }
         | '//=' { $$.ast = new_op_ast(PY_augassign, &$n, PY_OP_FLOORDIV); }
         ;
del_stmt: 'del' exprlist {
  $$.ast = new_pyast_collect(PY_del_stmt, &$n);
};
pass_stmt: 'pass' {
  $$.ast = new_pyast(PY_pass_stmt, &$n);
};
flow_stmt: break_stmt | continue_stmt | return_stmt | raise_stmt | yield_stmt;
break_stmt: 'break' {
  $$.ast = new_pyast(PY_break_stmt, &$n);
};
continue_stmt: 'continue' {
  $$.ast = new_pyast(PY_continue_stmt, &$n);
};
return_stmt: 'return' testlist? {
  $$.ast = new_pyast_collect(PY_return_stmt, &$n);
};
raise_stmt: 'raise' (test ('from' test)?)? {
  $$.ast = new_pyast_collect(PY_raise_stmt, &$n);
};
yield_stmt: 'yield' testlist {
  $$.ast = new_pyast_collect(PY_yield_stmt, &$n);
}
| 'yield' 'from' test {
  // issues/014: `yield from EXPR` as a bare statement -- 'from' is
  // already a reserved keyword elsewhere (raise_stmt, import_from),
  // so this alternative is unambiguous against the plain `'yield'
  // testlist` one above (a testlist can't start with the literal
  // token `from`). build_if1_pyda desugars this into a delegation
  // loop over EXPR's own .send()/.__next__() protocol; see
  // PY_yield_from_expr there.
  $$.ast = new_pyast_collect(PY_yield_from_expr, &$n);
};
import_stmt: import_name | import_from;
import_name: 'import' dotted_as_names {
  $$.ast = new_pyast_collect(PY_import_name, &$n);
};
import_from: ('from' import_from_mod
              'import' ('*' | LP import_as_names RP | import_as_names)) {
  $$.ast = new_pyast_collect(PY_import_from, &$n);
};
// issues/113: the module part of `from X import Y` gets its own rule so
// the LEADING DOTS of a relative import survive into the AST. They used
// to be bare tokens outside `dotted_name`, whose str_val is captured
// from its own span, so `from .camera import Camera` arrived as plain
// `camera` and was resolved as an absolute import -- which fails,
// because camera.py is inside the package, not on the search path.
// Capturing the whole span yields `.camera`, and the dot count is what
// PEP 328 resolution needs.
import_from_mod: ('.'* NAME ('.' NAME)* | '.'+) {
  $$.ast = new_pyast(PY_dotted_name, &$n);
  int len = (int)($n.end - $n.start_loc.s);
  $$.ast->str_val = pyast_dupstr($n.start_loc.s, len);
};
import_as_name: NAME ('as' NAME)? {
  $$.ast = new_pyast_collect(PY_import_as_name, &$n);
};
dotted_as_name: dotted_name ('as' NAME)? {
  $$.ast = new_pyast_collect(PY_dotted_as_name, &$n);
};
import_as_names: import_as_name (',' import_as_name)* ','? {
  $$.ast = pass_or_collect(1, PY_testlist, &$n, $0.ast);
};
dotted_as_names: dotted_as_name (',' dotted_as_name)* {
  $$.ast = pass_or_collect(1, PY_testlist, &$n, $0.ast);
};
dotted_name: NAME ('.' NAME)* {
  $$.ast = new_pyast(PY_dotted_name, &$n);
  int len = (int)($n.end - $n.start_loc.s);
  $$.ast->str_val = pyast_dupstr($n.start_loc.s, len);
};
global_stmt: 'global' NAME (',' NAME)* {
  $$.ast = new_pyast_collect(PY_global_stmt, &$n);
};
nonlocal_stmt: 'nonlocal' NAME (',' NAME)* {
  $$.ast = new_pyast_collect(PY_nonlocal_stmt, &$n);
};
assert_stmt: 'assert' test (',' test)? {
  $$.ast = new_pyast_collect(PY_assert_stmt, &$n);
};

compound_stmt: if_stmt | while_stmt | for_stmt | try_stmt | with_stmt | funcdef | classdef | decorated | match_stmt | async_stmt;

async_stmt: async_funcdef | async_for_stmt | async_with_stmt;
async_funcdef: 'async' funcdef { $$.ast = $1.ast; $$.ast->is_async = 1; };
async_for_stmt: 'async' for_stmt { $$.ast = $1.ast; $$.ast->is_async = 1; };
async_with_stmt: 'async' with_stmt { $$.ast = $1.ast; $$.ast->is_async = 1; };
match_stmt: MATCH_KW test ':' NL INDENT case_block+ DEDENT [
  if (py_node_indent(${parser}, d_get_child(&$n5, 0)->start_loc.s) <= py_header_indent(${parser}, $n0.start_loc.s))
    return -1;
] {
  $$.ast = new_pyast_collect(PY_match_stmt, &$n);
};

case_guard: 'if' test {
  $$.ast = new_pyast_collect(PY_case_guard, &$n);
};

// `PATTERN as name` (issues/274). Patterns are parsed as expressions, so
// this is accepted wherever a sub-pattern can stand, and refused outside a
// pattern when names are resolved (python_ifa_build_syms.cc).
as_pattern: test 'as' NAME { $$.ast = new_pyast(PY_as_pattern, &$n, $0.ast, $2.ast); };
pattern_item: testlist_item | as_pattern;
// `case 1, x:` is the sequence pattern `case (1, x):`.
case_pattern: pattern_item (',' pattern_item)* ','? {
  $$.ast = pass_or_collect2(1, 2, PY_tuple, &$n, $0.ast);
};

case_block: CASE_KW case_pattern case_guard? ':' suite [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n4)) return -1;
] {
  $$.ast = new_pyast_collect(PY_case_block, &$n);
};

/* Named clause sub-rules for cleaner AST */
elif_clause: 'elif' test ':' suite [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n3)) return -1;
] {
  $$.ast = new_pyast_collect(PY_elif_clause, &$n);
};
else_clause: 'else' ':' suite [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n2)) return -1;
] {
  $$.ast = new_pyast_collect(PY_else_clause, &$n);
};
except_handler: except_clause ':' suite [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n2)) return -1;
] {
  $$.ast = new_pyast_collect(PY_except_handler, &$n);
};
finally_clause: 'finally' ':' suite [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n2)) return -1;
] {
  $$.ast = new_pyast_collect(PY_finally_clause, &$n);
};

if_stmt: 'if' test ':' suite elif_clause* else_clause? [
  /* Dangling-elif/else guard: a clause belongs to this `if` only if it
     starts at the same column. Without this, GLR happily attaches an
     outer-level elif/else across a DEDENT to the innermost `if` (a
     nested if as the last statement of an arm silently swallows the
     rest of the chain). */
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n3)) return -1;
  int if_ind = py_node_indent(${parser}, $n0.start_loc.s);
  for (int i_ = 0; i_ < d_get_number_of_children(&$n4); i_++)
    if (py_node_indent(${parser}, d_get_child(&$n4, i_)->start_loc.s) != if_ind) return -1;
  if (d_get_number_of_children(&$n5) &&
      py_node_indent(${parser}, d_get_child(&$n5, 0)->start_loc.s) != if_ind) return -1;
] {
  $$.ast = new_pyast_collect(PY_if_stmt, &$n);
};
while_stmt: 'while' test ':' suite else_clause? [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n3)) return -1;
  int w_ind = py_node_indent(${parser}, $n0.start_loc.s);
  if (d_get_number_of_children(&$n4) &&
      py_node_indent(${parser}, d_get_child(&$n4, 0)->start_loc.s) != w_ind) return -1;
] {
  $$.ast = new_pyast_collect(PY_while_stmt, &$n);
};
for_stmt: 'for' exprlist 'in' testlist ':' suite else_clause? [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n5)) return -1;
  int f_ind = py_node_indent(${parser}, $n0.start_loc.s);
  if (d_get_number_of_children(&$n6) &&
      py_node_indent(${parser}, d_get_child(&$n6, 0)->start_loc.s) != f_ind) return -1;
] {
  $$.ast = new_pyast_collect(PY_for_stmt, &$n);
};
/* The same-column guard if/while/for have: an except/else/finally belongs to
   this `try` only if it starts at the try's column. Without it GLR attached
   an outer `if`'s `else` across a two-level DEDENT to a `try` nested in the
   if's arm, as the try's else clause -- `if c: try: x=1 except E: x=2
   else: x=3` ran x=3 after every successful try and never on `not c`
   (rdb's open_log: its log file stayed empty). */
try_stmt: 'try' ':' suite except_handler+ else_clause? finally_clause? [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n2)) return -1;
  int t_ind = py_node_indent(${parser}, $n0.start_loc.s);
  for (int i_ = 0; i_ < d_get_number_of_children(&$n3); i_++)
    if (py_node_indent(${parser}, d_get_child(&$n3, i_)->start_loc.s) != t_ind) return -1;
  if (d_get_number_of_children(&$n4) &&
      py_node_indent(${parser}, d_get_child(&$n4, 0)->start_loc.s) != t_ind) return -1;
  if (d_get_number_of_children(&$n5) &&
      py_node_indent(${parser}, d_get_child(&$n5, 0)->start_loc.s) != t_ind) return -1;
] {
  $$.ast = new_pyast_collect(PY_try_stmt, &$n);
}
        | 'try' ':' suite finally_clause [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n2)) return -1;
  if (py_node_indent(${parser}, $n3.start_loc.s) != py_node_indent(${parser}, $n0.start_loc.s)) return -1;
] {
  $$.ast = new_pyast_collect(PY_try_stmt, &$n);
};
with_stmt: 'with' with_item (',' with_item)*  ':' suite [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n4)) return -1;
] {
  $$.ast = new_pyast_collect(PY_with_stmt, &$n);
};
with_item: test ('as' expr)? {
  $$.ast = new_pyast_collect(PY_with_item, &$n);
};
except_clause: 'except' (test ('as' NAME)?)? {
  $$.ast = new_pyast_collect(PY_except_clause, &$n);
};
suite: simple_stmt
     | NL INDENT suite_cmds DEDENT {
         $$.ast = new_pyast_collect(PY_suite, &$n);
       };

suite_cmds: stmt
          | suite_cmds stmt [
              if (py_node_indent(${parser}, $n0.start_loc.s) != py_node_indent(${parser}, $n1.start_loc.s))
                return -1;
            ]
          ;

test: NAME ':=' test {
    $$.ast = new_pyast(PY_namedexpr_test, &$n, $0.ast, $2.ast);
  }
  | or_test ('if' or_test 'else' test)? {
    $$.ast = pass_or_collect(1, PY_ternary, &$n, $0.ast);
  }
  | lambdef;
or_test: and_test ('or' and_test)* {
  $$.ast = pass_or_collect(1, PY_bool_or, &$n, $0.ast);
};
and_test: not_test ('and' not_test)* {
  $$.ast = pass_or_collect(1, PY_bool_and, &$n, $0.ast);
};
not_test: 'not' not_test {
    $$.ast = new_pyast(PY_bool_not, &$n, $1.ast);
  }
  | comparison;
comparison: expr (comp_op expr)* {
  $$.ast = pass_or_collect(1, PY_compare, &$n, $0.ast);
};
comp_op: '<'       { $$.ast = new_op_ast(PY_cmp_op, &$n, PY_CMP_LT); }
       | '>'       { $$.ast = new_op_ast(PY_cmp_op, &$n, PY_CMP_GT); }
       | '=='      { $$.ast = new_op_ast(PY_cmp_op, &$n, PY_CMP_EQ); }
       | '>='      { $$.ast = new_op_ast(PY_cmp_op, &$n, PY_CMP_GE); }
       | '<='      { $$.ast = new_op_ast(PY_cmp_op, &$n, PY_CMP_LE); }
       | '!='      { $$.ast = new_op_ast(PY_cmp_op, &$n, PY_CMP_NE); }
       | 'in'      { $$.ast = new_op_ast(PY_cmp_op, &$n, PY_CMP_IN); }
       | 'not' 'in'  { $$.ast = new_op_ast(PY_cmp_op, &$n, PY_CMP_NOT_IN); }
       | 'is'      { $$.ast = new_op_ast(PY_cmp_op, &$n, PY_CMP_IS); }
       | 'is' 'not' { $$.ast = new_op_ast(PY_cmp_op, &$n, PY_CMP_IS_NOT); }
       ;
expr:       xor_expr ('|'              xor_expr)* { $$.ast = build_binop_list($0.ast, &$n, op_bitor);  };
xor_expr:  and_expr ('^'              and_expr)* { $$.ast = build_binop_list($0.ast, &$n, op_bitxor); };
and_expr: shift_expr ('&'            shift_expr)* { $$.ast = build_binop_list($0.ast, &$n, op_bitand); };
shift_expr: arith_expr (('<<'|'>>') arith_expr)* { $$.ast = build_binop_list($0.ast, &$n, op_shift);  };
arith_expr:    term (('+'|'-')           term)* { $$.ast = build_binop_list($0.ast, &$n, op_arith);  };
term:        factor (('*'|'/'|'%'|'//') factor)* { $$.ast = build_binop_list($0.ast, &$n, op_term);   };
factor: ('+'|'-'|'~') factor {
    $$.ast = new_pyast(PY_unaryop, &$n);
    char opch = $n.start_loc.s[0];
    $$.ast->op = (opch == '+') ? PY_OP_UADD : (opch == '-') ? PY_OP_USUB : PY_OP_INVERT;
    $$.ast->add($1.ast);
  }
  | 'await' factor {
    $$.ast = new_pyast(PY_await_expr, &$n, $1.ast);
  }
  | power;
power: atom trailer* ('**' factor)* {
  /* Pass through if just an atom with no trailers and no ** */
  $$.ast = pass_or_collect2(1, 2, PY_power, &$n, $0.ast);
};
atom:
    LP (yield_expr|testlist_comp)? RP {
      /* $#==3: LP, optional inner, RP */
      D_ParseNode *q = d_get_child(&$n, 1);
      PyDAST *inner = dig_pyast(q);
      if (!inner)
        $$.ast = new_pyast(PY_tuple, &$n);  /* empty () */
      else
        $$.ast = inner;  /* tuple, genexpr, yield_expr, or single expr */
    }
  | LB listmaker? RB {
      D_ParseNode *q = d_get_child(&$n, 1);
      PyDAST *inner = dig_pyast(q);
      $$.ast = inner ? inner : new_pyast(PY_list, &$n);
    }
  | LC dictorsetmaker? RC {
      D_ParseNode *q = d_get_child(&$n, 1);
      PyDAST *inner = dig_pyast(q);
      $$.ast = inner ? inner : new_pyast(PY_dict, &$n);
    }
  | NAME { $$.ast = $0.ast; }
  | '.' '.' '.' {  // `...`, the object named Ellipsis (issues/207)
      $$.ast = new_pyast(PY_name, &$n);
      $$.ast->str_val = pyast_dupstr("Ellipsis", 8);
    }
  | NUMBER {
      $$.ast = new_pyast(PY_number, &$n);
      int len = (int)($n.end - $n.start_loc.s);
      $$.ast->str_val = pyast_dupstr($n.start_loc.s, len);
    }
  | STRING+ {
      $$.ast = new_pyast(PY_string, &$n);
      int len = (int)($n.end - $n.start_loc.s);
      $$.ast->str_val = pyast_dupstr($n.start_loc.s, len);
    }
  ;
listmaker: test list_for {
    $$.ast = new_pyast(PY_listcomp, &$n, $0.ast, $1.ast);
  }
  // issues/023: testlist_item (test | star_expr, issues/024) instead
  // of a bare test lets a sequence PATTERN's `case [a, *rest]:` parse
  // -- match/case patterns ride this same list-literal grammar (no
  // dedicated pattern grammar exists). This also newly parses `*y`
  // inside an ORDINARY list literal (`[1, *y, 2]`, PEP 448) as a side
  // effect of sharing the rule; build_if1_pyda's PY_list case fails
  // cleanly on a PY_star_expr child there since real literal-unpacking
  // semantics aren't implemented, rather than let it silently
  // miscompile.
  | pattern_item (',' pattern_item)* ','? {
    if (d_get_number_of_children(d_get_child(&$n, 1)) == 0 &&
        d_get_number_of_children(d_get_child(&$n, 2)) == 0) {
      $$.ast = new_pyast(PY_list, &$n, $0.ast);
    } else {
      $$.ast = new_pyast_collect(PY_list, &$n);
    }
  }
  ;
testlist_comp: test comp_for {
    $$.ast = new_pyast(PY_genexpr, &$n, $0.ast, $1.ast);
  }
  // issues/023: same testlist_item reuse as listmaker above, for
  // parenthesized tuple-shaped sequence patterns (`case (a, *rest):`).
  | pattern_item (',' pattern_item)* ','? {
    $$.ast = pass_or_collect2(1, 2, PY_tuple, &$n, $0.ast);  /* single expr → pass through, else tuple */
  }
  ;
lambdef: 'lambda' varargslist? ':' test {
  $$.ast = new_pyast_collect(PY_lambda, &$n);
};
trailer: LP arglist? RP {
    $$.ast = new_pyast_collect(PY_call, &$n);
  }
  | LB subscriptlist RB {
    $$.ast = new_pyast_collect(PY_subscript, &$n);
  }
  | '.' NAME {
    $$.ast = new_pyast(PY_attribute, &$n, $1.ast);  /* the NAME node */
  }
  ;
subscriptlist: subscript (',' subscript)* ','? {
  $$.ast = pass_or_collect(1, PY_subscriptlist, &$n, $0.ast);
};
subscript: test
         | test? ':' test? sliceop? {
             int has_lower = (d_get_number_of_children(d_get_child(&$n, 0)) > 0);
             int has_upper = (d_get_number_of_children(d_get_child(&$n, 2)) > 0);
             $$.ast = new_pyast_collect(PY_slice, &$n);
             $$.ast->is_int = 1;
             $$.ast->int_val = has_lower | (has_upper << 1);
           }
         ;
sliceop: ':' test? {
  $$.ast = new_pyast_collect(PY_slice, &$n);
};
exprlist: expr (',' expr)* ','? {
  $$.ast = pass_or_collect(1, PY_exprlist, &$n, $0.ast);
};
// issues/024: extended iterable unpacking assignment targets
// (`a, *b = [1, 2, 3]`, `*a, b = ...`, `a, *b, c = ...`, PEP 3132).
// star_expr/testlist_item are ONLY reachable through testlist, i.e.
// expr_stmt's target AND value positions (assignment's chained
// `('=' testlist)*` doesn't distinguish target vs. final-value
// syntactically) -- a star as the final RHS value (`x = *a, b`,
// real Python's separate star-tuple-building use) parses but is
// rejected at lowering (build_if1_pyda's PY_star_expr case only
// handles the assignment-target use; issue 024 is scoped to
// targets, matching its own filing).
star_expr: '*' expr {
  $$.ast = new_pyast(PY_star_expr, &$n, $1.ast);
};
testlist_item: test | star_expr;
testlist: testlist_item (',' testlist_item)* ','? {
  $$.ast = pass_or_collect2(1, 2, PY_tuple, &$n, $0.ast);
};
dictorsetmaker:
    test ':' test comp_for {
      $$.ast = new_pyast_collect(PY_dict, &$n);
    }
  // issues/023: (',' dict_rest_arg)? lets a mapping PATTERN's
  // `case {"k": v, **rest}:` parse -- match/case patterns ride this
  // same dict-literal grammar (no dedicated pattern grammar exists).
  // dict_rest_arg (not dstar_arg, whose optional ': test' annotation
  // clause belongs to **kwargs parameters, not this) collects as ONE
  // trailing child; new_pyast_collect's flat DFS otherwise produces
  // alternating key/value pairs, so an ODD total child count signals
  // "last child is the rest capture" to every consumer. This also
  // newly parses `**other` inside an ORDINARY dict literal
  // (`{**other, "k": 1}`, PEP 448) as a side effect of sharing the
  // rule -- build_if1_pyda's PY_dict case fails cleanly on a trailing
  // PY_dstar_arg there since real dict-merge-literal semantics aren't
  // implemented.
  | test ':' (test | as_pattern) (',' test ':' (test | as_pattern))* (',' dict_rest_arg)? ','? {
      $$.ast = new_pyast_collect(PY_dict, &$n);
    }
  // issues/023: bare `case {**rest}:` -- no explicit keys at all.
  | dict_rest_arg ','? {
      $$.ast = new_pyast_collect(PY_dict, &$n);
    }
  | test comp_for {
      $$.ast = new_pyast(PY_set, &$n, $0.ast, $1.ast);
    }
  | test (',' test)* ','? {
      $$.ast = new_pyast_collect(PY_set, &$n);
    }
  ;
dict_rest_arg: '**' NAME { $$.ast = new_pyast(PY_dstar_arg, &$n, $1.ast); };

// A keyword in a class's bases (`metaclass=ABCMeta`) is a PY_keyword_arg
// among them; python_ifa_dataclass.cc's lower_abc consumes it or refuses it.
class_arg: test | star_expr | NAME '=' test {
  $$.ast = new_pyast(PY_keyword_arg, &$n, $0.ast, $2.ast);
};
class_args: class_arg (',' class_arg)* ','? {
  $$.ast = pass_or_collect2(1, 2, PY_tuple, &$n, $0.ast);
};
classdef: 'class' NAME (LP class_args? RP)? ':' suite [
  if (!py_suite_deeper(${parser}, $n0.start_loc.s, &$n4)) return -1;
] {
  $$.ast = new_pyast_collect(PY_classdef, &$n);
};

arglist: (argument ',')* (argument ','?
             | call_star_arg (',' argument)* (',' call_dstar_arg)?
             | call_dstar_arg) {
  $$.ast = new_pyast_collect(PY_arglist, &$n);
};
// issues/182: `f(*t)` and `f(**d)`. Unmarked, the operand was collected as
// one more positional argument.
call_star_arg: '*' test { $$.ast = new_pyast(PY_star_arg, &$n, $1.ast); };
call_dstar_arg: '**' test { $$.ast = new_pyast(PY_dstar_arg, &$n, $1.ast); };
argument: test comp_for? {
    /* positional or with comp_for (generator in call) */
    $$.ast = pass_or_collect(1, PY_genexpr, &$n, $0.ast);
  }
  | as_pattern
  | test '=' (test | as_pattern) {
    $$.ast = new_pyast(PY_keyword_arg, &$n, $0.ast, dig_pyast(d_get_child(&$n, 2)));
  }
  ;

list_iter: list_for | list_if;
list_for: 'for' exprlist 'in' testlist list_iter? {
  $$.ast = new_pyast_collect(PY_list_for, &$n);
};
list_if: 'if' test list_iter? {
  $$.ast = new_pyast_collect(PY_list_if, &$n);
};

comp_iter: comp_for | comp_if;
comp_for: 'for' exprlist 'in' or_test comp_iter? {
  $$.ast = new_pyast_collect(PY_comp_for, &$n);
};
comp_if: 'if' or_test comp_iter? {
  $$.ast = new_pyast_collect(PY_comp_if, &$n);
};

encoding_decl: NAME;
yield_expr: 'yield' testlist? {
  $$.ast = new_pyast_collect(PY_yield_expr, &$n);
}
| 'yield' 'from' test {
  // issues/014: `x = yield from EXPR` / `(yield from EXPR)` -- see
  // yield_stmt's identical alternative above for the bare-statement
  // form and PY_yield_from_expr's build_if1_pyda case for the
  // delegation-loop desugaring both forms share.
  $$.ast = new_pyast_collect(PY_yield_from_expr, &$n);
};


/* additional material from http://www.python.org/doc/current/ref/grammar.txt */

NL: ${scan python_scan_nl};
INDENT: [ if (!python_indent((PythonGlobals *)$g)) return -1; ] ;
DEDENT: [ if (!python_dedent((PythonGlobals *)$g)) return -1; ] ;
MATCH_KW: "[a-zA-Z_][a-zA-Z0-9_]*" $term -1 [ if ($n.end - $n.start_loc.s != 5 || strncmp($n.start_loc.s, "match", 5)) return -1; ] {
  $$.ast = new_pyast(PY_match_kw, &$n);
  $$.ast->str_val = pyast_dupstr($n.start_loc.s, 5);
};

CASE_KW: "[a-zA-Z_][a-zA-Z0-9_]*" $term -1 [ if ($n.end - $n.start_loc.s != 4 || strncmp($n.start_loc.s, "case", 4)) return -1; ] {
  $$.ast = new_pyast(PY_case_kw, &$n);
  $$.ast->str_val = pyast_dupstr($n.start_loc.s, 4);
};

NAME: "[a-zA-Z_][a-zA-Z0-9_]*" $term -1 {
  $$.ast = new_pyast(PY_name, &$n);
  int len = (int)($n.end - $n.start_loc.s);
  $$.ast->str_val = pyast_dupstr($n.start_loc.s, len);
};
STRING ::= stringprefix?(shortstring | longstring);
shortstring ::= "'" shortstringsingleitem* "'"
| '"' shortstringdoubleitem* '"';
longstring ::= "'''" longsingleitem* "'''"
| '"""' longdoubleitem* '"""';
shortstringsingleitem ::= shortstringsinglechar | escapeseq;
shortstringdoubleitem ::= shortstringdoublechar | escapeseq;
/* Triple-string bodies must NOT admit a bare run of three closing
   quotes: the old longstringitem ::= "[^\\]" | escapeseq let the body
   swallow quote characters freely, so two triple-quoted strings in
   one file could ALSO scan as one giant string spanning everything
   between them. GLR carried that scanner ambiguity, and for a
   docstring'd function followed by a deeper-nested docstring'd
   method (timsort / rdb / solitaire / plcfrs's shape) the bogus scan
   won and the file failed to parse (issue 025 bucket D). Standard
   triple-string lexing instead: body chars exclude the quote; a
   1- or 2-quote run is allowed only when followed by a non-quote
   (or escape), so the first quote-triple always terminates. */
longsingleitem ::= longsinglechar | escapeseq
| "'" longsinglechar | "'" escapeseq
| "''" longsinglechar | "''" escapeseq;
longdoubleitem ::= longdoublechar | escapeseq
| "\"" longdoublechar | "\"" escapeseq
| "\"\"" longdoublechar | "\"\"" escapeseq;
shortstringsinglechar ::= "[^\\\n\']";
shortstringdoublechar ::= "[^\\\n\"]";
longsinglechar ::= "[^\\\']";
longdoublechar ::= "[^\\\"]";
stringprefix ::= 'r' | 'R' | 'u' | 'U'
               | 'b' | 'B' | 'br' | 'bR' | 'Br' | 'BR' | 'rb' | 'rB' | 'Rb' | 'RB'
               | 'f' | 'F' | 'fr' | 'fR' | 'Fr' | 'FR' | 'rf' | 'rF' | 'Rf' | 'RF';
escapeseq ::= "\\[^]";
/* Exponent sign: use the character class [-+], not (\+|-) -- DParser's
   regex engine does not honor the \+ escape inside a group, so `1e+00`
   failed to scan while `1e-00` worked (issue 025, nbody). */
NUMBER: "(0[xX](_?[0-9a-fA-F])+|0[bB](_?[01])+|0[oO](_?[0-7])+|(([0-9](_?[0-9])*)?.[0-9](_?[0-9])*|[0-9](_?[0-9])*.)([eE](\+|-)?[0-9](_?[0-9])*)?|[0-9](_?[0-9])*[eE](\+|-)?[0-9](_?[0-9])*|[0-9](_?[0-9])*)[jJ]?" $term -1;
nonzerodigit ::= "[1-9]";
digit ::= "[0-9]";
octdigit ::= "[0-7]";
hexdigit ::= digit | "[a-fA-F]";
bindigit ::= "[01]";

LP ::= '(' [ ((PythonGlobals *)$g)->implicit_line_joining++; ];
RP ::= ')' [ ((PythonGlobals *)$g)->implicit_line_joining--; ];
LB ::= '[' [ ((PythonGlobals *)$g)->implicit_line_joining++; ];
RB ::= ']' [ ((PythonGlobals *)$g)->implicit_line_joining--; ];
LC ::= '{' [ ((PythonGlobals *)$g)->implicit_line_joining++; ];
RC ::= '}' [ ((PythonGlobals *)$g)->implicit_line_joining--; ];

// Default rule for single RHS non-terminals
_ : {
      if ($# == 1)
        $$.ast = $0.ast;
    };
{

#include "dparse.h"
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

  void python_whitespace(struct D_Parser *parser, d_loc_t *loc, void **p_globals) {
    char *p = loc->s;
    PythonGlobals *pg = (PythonGlobals*)*p_globals;
    int i;
    if (!pg) {
      *p_globals = (void**)(pg = (PythonGlobals*)malloc(sizeof(PythonGlobals)));
      memset(pg, 0, sizeof(*pg));
      pg->current_indent = &pg->indent_stack[2];
    }
    if (parser->loc.s == p)
      i = 0;
    else
      i = p[-1] == '\n' ? 0 : -1;
    while (1) {
      switch (*p) {
        case '#': p++; while (*p && *p != '\n') p++; break;
        case ' ': p++; if (i >= 0) i++; break;
        case '\t': p++; if (i >= 0) i = (i + 7) & ~7; break;
        case '\\': 
          if (p[1] == '\n') { loc->line++; p += 2; break; }
          if (p[1] == '\r' && p[2] == '\n') { loc->line++; p += 3; break; }
          goto Ldone;
        case '\n':
          if (pg->implicit_line_joining) { loc->line++; p++; i = 0; break; }
          goto Ldone;
        case '\r':
          if (p[1] == '\n' && pg->implicit_line_joining) { loc->line++; p += 2; i = 0; break; }
          goto Ldone;
        default: goto Ldone;
      }
    }
Ldone:;
      if (i >= 0 && !pg->implicit_line_joining && *p != '\n')
        if (i != pg->current_indent[-1]) {
          // Pushes are definitive (scanner), pops are speculative
          // (python_indent/python_dedent reduction code), so
          // discarded GLR branches leak entries -- the tape's
          // high-water mark scales with file size. Overflow used to
          // scribble past the struct and SIGSEGV a few thousand
          // derefs later (othello3.py, 23k lines, at the old 1024
          // size); fail with a real message instead.
          if (pg->current_indent >= &pg->indent_stack[sizeof(pg->indent_stack) / sizeof(pg->indent_stack[0])])
            fail("parse error line %d: indent tracking stack overflow (file too large/complex for indent_stack, "
                 "see python_parse.h)", loc->line);
          *pg->current_indent++ = i;
        }
      loc->s = p;
  }

  int py_node_indent(struct D_Parser *p, const char *s) {
    if (!s) return -1;
    const char *x = s - 1;
    while (*x == ' ' || *x == '\t') x--;
    if (*x != '\n') return -1;
    x++;
    int i = 0;
    while (x < s) {
      if (*x == ' ') i++;
      else if (*x == '\t') i = (i + 7) & ~7;
      x++;
    }
    return i;
  }

  /* The indent of the line a compound statement's header starts on. `s`
     is its keyword, which begins a line except after `async`. -1 if
     unknown. */
  int py_header_indent(struct D_Parser *p, const char *s) {
    int i = py_node_indent(p, s);
    if (i >= 0 || !s) return i;
    const char *x = s - 1;
    while (*x == ' ' || *x == '\t') x--;
    if (!strncmp(x - 4, "async", 5)) return py_node_indent(p, x - 4);
    return -1;
  }

  /* issues/106: an indented suite must be indented DEEPER than its
     header. INDENT alone cannot tell: it only asks whether the indent
     stack's top exceeds the entry below it, which inside any block is
     already true of the enclosing block's own push -- so `if x:` followed
     by a line at the SAME column parsed as an `if` with that line as its
     body. A one-line suite (`if x: pass`) has no indent to check. */
  int py_suite_deeper(struct D_Parser *p, const char *hdr, D_ParseNode *suite) {
    if (d_get_number_of_children(suite) != 4) return 1;
    int h = py_header_indent(p, hdr);
    if (h < 0) return 1;
    return py_node_indent(p, d_get_child(suite, 2)->start_loc.s) > h;
  }

  int py_next_indent(struct D_Parser *p) {
    if (!p->loc.s) return -1;
    return py_node_indent(p, p->loc.s);
  }

  int python_indent(PythonGlobals *pg) {
    if (pg) {
      if (pg->current_indent[-1] > pg->current_indent[-2])
        return 1;
      if (pg->current_indent[-1] && pg->current_indent[-1] == pg->current_indent[-2] &&
          pg->current_indent[-2] > pg->current_indent[-3]) {
        pg->current_indent--;
        return 1;
      }
    }
    return 0;
  }

  int python_dedent(PythonGlobals *pg) {
    int x;
    if (pg && pg->current_indent[-1] < pg->current_indent[-2]) {
      pg->current_indent--;
      x = pg->current_indent[-1] = pg->current_indent[0];
      while (x == pg->current_indent[-2] && pg->current_indent > &pg->indent_stack[2])
        pg->current_indent--;
      return 1;
    }
    return 0;
  }

  /* ---- Helper functions for grammar actions ---- */

  static char *pyast_dupstr(const char *s, int len) {
    char *r = (char *)GC_MALLOC(len + 1);
    memcpy(r, s, len);
    r[len] = 0;
    return r;
  }

  template <typename... Args>
  static PyDAST *new_pyast(PyASTKind kind, D_ParseNode *pn, Args... children) {
    PyDAST *n = new PyDAST();
    n->kind = kind;
    n->filename = pn->start_loc.pathname;
    n->line = pn->start_loc.line;
    n->col = pn->start_loc.col;
    (n->add(children), ...);
    return n;
  }

  /* Collect all non-null user.ast nodes from descendants of pn's children */
  static void dig_collect(PyDAST *parent, D_ParseNode *pn) {
    for (int i = 0; i < d_get_number_of_children(pn); i++) {
      D_ParseNode *c = d_get_child(pn, i);
      if (c->user.ast)
        parent->add(c->user.ast);
      else
        dig_collect(parent, c);
    }
  }

  static PyDAST *new_pyast_collect(PyASTKind kind, D_ParseNode *pn) {
    PyDAST *n = new_pyast(kind, pn);
    dig_collect(n, pn);
    return n;
  }

  // Pass through 'pass' if list-child at child_idx is empty, else collect into kind
  static PyDAST *pass_or_collect(int child_idx, PyASTKind kind, D_ParseNode *pn, PyDAST *pass) {
    return (d_get_number_of_children(d_get_child(pn, child_idx)) == 0)
      ? pass : new_pyast_collect(kind, pn);
  }
  // Same but both list-children at ci1 and ci2 must be empty to pass through
  static PyDAST *pass_or_collect2(int ci1, int ci2, PyASTKind kind, D_ParseNode *pn, PyDAST *pass) {
    return (d_get_number_of_children(d_get_child(pn, ci1)) == 0 &&
            d_get_number_of_children(d_get_child(pn, ci2)) == 0)
      ? pass : new_pyast_collect(kind, pn);
  }
  // Create an op-bearing leaf node (augassign or cmp_op)
  static PyDAST *new_op_ast(PyASTKind kind, D_ParseNode *pn, PyOp op) {
    PyDAST *n = new_pyast(kind, pn);
    n->op = op;
    return n;
  }

  /* Find the first non-null user.ast in pn or its descendants (depth-first) */
  static PyDAST *dig_pyast(D_ParseNode *pn) {
    if (pn->user.ast) return pn->user.ast;
    for (int i = 0; i < d_get_number_of_children(pn); i++) {
      PyDAST *a = dig_pyast(d_get_child(pn, i));
      if (a) return a;
    }
    return nullptr;
  }

  // Left-fold binary operator list into a tree of PY_binop nodes
  // op_fn selects the operator from each iteration child node
  static PyDAST *build_binop_list(PyDAST *left, D_ParseNode *pn, PyOp(*op_fn)(D_ParseNode *)) {
    D_ParseNode *list = d_get_child(pn, 1);
    int nc = d_get_number_of_children(list);
    if (nc == 0) return left;
    PyDAST *result = left;
    for (int i = 0; i < nc; i++) {
      D_ParseNode *iter = d_get_child(list, i);
      PyDAST *right = dig_pyast(iter);
      PyDAST *b = new_pyast(PY_binop, iter);
      b->op = op_fn(iter);
      b->add(result); b->add(right);
      result = b;
    }
    return result;
  }
  static PyOp op_bitor(D_ParseNode *)   { return PY_OP_BITOR; }
  static PyOp op_bitxor(D_ParseNode *)  { return PY_OP_BITXOR; }
  static PyOp op_bitand(D_ParseNode *)  { return PY_OP_BITAND; }
  static PyOp op_shift(D_ParseNode *iter) {
    return (iter->start_loc.s[0] == '<') ? PY_OP_LSHIFT : PY_OP_RSHIFT;
  }
  static PyOp op_arith(D_ParseNode *iter) {
    return (iter->start_loc.s[0] == '+') ? PY_OP_ADD : PY_OP_SUB;
  }
  static PyOp op_term(D_ParseNode *iter) {
    const char *op = iter->start_loc.s;
    if (op[0] == '*') return PY_OP_MUL;
    if (op[0] == '/' && op[1] == '/') return PY_OP_FLOORDIV;
    if (op[0] == '/') return PY_OP_DIV;
    return PY_OP_MOD;
  }

  /* Print PyDAST for debugging */
  static const char *pyast_kind_name(PyASTKind k) {
    static const char *names[] = {
      "invalid", "module",
      "funcdef", "classdef", "decorated", "decorator",
      "async_funcdef", "async_for_stmt", "async_with_stmt", "await_expr",
      "suite",
      "expr_stmt", "assign", "augassign",
      "del_stmt", "pass_stmt",
      "return_stmt", "break_stmt", "continue_stmt",
      "raise_stmt", "yield_stmt",
      "import_name", "import_from",
      "import_as_name", "dotted_as_name", "dotted_name",
      "global_stmt", "nonlocal_stmt", "assert_stmt",
      "if_stmt", "elif_clause", "else_clause",
      "while_stmt", "for_stmt",
      "try_stmt", "except_clause", "except_handler", "finally_clause",
      "with_stmt", "with_item",
      "match_stmt", "case_block", "case_guard", "as_pattern", "match_kw", "case_kw",
      "ternary", "bool_or", "bool_and", "bool_not",
      "compare", "cmp_op", "binop", "unaryop",
      "call", "attribute", "subscript", "power",
      "lambda", "yield_expr",
      "namedexpr_test", "annassign",
      "name", "number", "string",
      "tuple", "list", "dict", "set",
      "listcomp", "genexpr",
      "slice",
      "parameters", "varargslist", "fpdef", "fplist",
      "arglist", "keyword_arg", "star_arg", "dstar_arg", "arg_default",
      "testlist", "exprlist",
      "comp_for", "comp_if", "list_for", "list_if",
      "subscriptlist",
      "star_expr",
      "yield_from_expr",
    };
    if (k < 0 || k >= PY_MAX) return "?";
    return names[k];
  }

  void pyast_print(PyDAST *ast, int depth) {
    if (!ast) return;
    for (int i = 0; i < depth; i++) printf("  ");
    printf("%s", pyast_kind_name(ast->kind));
    if (ast->str_val) printf(" '%s'", ast->str_val);
    if (ast->op) printf(" op=%d", ast->op);
    printf(" [%s:%d]\n", ast->filename ? ast->filename : "?", ast->line);
    for (int i = 0; i < ast->children.n; i++)
      pyast_print(ast->children.v[i], depth + 1);
  }

}


