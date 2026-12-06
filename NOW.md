# NOW (진행 상태 SSOT)

- **현재 상태**: Day 1 완료 — main 도구(`agy`) 라이브 훅 검증 통과 및 `AGENTS.md` 확정 (Day 2 대기)
- **직전 완료**: Step 1(`D0~D3`), Step 2(`G0~G2`), 에이전트 v1.2 세팅·라이브 차단 검증·`AGENTS.md` 확정

## 다음 할 일
1. **Day 2**: 1페이지 Step 3 경량 계약(이벤트 Envelope · 에러 포맷 · API 리소스 지도)
2. **Day 3**: ADR-001 보정 드릴을 프롬프트로 직접 진행 후 `.agents/skills/design-drill/SKILL.md` 채우기
3. **Day 4**: Orca Codex 워커 1건(4모듈 Gradle 골격만 위임) + `build.gradle.kts` explain-back + 사용자가 직접 `docker-compose`·Testcontainers 구성
4. **Day 5**: 장난감 상태 머신 카타(컴파일러 출력 먼저) 후 `.agents/skills/kotlin-pair-lab/SKILL.md` 작성
5. **Week 2**: `VersionStatus` 순수 Kotlin → DDL(`D3 §3.1~3.2` 덮고 작성) + **Hibernate 6 JSONB 저장→조회 왕복 테스트** + JPA 함정 랩 + 동시 활성화 테스트 → Outbox → **슬라이스 완료 2~3모델 Bake-off** → 20분 회고

## 세션 끝 갱신 규칙 (3줄만 덮어쓰기)
- **한 것**: 에이전트 v1.2 세팅, `agy` `PreToolUse` 라이브 차단 검증 통과, `AGENTS.md` 완성
- **결정**: main=`agy`, 소유권(도메인·SQL·API·Testcontainers/Docker=사용자, Gradle/UI=위임), 슬라이스 완료 Bake-off 확정
- **다음**: 새 세션에서 **Day 2 — 1페이지 Step 3 경량 계약**(이벤트 Envelope · 에러 포맷 · API 리소스 지도) 초안 작성
