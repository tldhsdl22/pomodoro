from pomodoro.engine import PomodoroEngine, Phase


def make_engine(**kw):
    defaults = dict(work_seconds=2, short_break_seconds=1, long_break_seconds=1)
    defaults.update(kw)
    return PomodoroEngine(**defaults)


def test_initial_state():
    e = make_engine()
    assert e.phase == Phase.WORK
    assert e.remaining == 2
    assert e.completed_work == 0
    assert e.total_elapsed == 0
