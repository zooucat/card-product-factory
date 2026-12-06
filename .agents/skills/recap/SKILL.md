---
name: recap
description: >-
  Use at the start of a session for a 3-minute spaced-repetition warm-up quiz,
  at the end of a session to update .learning/cards.md, NOW.md, and .learning/ai-log.md,
  or weekly for a 20-minute retrospective and routing-table calibration using slice bake-off logs.
---

# Recap & Spaced Repetition

> 이 파일은 **스킬 작성 레퍼런스(완성본 예시)** 입니다. `SKILL.md`에는 **작업 절차(HOW-TO)만** 담고, 소유권·힌트 등 **정책은 `AGENTS.md`에만** 둡니다.

## 1. 세션 시작 (3분 워밍업)
1. `NOW.md`와 `.learning/cards.md`를 읽고 오늘 작업 범위만 확인한다.
2. `due <= 오늘`인 카드를 최대 **2장** 고르고, 직전 주제와 연결된 **백지 생성형 1문제**(예: "DDL/전이 조건을 힌트 없이 한 줄로 써 보기")를 함께 출제한다.
3. 채점 후 `.learning/cards.md`의 박스·날짜를 자동 갱신한다:
   - **정답**: `B1(+1일)` → `B2(+3일)` → `B3(+7일)` → `B4(+21일)`
   - **오답**: `B1(오늘+1일)`로 재설정

## 2. 세션 종료 (3분 마감)
1. **복습 카드**: 사용자가 직접 말하거나 적은 **Q/A 1~2문장**만 받아 `- [B1 due:YYYY-MM-DD] [설계|Kotlin] Q: ... | A: ...` 형식으로 `.learning/cards.md`에 저장한다. *(AI가 카드 내용을 대신 창작하지 않는다.)*
2. **진행 상태**: `NOW.md` 하단 3줄(`한 것 / 결정 / 다음`)만 최신으로 덮어쓴다.
3. **AI 로그**: `.learning/ai-log.md` 작업 로그 표에 오늘 세션 1행(`날짜 | 작업 | 도구/모델 | ✅/❌ | 힌트 레벨 | 한 줄 이유`)을 추가한다. *(초안은 AI가 쓰되, **`✅/❌` 판정은 사용자가 직접 결정**한다.)*

## 3. 주간 회고 (주 1회 20분)
1. `.learning/ai-log.md`와 필요 시 `orca search`로 지난주 막혔던 프롬프트·모델 티어 선택을 확인한다.
2. 슬라이스 완료 시 기록해 둔 **Bake-off 채점 결과**(`진짜 이슈 수 / 오탐 수 / 실행 가능 여부`)를 모아 비교한다.
3. 데이터 근거로 `AGENTS.md`의 모델 라우팅 표 또는 힌트 기본 레벨 조정을 제안한다.

## 검증 체크리스트
- [ ] `.learning/cards.md`의 모든 새 카드가 사용자 원문 기반인가?
- [ ] `NOW.md`가 3줄 규칙을 넘겨 장황해지지 않았는가?
