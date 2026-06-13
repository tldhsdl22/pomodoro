# 포모도로 타이머 — 설계 (spec)

작성일: 2026-06-13
상태: 설계 승인됨 (구현 전)

## 목적

터미널에서 도는 포모도로 타이머 CLI. 작업/휴식 사이클을 자동으로 관리하고,
사용자가 **진행 상태를 한눈에 확인**하며 **남은 시간에 따라 작업 단위를 조절**할 수 있게 한다.

> 이 프로젝트의 1차 목적은 superpowers 파이프라인(brainstorm→spec→plan→TDD→구현)을
> 한 바퀴 도는 학습이다. 포모도로 기능 자체는 작게 유지한다.

## 요구사항 (결정 + 근거)

| # | 결정 | 근거 (왜) |
|---|---|---|
| R1 | 작업 25분 / 짧은휴식 5분 / 긴휴식 15분, 작업 4회마다 긴휴식 | 표준 포모도로. 사이클 전환이 핵심 로직 |
| R2 | 남은 시간을 `mm:ss`로 **매초 갱신** 표시 | "제대로 진행되는지 안다"(liveness) + 남은 시간으로 작업 단위 조절. 멈춘 숫자는 needs 불충족 |
| R3 | 단계를 **색**으로 구분 (작업=빨강, 휴식=초록) | 한눈에 단계 인지. 사이클 카운터(3/4)는 색이면 충분 → 뺌 |
| R4 | 전환 모드 2종: **수동(기본)** / **자동(`--auto`)** | "내가 시작 눌러야 시작" + "자동으로도 가능" 둘 다 원함 |
| R5 | 전환 시 터미널 벨(`\a`) + 메시지 | 화면 안 볼 때도 전환 인지. 의존성 0 |
| R6 | 시간은 CLI 인자로 override (`--work --break --long-break`) | 가벼운 커스터마이즈. 설정파일은 안 함 |
| R7 | **총 진행 시간** 종료 조건 (`--total <분>`, 기본 무제한) | "몇 분 돌릴지 정하고 시작". 도달 시 세션 종료 |
| R8 | **소리 토글** (`--no-sound`, 기본 켜짐) | 조용히 쓰고 싶을 때 |

### 랩2(v2)로 분리 — 이번 랩 범위 밖

다음 파이프라인 랩에서 "기존 코드 수정"으로 구현:

- **수동 overtime 압박**: 휴식 끝나도 안 누르면 시간이 음수로 흐르며 재촉, Enter로 진짜 시작 → non-blocking 키 입력 필요 (driver 한 곳에 격리됨)
- **시작/지연 기록**: 파일 로깅 (영속성)
- **알림 띄우기**: OS 시스템 알림 (macOS 의존)
- **종료시각 지정**: `--until HH:MM` (현재는 `--total`만)

### 영구 YAGNI (랩2에서도 안 함)

- 카운트다운 도는 중의 일시정지/스킵
- 통계 대시보드
- 색 미지원 터미널 감지 (항상 ANSI)
- 설정 파일

## 아키텍처: core / driver 분리

핵심 설계 결정은 **"엔진(core)을 순수하게"** 다. 엔진은 시간·출력·입력을 모른다.
부수효과(sleep·print·input·루프)는 전부 driver로 밀려난다.

```
[driver / cli.py]   ← 사용자가 실행하는 껍데기 (시간·화면·입력·종료)
      │ 호출
      ▼
[core / engine.py]  ← 순수 규칙 (언제 무엇으로 전환되나)
```

이유: 엔진이 순수하면 "작업 25분 끝 → 휴식 전환"을 **실제 25분 기다리지 않고**
`tick()` 호출 횟수로 즉시 테스트할 수 있다. 이게 분리의 전부다.

## 컴포넌트

### core — `engine.py` : `PomodoroEngine`

순수 로직. 시간·IO 없음.

**설정 (생성 시):** `work_seconds`, `short_break_seconds`, `long_break_seconds`,
`cycles_before_long`(기본 4), `total_seconds`(기본 `None` = 무제한)

**상태:**
- `phase`: `WORK` | `SHORT_BREAK` | `LONG_BREAK`
- `remaining`: 현재 단계 남은 초(int)
- `completed_work`: 끝낸 작업 세션 수(int)
- `total_elapsed`: 누적 경과 초(int)

**초기값:** `phase=WORK`, `remaining=work_seconds`, `completed_work=0`, `total_elapsed=0`

**메서드 `tick()`** — 1초 경과를 의미:
1. `remaining -= 1`, `total_elapsed += 1`
2. `total_seconds`가 설정됐고 `total_elapsed >= total_seconds` 이면 `SessionEnd` 반환 (세션 종료)
3. `remaining > 0` 이면 `None` 반환 (계속 카운트다운)
4. `remaining == 0` 이면 현재 단계 종료 → 전환:
   - 끝난 게 `WORK`: `completed_work += 1`; 다음 = `completed_work % cycles_before_long == 0` 이면 `LONG_BREAK`, 아니면 `SHORT_BREAK`
   - 끝난 게 휴식: 다음 = `WORK`
   - `phase`를 다음으로, `remaining`을 다음 단계 길이로 설정
   - `Transition(from_phase, to_phase)` 반환

`total_seconds=None`이면 무한히 돈다(Ctrl+C로만 종료). 설정되면 도달 시 `SessionEnd`.

### driver — `cli.py`

부수효과 전담. 엔진을 import해서 실제로 돌린다.

- argparse: `--work`(분, 기본 25), `--break`(분, 기본 5), `--long-break`(분, 기본 15), `--total`(분, 기본 없음=무제한), `--auto`(플래그, 기본 꺼짐=수동), `--no-sound`(플래그, 기본 꺼짐=소리 켜짐)
  - 주의: `--break`는 `dest='short_break'` 지정 필수 (`break`는 파이썬 예약어 → `args.break` 접근 불가). `--long-break`는 argparse가 자동으로 `args.long_break`.
- 분 → 초 변환 후 엔진 생성 (`--total` 있으면 `total_seconds`로)
- 메인 루프:
  1. `sleep(1)`
  2. `event = engine.tick()`
  3. `event`가 `SessionEnd`이면: 종료 메시지 + 정상 exit
  4. 화면 갱신: `\r` + 단계색 + `mm:ss` (같은 줄 덮어쓰기)
  5. `event`가 `Transition`이면: 벨(`\a`, `--no-sound`면 생략) + 전환 메시지
     - **수동 모드**: `input()`로 "Enter로 다음 시작" 대기 (이 시점엔 카운트다운 안 돎 → 싸다)
     - **자동 모드**: 바로 계속

### 진입점 — `__main__.py`

`python -m pomodoro` 로 driver 실행.

## 데이터 흐름

```
CLI 인자 → (분→초) → PomodoroEngine 생성
루프:
  sleep(1) → engine.tick() → 상태 읽어 화면 그림
            → Transition이면 벨 + (수동이면) Enter 대기
Ctrl+C → 종료
```

## 에러 처리

- `Ctrl+C`(KeyboardInterrupt): 줄바꿈 + "종료" 출력, exit 0
- 잘못된 인자(0 이하 분): argparse 단계에서 거절, exit 2
- 색은 항상 ANSI 출력 (터미널 감지 안 함, YAGNI)

## 테스트

`tests/test_engine.py` — **엔진(core)만** 단위 테스트. 즉시 실행(실시간 대기 0).

- 생성 직후: `phase=WORK`, `remaining=work_seconds`
- `tick()` 1회: `remaining` 1 감소, `None` 반환
- `work_seconds`번 tick: 마지막이 `Transition(WORK, SHORT_BREAK)` 반환, `phase=SHORT_BREAK`, `completed_work=1`
- 작업 4회 완료: 4번째 완료가 `Transition(WORK, LONG_BREAK)` 반환
- 휴식 완료: `Transition(_, WORK)` 반환
- `total_seconds` 설정 시: 누적 경과가 도달하면 `SessionEnd` 반환
- `total_seconds=None`: 아무리 tick해도 `SessionEnd` 안 남

driver(`cli.py`)는 IO 층이라 단위 테스트 안 함.

## 파일 구조

```
pomodoro/
  __init__.py
  engine.py      # core: PomodoroEngine, Transition, Phase
  cli.py         # driver: argparse + 루프 + 렌더 + 입력
  __main__.py    # python -m pomodoro 진입점
tests/
  test_engine.py
```
