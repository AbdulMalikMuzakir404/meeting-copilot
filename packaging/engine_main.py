"""Entry point of the frozen engine (PyInstaller): same as `python -m engine`."""
import multiprocessing
import sys
import types


def stub_unused_word_timing_deps():
    """mlx-whisper imports numba (+ llvmlite) and scipy at module level only for word-level timestamps, which we
    never request. They are excluded from the build (−150 MB); these stand-ins keep the import working."""
    numba = types.ModuleType("numba")

    def jit(*args, **kwargs):
        return args[0] if args and callable(args[0]) else (lambda f: f)
    numba.jit = numba.njit = jit
    scipy, signal = types.ModuleType("scipy"), types.ModuleType("scipy.signal")

    def unavailable(*_, **__):
        raise RuntimeError("word timestamps are not available in this build")
    signal.medfilt = unavailable
    scipy.signal = signal
    sys.modules.update({"numba": numba, "scipy": scipy, "scipy.signal": signal})


if __name__ == "__main__":
    multiprocessing.freeze_support()
    stub_unused_word_timing_deps()
    from engine.server import main
    main()
