from dataclasses import dataclass
from enum import Enum


class Phase(Enum):
    WORK = "work"
    SHORT_BREAK = "short_break"
    LONG_BREAK = "long_break"


@dataclass
class Transition:
    from_phase: Phase
    to_phase: Phase


@dataclass
class SessionEnd:
    pass


class PomodoroEngine:
    def __init__(self, work_seconds, short_break_seconds, long_break_seconds,
                 cycles_before_long=4, total_seconds=None):
        self.work_seconds = work_seconds
        self.short_break_seconds = short_break_seconds
        self.long_break_seconds = long_break_seconds
        self.cycles_before_long = cycles_before_long
        self.total_seconds = total_seconds
        self.phase = Phase.WORK
        self.remaining = work_seconds
        self.completed_work = 0
        self.total_elapsed = 0
