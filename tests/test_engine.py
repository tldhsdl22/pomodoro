from pomodoro.engine import PomodoroEngine, Phase, Transition, SessionEnd


def make_engine(**kw):
    defaults = dict(work_seconds=2, short_break_seconds=1, long_break_seconds=1)
    defaults.update(kw)
    return PomodoroEngine(**defaults)


def tick_n(e, n):
    """n번 tick하고 마지막 이벤트 반환."""
    event = None
    for _ in range(n):
        event = e.tick()
    return event


def test_tick_decrements_remaining():
    e = make_engine()
    event = e.tick()
    assert e.remaining == 1
    assert event is None


def test_work_transitions_to_short_break():
    e = make_engine(work_seconds=2)
    event = tick_n(e, 2)  # 2초 작업 끝
    assert event == Transition(Phase.WORK, Phase.SHORT_BREAK)
    assert e.phase == Phase.SHORT_BREAK
    assert e.remaining == 1
    assert e.completed_work == 1


def test_break_transitions_to_work():
    e = make_engine(work_seconds=2, short_break_seconds=1)
    tick_n(e, 2)        # 작업 끝 -> 짧은휴식
    event = tick_n(e, 1)  # 휴식 끝 -> 작업
    assert event == Transition(Phase.SHORT_BREAK, Phase.WORK)
    assert e.phase == Phase.WORK


def test_long_break_after_four_work_sessions():
    e = make_engine(work_seconds=1, short_break_seconds=1, long_break_seconds=1,
                    cycles_before_long=4)
    events = []
    for _ in range(7):  # 작업,휴식,작업,휴식,작업,휴식,작업
        events.append(e.tick())
    assert events[-1] == Transition(Phase.WORK, Phase.LONG_BREAK)
    assert e.phase == Phase.LONG_BREAK
    assert e.completed_work == 4


def test_initial_state():
    e = make_engine()
    assert e.phase == Phase.WORK
    assert e.remaining == 2
    assert e.completed_work == 0
    assert e.total_elapsed == 0


def test_session_end_when_total_reached():
    e = make_engine(work_seconds=10, total_seconds=3)
    assert e.tick() is None       # elapsed 1
    assert e.tick() is None       # elapsed 2
    assert e.tick() == SessionEnd()  # elapsed 3 -> 종료


def test_no_session_end_when_total_none():
    e = make_engine(work_seconds=2, total_seconds=None)
    for _ in range(20):
        assert not isinstance(e.tick(), SessionEnd)
