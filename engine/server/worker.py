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
        threading.Thread(target=self._run, daemon=True).start()

    def submit(self, fn, label="job"):
        self.jobs.put((fn, label))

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
