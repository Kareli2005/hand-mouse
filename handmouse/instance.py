"""Only one copy runs; starting a second one toggles pause."""

import fcntl
import os
import signal

from . import config as cfg


def single_instance():
    """Returns the lock file, or None if Hand Mouse already runs (it is then toggled)."""
    lock = open(cfg.LOCK, "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.seek(0)
        pid = lock.read().strip()
        if pid.isdigit():
            os.kill(int(pid), signal.SIGUSR1)
            print("Hand Mouse is already running: toggled pause.")
        lock.close()
        return None
    signal.signal(signal.SIGUSR1, signal.SIG_IGN)     # a second start during startup
    lock.seek(0)
    lock.truncate()
    lock.write(str(os.getpid()))
    lock.flush()
    return lock
