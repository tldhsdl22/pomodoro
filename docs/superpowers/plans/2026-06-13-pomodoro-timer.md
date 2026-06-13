# 포모도로 타이머 (랩1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 터미널 포모도로 타이머 CLI를 만든다 — 순수 엔진 + IO 드라이버 분리, 자동/수동 전환, 총시간 종료, 소리 토글.

**Architecture:** `PomodoroEngine`(순수 로직, 시간·IO 모름)가 `tick()`마다 단계 전환/세션종료를 계산하고, `cli.py`(드라이버)가 실제 시간·화면·입력·소리를 담당한다. 엔진만 단위테스트(즉시 실행), 드라이버는 수동 스모크 확인.

**Tech Stack:** Python 3, 표준 라이브러리만 (`argparse`, `time`, `enum`, `dataclasses`), 테스트는 `pytest`.

**Spec:** `docs/superpowers/specs/2026-06-13-pomodoro-timer-design.md`

---

## File Structure

| 파일 | 책임 |
|---|---|
| `pomodoro/__init__.py` | 패키지 표식 (빈 파일) |
| `pomodoro/engine.py` | core: `Phase`, `Transition`, `SessionEnd`, `PomodoroEngine` (순수 로직) |
| `pomodoro/cli.py` | driver: argparse, 렌더, 메인 루프, 자동/수동, 소리 |
| `pomodoro/__main__.py` | `python -m pomodoro` 진입점 |
| `tests/test_engine.py` | 엔진 단위테스트 |

엔진은 시간을 **초**로 받는다. CLI가 분→초 변환. 테스트는 작은 초값을 직접 넣어 즉시 실행.

---

### Task 1: 엔진 타입 + 초기 상태

**Files:**
- Create: `pomodoro/__init__.py`
- Create: `pomodoro/engine.py`
- Test: `tests/test_engine.py`

- [ ] **Step 1: 실패 테스트 작성**

`tests/test_engine.py`:
```python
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
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest tests/test_engine.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'pomodoro'` (또는 import 에러)

- [ ] **Step 3: 최소 구현**

`pomodoro/__init__.py`: 빈 파일.

`pomodoro/engine.py`:
```python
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
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest tests/test_engine.py -v`
Expected: PASS (test_initial_state)

- [ ] **Step 5: 커밋**

```bash
git add pomodoro/__init__.py pomodoro/engine.py tests/test_engine.py
git commit -m "feat: 포모도로 엔진 타입 + 초기 상태"
```

---

### Task 2: tick — 카운트다운 + 단계 전환

**Files:**
- Modify: `pomodoro/engine.py`
- Test: `tests/test_engine.py`

- [ ] **Step 1: 실패 테스트 작성** (`tests/test_engine.py`에 추가)

```python
from pomodoro.engine import Transition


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
    # 작업1초/휴식1초 반복. 작업 4회째 끝나면 긴휴식.
    events = []
    for _ in range(7):  # 작업,휴식,작업,휴식,작업,휴식,작업
        events.append(e.tick())
    assert events[-1] == Transition(Phase.WORK, Phase.LONG_BREAK)
    assert e.phase == Phase.LONG_BREAK
    assert e.completed_work == 4
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest tests/test_engine.py -v`
Expected: FAIL — `AttributeError: 'PomodoroEngine' object has no attribute 'tick'`

- [ ] **Step 3: 최소 구현** (`pomodoro/engine.py`의 `PomodoroEngine`에 메서드 추가)

```python
    def _duration(self, phase):
        return {
            Phase.WORK: self.work_seconds,
            Phase.SHORT_BREAK: self.short_break_seconds,
            Phase.LONG_BREAK: self.long_break_seconds,
        }[phase]

    def tick(self):
        self.remaining -= 1
        self.total_elapsed += 1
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
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest tests/test_engine.py -v`
Expected: PASS (5개 테스트 모두)

- [ ] **Step 5: 커밋**

```bash
git add pomodoro/engine.py tests/test_engine.py
git commit -m "feat: tick 카운트다운 + 단계 전환 로직"
```

---

### Task 3: 총시간 종료 (SessionEnd)

**Files:**
- Modify: `pomodoro/engine.py`
- Test: `tests/test_engine.py`

- [ ] **Step 1: 실패 테스트 작성** (`tests/test_engine.py`에 추가)

```python
from pomodoro.engine import SessionEnd


def test_session_end_when_total_reached():
    e = make_engine(work_seconds=10, total_seconds=3)
    assert e.tick() is None       # elapsed 1
    assert e.tick() is None       # elapsed 2
    assert e.tick() == SessionEnd()  # elapsed 3 -> 종료


def test_no_session_end_when_total_none():
    e = make_engine(work_seconds=2, total_seconds=None)
    for _ in range(20):
        assert not isinstance(e.tick(), SessionEnd)
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest tests/test_engine.py -v`
Expected: FAIL — `test_session_end_when_total_reached`에서 `None != SessionEnd()`

- [ ] **Step 3: 최소 구현** — `tick()`에서 `total_elapsed += 1` 바로 다음에 종료 체크 추가

`pomodoro/engine.py`의 `tick()`를 아래로 교체:
```python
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
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest tests/test_engine.py -v`
Expected: PASS (7개 모두)

- [ ] **Step 5: 커밋**

```bash
git add pomodoro/engine.py tests/test_engine.py
git commit -m "feat: 총시간 도달 시 SessionEnd"
```

---

### Task 4: 드라이버 (cli.py)

드라이버는 IO 층이라 단위테스트 안 함. argparse 검증은 `--help`로, 실제 동작은 수동 스모크로 확인.

**Files:**
- Create: `pomodoro/cli.py`

- [ ] **Step 1: cli.py 작성**

`pomodoro/cli.py`:
```python
import argparse
import sys
import time

from pomodoro.engine import PomodoroEngine, Phase, Transition, SessionEnd

RESET = "\033[0m"
COLORS = {
    Phase.WORK: "\033[31m",         # 빨강
    Phase.SHORT_BREAK: "\033[32m",  # 초록
    Phase.LONG_BREAK: "\033[32m",   # 초록
}
LABELS = {
    Phase.WORK: "작업",
    Phase.SHORT_BREAK: "휴식",
    Phase.LONG_BREAK: "긴휴식",
}


def parse_args(argv=None):
    p = argparse.ArgumentParser(prog="pomodoro", description="포모도로 타이머")
    p.add_argument("--work", type=int, default=25, help="작업 분 (기본 25)")
    p.add_argument("--break", dest="short_break", type=int, default=5,
                   help="짧은 휴식 분 (기본 5)")
    p.add_argument("--long-break", type=int, default=15, help="긴 휴식 분 (기본 15)")
    p.add_argument("--total", type=int, default=None, help="총 진행 분 (기본 무제한)")
    p.add_argument("--auto", action="store_true", help="자동 전환 (기본 수동)")
    p.add_argument("--no-sound", action="store_true", help="소리 끄기")
    args = p.parse_args(argv)
    for name, val in (("--work", args.work), ("--break", args.short_break),
                      ("--long-break", args.long_break)):
        if val <= 0:
            p.error(f"{name} 는 1 이상이어야 합니다")
    if args.total is not None and args.total <= 0:
        p.error("--total 는 1 이상이어야 합니다")
    return args


def render(engine):
    color = COLORS[engine.phase]
    label = LABELS[engine.phase]
    m, s = divmod(max(engine.remaining, 0), 60)
    sys.stdout.write(f"\r{color}{label} {m:02d}:{s:02d}{RESET}  ")
    sys.stdout.flush()


def main(argv=None):
    args = parse_args(argv)
    engine = PomodoroEngine(
        work_seconds=args.work * 60,
        short_break_seconds=args.short_break * 60,
        long_break_seconds=args.long_break * 60,
        total_seconds=args.total * 60 if args.total else None,
    )
    try:
        render(engine)
        while True:
            time.sleep(1)
            event = engine.tick()
            if isinstance(event, SessionEnd):
                print("\n총 시간 종료. 수고했어요!")
                return 0
            render(engine)
            if isinstance(event, Transition):
                if not args.no_sound:
                    sys.stdout.write("\a")
                    sys.stdout.flush()
                print(f"\n→ {LABELS[event.to_phase]} 시작")
                if not args.auto:
                    input("Enter로 다음 시작...")
    except KeyboardInterrupt:
        print("\n종료")
        return 0
```

- [ ] **Step 2: argparse 스모크 — help**

Run: `python -c "from pomodoro.cli import parse_args; parse_args(['--help'])"`
Expected: 사용법 출력 후 `SystemExit: 0`

- [ ] **Step 3: argparse 스모크 — 잘못된 인자 거절**

Run: `python -c "from pomodoro.cli import parse_args; parse_args(['--work','0'])"`
Expected: `--work 는 1 이상이어야 합니다` 에러 + 비정상 종료(코드 2)

- [ ] **Step 4: 커밋**

```bash
git add pomodoro/cli.py
git commit -m "feat: CLI 드라이버 (argparse + 루프 + 렌더 + 자동/수동 + 소리)"
```

---

### Task 5: 진입점 + 전체 스모크

**Files:**
- Create: `pomodoro/__main__.py`

- [ ] **Step 1: 진입점 작성**

`pomodoro/__main__.py`:
```python
import sys

from pomodoro.cli import main

if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: help 스모크 (모듈 실행)**

Run: `python -m pomodoro --help`
Expected: 사용법 출력, 종료 코드 0

- [ ] **Step 3: 실제 동작 스모크 (수동, 자동 모드)**

Run: `python -m pomodoro --work 1 --break 1 --total 2 --auto`
Expected:
- `작업 00:59` 부터 빨간색으로 1초마다 감소
- 1분 후 벨 + `→ 휴식 시작`, 초록색 `휴식 00:59`
- 총 2분 도달 시 `총 시간 종료. 수고했어요!` 출력 후 종료
- (중간에 `Ctrl+C` 누르면 `종료` 출력 후 깔끔히 멈춤)
- 빨리 확인하려면 따로 멈춰도 됨 (Ctrl+C). 핵심은 색·카운트다운·전환·종료가 보이는지.

- [ ] **Step 4: 수동 모드 스모크**

Run: `python -m pomodoro --work 1 --break 1`
Expected: 작업 1분 끝나면 벨 + `Enter로 다음 시작...`에서 **멈춰 대기**. Enter 치면 휴식 시작. (확인 후 Ctrl+C)

- [ ] **Step 5: 전체 테스트 재확인 + 커밋**

Run: `python -m pytest -v`
Expected: 엔진 테스트 7개 PASS

```bash
git add pomodoro/__main__.py
git commit -m "feat: python -m pomodoro 진입점 + 스모크 확인"
```

---

## 완료 기준 (Definition of Done)

- `python -m pytest -v` → 엔진 테스트 7개 통과
- `python -m pomodoro --help` 정상
- 자동 모드: 색 카운트다운 → 전환(벨) → 총시간 종료까지 동작
- 수동 모드: 전환 시 Enter 대기
- `--no-sound`로 벨 생략, `--work/--break/--long-break/--total`로 커스텀
