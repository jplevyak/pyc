# issues/274
import match_class_helper
import match_class_helper as s2
def f(p):
    match p:
        case match_class_helper.P(x=1): return "one"
        case s2.P(x=v): return "x " + str(v)
print(f(match_class_helper.P(1)), f(match_class_helper.P(4)))
match 3:
    case _ as x: print(x)
