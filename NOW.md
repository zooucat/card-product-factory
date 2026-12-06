# NOW (진행 상태 SSOT)

- **현재 상태**: Day 1 — 에이전트 v1.2 초기 세팅 (AI 몫 완료, 사용자 몫 대기)
- **직전 완료**: Step 1(`D0~D3`), Step 2(`G0~G2`), 에이전트 v1.2 확정 및 AI 몫 초기 파일 생성

## 다음 할 일
1. **Day 1**: `AGENTS.md` `[TODO]` 3곳 채우기 + 새 `agy` 세션에서 `.agents/hooks.json` 라이브 차단 테스트(통과 시 `agy` 확정, 실패 시 Claude Code 전환)
2. **Day 2**: 1페이지 Step 3 경량 계약(이벤트 Envelope · 에러 포맷 · API 리소스 지도)
3. **Day 3**: ADR-001 보정 드릴을 프롬프트로 직접 진행 후 `.agents/skills/design-drill/SKILL.md` 채우기
4. **Day 4**: Orca Codex 워커 1건(4모듈 Gradle + Testcontainers) + `build.gradle.kts` explain-back
5. **Day 5**: 장난감 상태 머신 카타(컴파일러 출력 먼저) 후 `.agents/skills/kotlin-pair-lab/SKILL.md` 작성
6. **Week 2**: `VersionStatus` 순수 Kotlin → DDL(`D3 §3.1~3.2` 덮고 작성) + **Hibernate 6 JSONB 저장→조회 왕복 테스트** + JPA 함정 랩 + 동시 활성화 테스트 → Outbox → **슬라이스 완료 2~3모델 Bake-off** → 20분 회고

## 세션 끝 갱신 규칙 (3줄만 덮어쓰기)
- **한 것**: (오늘 완료한 작업 1줄)
- **결정**: (확정한 설계/규칙 1줄, 없으면 없음)
- **다음**: (다음 세션 시작 시 가장 먼저 할 일 1줄)
