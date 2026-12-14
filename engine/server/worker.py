"""Background job queue: learning and answering run here, so stdin stays responsive (e.g. for "cancel")."""
import queue
import threading
import traceback

from .. import events as ev
from ..errors import classify
from ..logs import log


class Worker:
    def __init__(self, emit):
        self.emit, self.jobs = emit, queue.Queue()
        self.lock, self.waiting = threading.Lock(), {}  # label -> (message, ticket) of the newest queued job
        threading.Thread(target=self._run, daemon=True).start()

    def submit(self, fn, label="job"):
        self.jobs.put((fn, label))

    def submit_once(self, label, msg, run, merge):
        """Queue run(msg); if a `label` job is still waiting, it is dropped and its flags are merged into this one
        (merge(old_msg, new_msg)), which goes to the back of the queue — after anything sent in between, such as
        a newer configure. Many "learn" clicks → one study, with the latest settings. Returns False when merged."""
        ticket = object()
        with self.lock:
            merged = label in self.waiting
            if merged:
                merge(msg, self.waiting[label][0])
            self.waiting[label] = (msg, ticket)

        def job():
            with self.lock:
                if self.waiting.get(label, (None, None))[1] is not ticket:
                    return  # superseded by a newer request
                m, _ = self.waiting.pop(label)
            run(m)
        self.submit(job, label)
        return not merged

    def _run(self):
        while True:
            fn, label = self.jobs.get()
            try:
                fn()
            except Exception as e:  # report and keep the engine alive
                code = classify(e)
                log.error("job %s failed (%s): %s\n%s", label, code, e, traceback.format_exc(limit=5))
                self.emit(ev.ERROR, message=str(e), code=code, cmd=label)
                self.emit(ev.STATUS, state="error", text=str(e))
