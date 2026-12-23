from queue import *
b = Queue(); b.put("s"); print(b.get())
b2 = LifoQueue(); b2.put("s"); print(b2.get())
c = Queue(); c.put(2); print(c.get())
c2 = PriorityQueue(); c2.put(2); print(c2.get())
