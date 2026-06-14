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
    sys.stdout.write(f"\r{color}{label} {m:02d}:{s:02d}{RESET}\033[K")
    sys.stdout.flush()


def main(argv=None):
    args = parse_args(argv)
    engine = PomodoroEngine(
        work_seconds=args.work * 60,
        short_break_seconds=args.short_break * 60,
        long_break_seconds=args.long_break * 60,
        total_seconds=args.total * 60 if args.total is not None else None,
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
