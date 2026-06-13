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

    def _duration(self, phase):
        return {
            Phase.WORK: self.work_seconds,
            Phase.SHORT_BREAK: self.short_break_seconds,
            Phase.LONG_BREAK: self.long_break_seconds,
        }[phase]

    def tick(self):
        self.remaining -= 1
        self.total_elapsed += 1
        if self.total_seconds is not None and self.total_elapsed >= self.total_seconds:
            return SessionEnd()
        if self.remaining > 0:
            return None
        finished = self.phase
        if finished == Phase.WORK:
            self.completed_work += 1
            if self.completed_work % self.cycles_before_long == 0:
                nxt = Phase.LONG_BREAK
            else:
                nxt = Phase.SHORT_BREAK
        else:
            nxt = Phase.WORK
        self.phase = nxt
        self.remaining = self._duration(nxt)
        return Transition(finished, nxt)
