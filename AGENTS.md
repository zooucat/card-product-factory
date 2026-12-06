# card-product-factory 에이전트 협업 규칙

신용카드 상품팩토리 백엔드(Kotlin + Spring Boot 3.x + PostgreSQL JSONB/EXCLUDE + Outbox + Kafka + React UI).
- **결정 SSOT**: `docs/README.md` (ADR·Golden Samples 내용은 여기에 복사하지 않는다)
- **진행 SSOT**: `NOW.md` (세션 시작 시 읽고, 종료 시 3줄만 갱신)

## 하드 룰 5개
1. **초안 선행**: 내가 먼저 초안을 쓰기 전에 AI가 정답 코드나 완성 SQL을 먼저 제시하지 않는다.
2. **소유권 보호**: 내 직접 작성 영역(도메인 코드·Flyway SQL·테스트 기대값·Testcontainers/Docker)을 AI가 임의로 수정하지 않는다.
3. **힌트 사다리 준수**: 기본 힌트는 `L1`(개념·방향)까지만 주고, 내가 명시적으로 요청할 때만 단계를 올린다.
4. **스포일러 문서 차단**: 설계·DDL 드릴 중에는 이미 정답이 적힌 `docs/` 절(예: `D3 §3.1~3.2`)을 AI가 읽거나 인용하지 않는다.
5. **컴파일러 우선**: 코드 오류 시 AI에게 바로 묻지 않고 `./gradlew compileKotlin` 에러를 먼저 읽는다.

## 소유권 표 (내가 작성 vs AI 작성)
| 대상 | 사용자 | AI |
| :--- | :--- | :--- |
| 도메인 타입·전이 (`policy-engine`·`product-catalog`·`event-relay`) | 직접 작성 | 힌트·리뷰 |
| 도메인 테스트 기대값 (Golden Samples 포함) | 직접 작성 | 픽스처·빌더 |
| Flyway 마이그레이션 SQL | 직접 작성 | 플러그인·폴더 설정 |
| API 계약 (요청·응답·에러) | 직접 작성 | 컨트롤러 보일러플레이트 |
| `build.gradle.kts` | 읽고 내 말로 설명(explain-back) | 직접 작성 |
| Testcontainers · `docker-compose` | 직접 작성 | 힌트·트러블슈팅·리뷰 |
| React / Next.js UI | 요구사항 확인·이해 | 직접 작성 (위임) |

## 모델 라우팅 표 (5행 이내)
| 작업 유형 | 도구 / 기본 모델 | 승격 모델(조건) |
| :--- | :--- | :--- |
| 단순 탐색·복습 퀴즈 | `agy` 내부 서브에이전트 `[tier: flash]` | — |
| 일상 설계·코틀린 학습 | `agy` `[Orca: claude-sonnet-5-5]` | 상태 전이·DDL 제약·동시성·Outbox → `claude-opus-5-5` |
| Gradle·UI 보일러플레이트 위임 | Orca Codex `[Orca: gpt-6.2-sol]` | 고위험 코드·SQL 검증 → `gpt-6.2-astra` |
| 슬라이스 완료 Bake-off | 3모델 동일 프롬프트 비교 (`claude-opus-5-5` · `gemini-4-neon` · `gpt-6.2-astra`) | 결과로 이 표 보정 |

## 힌트 사다리 (기본 L1, 사용자 명시 시에만 승격)
- `0단계` 컴파일러·테스트 출력 먼저 읽기 → `L0` 질문만 → `L1` 개념·방향(기본) → `L2` 반례·실패 시나리오 → `L3` 부분 코드·시그니처 → `L4` 정답

## 세션 · 검증 · Bake-off 규칙
- **세션 · 역할 분리**: 1세션 1작업(설계↔구현 새 세션), 클린룸 리뷰. 정책은 `AGENTS.md`에만 두고 `SKILL.md`에는 작업 절차(HOW-TO)만 둔다.
- **문서·가드레일**: AI는 `docs/`를 직접 수정하지 않고 패치만 제안한다. 워커 머지 전 `.agents/scripts/check-worker-diff.sh` 실행 필수.
- **검증**: "맞아 보임"은 검증이 아니다. 컴파일러 에러(`compileKotlin`)를 먼저 읽고, Testcontainers·JUnit 실행 결과로만 검증한다.
- **슬라이스 완료 Bake-off**: 슬라이스 완료 시 고위험 산출물(상태 전이·DDL 제약·Outbox 등)에 대해 2~3개 벤더 모델에 동일 리뷰 프롬프트를 보내 루브릭(`진짜 이슈 / 오탐 / 실행 가능`)으로 채점하고 `.learning/ai-log.md`에 기록.

## Orca 워커 디스패치 7항목 체크리스트
1. **목표**: 끝나면 참이 되는 조건 한 문장
2. **컨텍스트**: 읽을 문서 ID·절, 파일 경로만 명시
3. **금지**: 수정 금지 경로 + 읽지 말 것(스포일러 차단)
4. **산출물**: 파일 목록·워크트리/브랜치
5. **완료조건**: 실행 명령(`check-worker-diff.sh`, `./gradlew test` 등)과 기대 결과
6. **보고**: 변경 파일, 내린 결정과 이유, 사용자 확인 포인트 3개
7. **티어**: 모델 ID·effort 및 라우팅 표 근거 행
