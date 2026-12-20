"""Cada proceso recibe una grilla cerrada. No abre diarios ni sirve peticiones de la ventana."""
import multiprocessing as mp
import os
import platform
from threading import Thread

import psutil


def _watch(parent):
    parent.join()
    os._exit(1)  # El padre murió o terminó. Solo este hijo, sin acceso de escritura al diario.


def initialize(threads=1, saving=False):
    for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[key] = str(threads)
    if saving:
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 10)
    import joblib
    import numpy
    import pandas
    import scipy
    import sklearn.ensemble
    import sklearn.linear_model
    import threadpoolctl

    threadpoolctl.threadpool_limits(limits=threads)
    if any(p["num_threads"] > threads for p in threadpoolctl.threadpool_info()):
        raise RuntimeError("No se pudo limitar el paralelismo.")
    packages = (numpy, pandas, scipy, sklearn, joblib, threadpoolctl)
    return dict(python=platform.python_version(), **{p.__name__: p.__version__ for p in packages})


def _run(channel, config, project, limits):
    Thread(target=_watch, args=(mp.parent_process(),), daemon=True).start()
    try:
        versions = initialize(limits["threads"], limits["profile"] == "saving")
        from .futures.contract import applies
        if applies(config):
            from .futures.panel import prepare
            from .futures.search import internal, external
        else:
            from .data import prepare
            from .evaluation import internal, external

        panel = prepare(config, project)
        channel.send(("ready", dict(versions=versions, hashes=panel.hashes, clock=panel.clock)))
        while True:
            command = channel.recv()
            if command is None:
                return
            fold, stage, rule = command
            method = internal if stage == "internal" else external
            channel.send(("result", method(panel, fold, rule)))
    except (EOFError, BrokenPipeError):
        pass
    except Exception as exc:
        # Solo los diagnósticos del contrato local deben poder mostrarse en la ventana.
        message = str(exc) if isinstance(exc, ValueError) and not any(c in str(exc) for c in "\\/") else ""
        channel.send(("error", f"{type(exc).__name__} · {message[:250]}" if message else type(exc).__name__))
    finally:
        channel.close()


class Worker:
    def __init__(self, config, project, limits, *, target=_run):
        ctx = mp.get_context("spawn")
        self.pipe, child = ctx.Pipe()
        self.process = ctx.Process(target=target, args=(child, config, project, limits), daemon=True)
        self.process.start()
        child.close()
        self.stats = psutil.Process(self.process.pid)
        self.ready = False
        self.task = None

    def close(self):
        self.pipe.close()
        try:
            if self.process.is_alive():
                self.process.terminate()
        finally:
            self.process.join(2)
            if self.process.is_alive():
                self.process.kill()
                self.process.join()
            self.process.close()
