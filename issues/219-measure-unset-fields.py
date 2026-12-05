# Stage 1 of issues/219 B, take 2: a field needs no "set" bit when, on every
# path through the __init__ that runs, it is assigned before self escapes
# and before any read of it. Everything else is tracked.
import ast, sys, os, glob

ALL = object()  # "every field": the state on a path that cannot continue

class St:
    def __init__(self, assigned=frozenset(), escaped=False, dead=False):
        self.a, self.esc, self.dead = assigned, escaped, dead
    def join(self, o):
        if self.dead: return o
        if o.dead: return self
        return St(self.a & o.a, self.esc or o.esc)

class Init:
    def __init__(self, s, classes, cls):
        self.s, self.classes, self.cls = s, classes, cls
        self.safe = set()      # assigned while not escaped
        self.unsafe = set()    # assigned or read when not provably set
        self.inlining = set()
    def uses_self(self, node, st):
        """Does evaluating `node` let self escape? A read self.f of an
        assigned f does not; a read of an unassigned f marks f unsafe."""
        esc = False
        for n in ast.walk(node):
            if isinstance(n, ast.Name) and n.id == self.s:
                esc = True
        # remove the harmless reads
        harmless = 0; total = 0
        for n in ast.walk(node):
            if isinstance(n, ast.Name) and n.id == self.s: total += 1
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == self.s \
               and isinstance(n.ctx, ast.Load):
                # a method call on self escapes; a field read does not
                parent_call = any(isinstance(c, ast.Call) and c.func is n for c in ast.walk(node))
                if parent_call: continue
                harmless += 1
                if n.attr not in st.a: self.unsafe.add(n.attr)
        return total > harmless
    def call_effect(self, v, st):
        # self.m(args) with args not letting self escape: analyse m's body in
        # place (the call graph's answer, approximated by the class's own
        # method of that name for this measurement).
        if isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and isinstance(v.func.value, ast.Name) \
           and v.func.value.id == self.s and not any(self.uses_self(a, st) for a in v.args):
            m = method_of(self.cls, v.func.attr, self.classes)
            key = (self.cls, v.func.attr)
            if m is not None and key not in self.inlining:
                self.inlining.add(key)
                saved = self.s
                self.s = self_name(m)
                end = self.stmts(m.body, St(st.a, st.esc))
                self.s = saved
                self.inlining.discard(key)
                return St(end.a, end.esc) if not end.dead else St(st.a, end.esc)
        return None
    def stmts(self, body, st):
        for x in body:
            if st.dead: return st
            st = self.stmt(x, st)
        return st
    def assign_targets(self, tgts):
        flat = []
        for t in tgts: flat.extend(t.elts if isinstance(t, (ast.Tuple, ast.List)) else [t])
        return flat
    def stmt(self, x, st):
        if isinstance(x, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            tgts = x.targets if isinstance(x, ast.Assign) else [x.target]
            r = self.call_effect(x.value, st) if x.value is not None else None
            if r is not None: st = r
            elif x.value is not None and self.uses_self(x.value, st): st = St(st.a, True)
            if isinstance(x, ast.AugAssign) and isinstance(x.target, ast.Attribute):
                self.uses_self(x.target.value, st)
                if isinstance(x.target.value, ast.Name) and x.target.value.id == self.s and x.target.attr not in st.a:
                    self.unsafe.add(x.target.attr)
            a = set(st.a)
            for t in self.assign_targets(tgts):
                if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == self.s:
                    (self.unsafe if st.esc else self.safe).add(t.attr)
                    a.add(t.attr)
                elif self.uses_self(t, st):
                    st = St(st.a, True)
            return St(frozenset(a), st.esc)
        if isinstance(x, ast.If):
            if self.uses_self(x.test, st): st = St(st.a, True)
            return self.stmts(x.body, st).join(self.stmts(x.orelse, st))
        if isinstance(x, (ast.For, ast.While)):
            hdr = x.iter if isinstance(x, ast.For) else x.test
            if self.uses_self(hdr, st): st = St(st.a, True)
            b = self.stmts(x.body, st)       # body runs zero or more times
            st2 = St(st.a, st.esc or (not b.dead and b.esc))
            return st2.join(self.stmts(x.orelse, st2)) if x.orelse else st2
        if isinstance(x, ast.Raise):
            return St(st.a, st.esc, dead=True)
        if isinstance(x, ast.Return):
            if x.value is not None and self.uses_self(x.value, st): st = St(st.a, True)
            return St(st.a, st.esc, dead=True)  # leaves __init__ early: fields after it unassigned
        if isinstance(x, (ast.Pass,)): return st
        if isinstance(x, ast.Assert):
            if self.uses_self(x.test, st): st = St(st.a, True)
            return st
        if isinstance(x, ast.Expr):
            v = x.value
            if isinstance(v, ast.Constant): return st
            # a base __init__ call: its own safe fields are set before it escapes
            if isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr == '__init__':
                base = None
                f = v.func.value
                if isinstance(f, ast.Name) and f.id in self.classes: base = f.id
                if isinstance(f, ast.Call) and isinstance(f.func, ast.Name) and f.func.id == 'super':
                    bs = self.classes.get(self.cls, {}).get('bases', [])
                    base = bs[0] if bs else None
                if base and not st.esc:
                    bi = init_of(base, self.classes)
                    if bi:
                        sub = Init(self_name(bi), self.classes, base)
                        end = sub.stmts(bi.body, St())
                        self.safe |= sub.safe - sub.unsafe; self.unsafe |= sub.unsafe
                        return St(st.a | (end.a if not end.dead else frozenset()), end.esc)
            r = self.call_effect(v, st)
            if r is not None: return r
            if self.uses_self(v, st): st = St(st.a, True)
            return st
        # try, with, anything else: be conservative, treat as escape and stop crediting
        return St(st.a, True)

def self_name(fn):
    a = fn.args.args
    return a[0].arg if a else None

def method_of(c, name, classes):
    while c in classes:
        m = classes[c]['methods'].get(name)
        if m is not None: return m
        bs = classes[c]['bases']; c = bs[0] if bs else None
    return None

def init_of(c, classes):
    while c in classes:
        if classes[c]['init'] is not None: return classes[c]['init']
        bs = classes[c]['bases']; c = bs[0] if bs else None
    return None

def analyze(path):
    tree = ast.parse(open(path, encoding='utf-8', errors='replace').read())
    classes = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.ClassDef):
            init = next((b for b in n.body if isinstance(b, ast.FunctionDef) and b.name == '__init__'), None)
            attrs = {t.id for b in n.body if isinstance(b, ast.Assign) for t in b.targets if isinstance(t, ast.Name)}
            written = set()
            for fn in n.body:
                if isinstance(fn, ast.FunctionDef):
                    s = self_name(fn)
                    for m in ast.walk(fn):
                        if isinstance(m, ast.Attribute) and isinstance(m.ctx, ast.Store) and isinstance(m.value, ast.Name) and m.value.id == s:
                            written.add(m.attr)
            methods = {b.name: b for b in n.body if isinstance(b, ast.FunctionDef)}
            classes[n.name] = dict(init=init, attrs=attrs, written=written, methods=methods,
                                   bases=[b.id for b in n.bases if isinstance(b, ast.Name)])
    res = []
    for c, d in classes.items():
        init = init_of(c, classes)
        safe = set()
        if init:
            an = Init(self_name(init), classes, c)
            end = an.stmts(init.body, St())
            safe = (an.safe - an.unsafe) & set(end.a)
        attrs = set(d['attrs']); b = d['bases']
        while b and b[0] in classes: attrs |= classes[b[0]]['attrs']; b = classes[b[0]]['bases']
        res.append((c, len(d['written']), sorted(d['written'] - safe - attrs)))
    return res

tot = trk = 0; per = []
for prog in sorted(glob.glob(sys.argv[1] + '/*/')):
    name = os.path.basename(prog.rstrip('/'))
    pt = pf = 0; ex = []
    for f in glob.glob(prog + '*.py'):
        if f.endswith('_check.py'): continue
        try: r = analyze(f)
        except SyntaxError: continue
        for c, nw, tr in r:
            pf += nw; pt += len(tr)
            if tr: ex.append('%s.{%s}' % (c, ','.join(tr[:4]) + (',..' if len(tr) > 4 else '')))
    tot += pf; trk += pt; per.append((name, pf, pt, ex))
print('fields written: %d, tracked: %d (%.0f%%), programs with any tracked: %d of %d' %
      (tot, trk, 100.0 * trk / max(tot, 1), sum(1 for p in per if p[2]), len(per)))
for name, pf, pt, ex in sorted(per, key=lambda p: -p[2])[:16]:
    print('%-16s %3d/%3d  %s' % (name, pt, pf, ' '.join(ex[:3])))
