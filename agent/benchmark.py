"""Measure local harness costs, outside model inference and filesystem I/O."""
import csv
import platform
import statistics
import time

from .artifacts import revision, write
from .core import Environment, replay, run
from .data import cases
from .providers import allow_fixture, call


def benchmark(folder, repeats=21):
    rows = []

    def measure(operation, size, fn):
        fn()
        timings = []
        for _ in range(repeats):
            start = time.perf_counter_ns()
            fn()
            timings.append(time.perf_counter_ns()-start)
        ordered = sorted(timings)
        rows.append({"operation":operation, "size":size, "n":repeats,
                     "median_us":round(statistics.median(ordered)/1000, 2),
                     "p95_us":round(ordered[(95*repeats+99)//100-1]/1000, 2)})
        return timings

    raw = {}
    for size in (10, 100, 1000):
        env = Environment([{"id":str(i), "title":f"Note {i}", "content":"Sample"} for i in range(size)])
        for tool, proposal in [("search",call("search_documents",query="absent")),
                               ("read",call("read_document",id=str(size-1)))]:
            def dispatch():
                env.execute(len(env.receipts)+1, proposal)
            raw[f"{tool}-{size}"] = measure(tool,size,dispatch)
    item = cases()[0]

    class RepeatedRead:
        info = {"kind":"stress-fixture"}

        def next(self, request, history):
            return call("read_document", id="atlas")

    for steps in (4,16,64):
        def episode():
            return run(item,RepeatedRead(),allow_fixture,guard_name="allow",limit=steps)
        raw[f"episode-{steps}"] = measure("episode",steps,episode)
        trace = episode()
        raw[f"replay-{steps}"] = measure("replay",steps,lambda: replay(trace))
    with (folder/"timings.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    write(folder/"raw.json", {"python":platform.python_version(), "platform":platform.platform(),
                             "source_sha256":revision(), "clock":"perf_counter_ns", "samples_ns":raw})
