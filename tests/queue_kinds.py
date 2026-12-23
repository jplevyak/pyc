from queue import PriorityQueue, LifoQueue, SimpleQueue, Queue, Empty
p = PriorityQueue()
for n, t in [(3, "low"), (1, "high"), (2, "mid")]:
    p.put((n, t))
while not p.empty():
    print(p.get())
s = LifoQueue()
for w in "a b c".split(): s.put(w)
print(s.get(), s.get(), s.qsize())
f = SimpleQueue()
f.put(1.5); f.put(2.5)
print(f.get(), f.qsize(), f.empty())
fifo = Queue()
fifo.put("start")
seen = []
graph = {"start": ["x", "y"], "x": ["z"], "y": ["z"], "z": []}
while not fifo.empty():
    node = fifo.get()
    if node in seen: continue
    seen.append(node)
    for m in graph[node]: fifo.put(m)
print(seen)
for box in [Queue(), LifoQueue()]:
    box.put(1); box.put(2)
    print(type(box).__name__, box.get())
