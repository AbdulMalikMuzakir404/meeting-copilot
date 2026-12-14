import numpy as np

from engine.config import SAMPLE_RATE
from engine.speech import Recorder


def test_recorder_keeps_one_second_preroll():
    r = Recorder(preroll=1.0)
    for _ in range(20):
        r.feed(np.ones(1600, np.float32))
    r.start()
    for _ in range(5):
        r.feed(np.ones(1600, np.float32))
    assert len(r.stop()) == int(1.5 * SAMPLE_RATE)
