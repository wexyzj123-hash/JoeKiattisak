"""safety/loginguard.py — ย้ายไป shared/loginguard.py (คงไว้เพื่อ import เดิม)"""
from shared.loginguard import *  # noqa: F401,F403
from shared.loginguard import LoginGuard, MAX_TRIES, WINDOW, LOCK_SECONDS, IP_MAX_TRIES  # noqa: F401
