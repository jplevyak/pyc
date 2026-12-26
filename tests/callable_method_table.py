class M:
    def __init__(self): self.log = []
    def start(self): self.log.append("start")
    def stop(self): self.log.append("stop")
    def run(self):
        t = {"start": self.start, "stop": self.stop}
        for k in ["start", "stop", "start"]:
            t[k]()
        return self.log
print(M().run())
