from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from uuid import uuid4
import time

class JobQueue:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.jobs = {}
        self.lock = Lock()

    def submit(self, fn, *args, **kwargs):
        jid = uuid4().hex
        self.jobs[jid] = {"state": "queued", "progress": 0, "message": "Queued"}
        def update(fraction, message):
            with self.lock:
                job = self.jobs[jid]
                fraction = max(job["progress"], float(fraction))
                job.update(progress=fraction, message=message)
                if fraction > 0:
                    job["eta_seconds"] = round((time.monotonic()-job["start"])*(1-fraction)/fraction, 1)
        def work():
            with self.lock:
                self.jobs[jid].update(state="running", start=time.monotonic())
            try:
                result = fn(*args, **kwargs, progress=update)
                with self.lock:
                    self.jobs[jid].update(state="completed", progress=1, result=str(result), message="Completed", eta_seconds=0)
            except Exception as exc:
                with self.lock:
                    self.jobs[jid].update(state="failed", message=str(exc))
        future = self.pool.submit(work)
        self.jobs[jid]["future"] = future
        return jid

    def status(self, jid):
        with self.lock:
            if jid not in self.jobs:
                raise KeyError(jid)
            return {k:v for k,v in self.jobs[jid].items() if k not in {"future","start"}}

    def cancel(self, jid):
        with self.lock:
            job = self.jobs[jid]
            if job["future"].cancel():
                job.update(state="cancelled",message="Cancelled before start")
                return True
            return False
