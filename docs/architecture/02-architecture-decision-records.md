# D2. 아키텍처 결정 기록 (ADR-001 ~ ADR-006)

- **최초 작성일**: 2026-12-05
- **마지막 사실 확인 및 개정일**: 2026-12-06

> **내비게이션**: [전체 목차](../README.md) · [이전: D1. 범위·경계·유스케이스](./01-scope-and-bounded-context.md) · **현재: D2. 아키텍처 결정 기록(ADR)** · [다음: D3. DB 선정 비교](./03-database-selection-postgresql-vs-mysql.md)

본 문서는 [D0. 1단계 설계 인터뷰 기록](./00-design-interview-log.md)에서 도출한 경계 질문(`B1~B8`)과 핵심 설계 쟁점에 대한 아키텍처 결정을 기록합니다.

---

## ADR 목차

| 번호 | 제목 | 상태 |
| :--- | :--- | :---: |
| [ADR-001](#adr-001-불변-버전-스냅샷-5대-발급-플래그-독립-제어-및-예약-발효-규칙-검증) | 불변 버전 스냅샷, 5대 발급 플래그 독립 제어 및 예약 발효 규칙 검증 | Accepted |
| [ADR-002](#adr-002-외부-상태-의존-규칙회원별-기본연회비플레이트-재고의-책임-경계) | 외부 상태 의존 규칙(회원별 기본연회비·플레이트 재고)의 책임 경계 | Accepted |
| [ADR-003](#adr-003-비공개-내부-운영-정보의-non-goal-분리-및-포트폴리오-표준-연동-코드-규약) | 비공개 내부 운영 정보의 Non-Goal 분리 및 포트폴리오 표준 연동 코드 규약 | Accepted |
| [ADR-004](#adr-004-기술-스택kotlin--spring-boot--postgresql--kafka--reactnextjs-및-학습-친화-전략) | 기술 스택(Kotlin + Spring Boot + PostgreSQL + Kafka + React/Next.js) 및 학습 친화 전략 | Accepted |
| [ADR-005](#adr-005-도메인-이벤트-목록-kafka-토픽-및-outbox-순서복구-보장) | 도메인 이벤트 목록, Kafka 토픽 및 Outbox 순서·복구 보장 | Accepted |
| [ADR-006](#adr-006-도구persistencetest-스택-확정-및-나머지-경계-질문b2b5b6b8-결정) | 도구(Persistence/Test) 스택 확정 및 나머지 경계 질문(B2·B5·B6·B8) 결정 | Accepted |

---

## ADR-001: 불변 버전 스냅샷, 5대 발급 플래그 독립 제어 및 예약 발효 규칙 검증

- **상태**: Accepted (2026-12-05 작성 · 2026-12-06 보완)

### 배경 (Context)
- 신용카드 상품은 출시 이후 연회비·부가서비스·약관이 변경되며, 가입 시점·발급일·세대(Edition)에 따라 적용 조건이 달라집니다(예: `KB My WE:SH` 발급일 `2025-01-01/02` 기준 기본연회비 부과 단위 분기).
- 「여신전문금융업법 시행령」 제7조의3·별표 1의3(구 감독규정 제25조 ①~⑤는 2021-03-25 삭제)에 따른 부가서비스 변경 제한은 **일정 기간 유지(기본 3년, 구형 상품 예외 5년)** 및 **6개월 전부터 2가지 이상 수단 매월 사전고지** 를 요구합니다.
- 상품 판매 중단(단종) 시에도 `신규 발급`은 막지만 기존 회원의 `분실·훼손 재발급`, `브랜드·디자인 교체발급`, `추가/가족발급`, `만료 갱신발급` 허용 여부가 상품별로 다릅니다.

### 결정 (Decision)
1. **Edition 취급 기준**:
   - 기존 상품과 독립된 판매·단종 생애주기, 연회비 구조, 별도 약관을 갖는 리뉴얼/신규 에디션(예: `현대카드 M 2024 리뉴얼`, `the Red Edition5`)은 **별도 `Product`** 로 등록합니다.
   - 동일 `Product`의 약관·혜택·수수료 조건 변경은 **새 `ProductVersion`** 으로 관리합니다.
2. **상품 상태(`Product.salesStatus`)와 버전 상태(`ProductVersion.versionStatus`) 분리**:
   - `Product.salesStatus`: `PREPARING`, `ON_SALE`, `DISCONTINUED`
   - `ProductVersion.versionStatus`: `DRAFT` → `REVIEW` → `SCHEDULED` / `ACTIVE` → `SUPERSEDED` / `RETIRED`
3. **불변 스냅샷, 단일 `ACTIVE`, 발효 기간 비중복 및 전이 예외 필드**:
   - **불변 영역**: `policyPayload`, `versionNo`, `effectiveFrom`, `contractRuleScope`는 `ACTIVE`/`SCHEDULED` 진입 후 수정하지 않습니다.
   - **전이 허용 필드**: `versionStatus`와 `effectiveTo`만 생애주기 전이(`VersionActivationScheduler`가 `SCHEDULED → ACTIVE` 발효 시 이전 `ACTIVE` 버전의 `effectiveTo`를 마감하고 `SUPERSEDED`로 전환) 시 원자적으로 갱신합니다.
   - **DB 불변식**: 동일 `product_id` 내 **`ACTIVE` 버전은 최대 1개** 만 허용하며, `ACTIVE`와 `SCHEDULED` 버전의 `effectivePeriod`는 겹칠 수 없습니다.
4. **가입 시점 스냅샷 vs 고지 후 전체 적용 구분(`UC-05`)**:
   - 각 정책 항목에 `policyApplicability`(`GRANDFATHERED_AT_ISSUE`: 발급 시점 고정, 예: KB 발급일 기준 연회비 부과 단위 vs `ROLL_FORWARD_AFTER_NOTICE`: 6개월 사전고지 후 기존 회원 포함 전체 적용, 예: 부가서비스 변경)를 명시합니다.
   - `UC-05`는 ① **가입 시점 계약 스냅샷 조회** 와 ② **특정 기준일(현재) 회원 실효 버전 조회** 를 구분해 응답합니다.
5. **예약 발효 & 법령 검증**:
   - `SCHEDULED` 예약 시 `requiredMaintenanceYears`(기본 3년, 구형 상품 예외 5년) 경과 여부와 6개월(`180일` 이상 또는 역월 6개월) 사전고지 리드타임 충족 여부를 검증합니다(법령상 예외 사유 코드·근거 문서 기록 시 예외 허용).
6. **5대 발급 행위 플래그 독립 제어 (`LifecycleActionFlags`) 및 상품 능력 분리**:
   - 단종·판매 제어 플래그 5종을 독립 제어합니다: `newIssue`, `additionalIssue`, `reissue`(분실·도난·훼손 재발급), `replacement`(브랜드·디자인 교체발급), `renewal`(만료 갱신).
   - 상품 자체가 가족카드나 특정 회원유형을 원천 미제공하는 정책(예: `KB My WE:SH`, `신한 Mr.Life`)은 생애주기 플래그가 아니라 옵션 자격 속성(`allowedMemberTypes`)으로 분리합니다.

### 검토한 대안 및 기각 이유
- **대안 A: 단일 가변 `Product` 행을 직접 덮어쓰기(In-place Update)하거나 단순 버전 번호(`v1, v2`)와 활성 플래그만 저장**  
  → 과거 가입자의 발급 시점 스냅샷 재현(`UC-05`)과 예약 발효 중 기간 겹침 방지를 데이터 모델만으로 보장할 수 없어 기각했습니다.
- **대안 B: 상품 상태를 `ACTIVE / DISCONTINUED` 이분법으로만 관리**  
  → 단종 후에도 분실·훼손 재발급(`reissue=true`)을 허용하고 갱신(`renewal=false`)만 막는 실제 사례(`신한 The BEST-F` 등)를 표현할 수 없어 기각했습니다.

### 근거 및 트레이드오프 (Rationale & Trade-offs)
- **검증 가능 기준**: 가입 시점 스냅샷 회귀 테스트(발급일 `2025-01-01` vs `2025-01-02`), 3년/6개월 리드타임 위반 차단 테스트, 단종 5대 플래그 단위 테스트, PostgreSQL 동시 예약 시 `EXCLUDE` 제약 충돌 테스트 통과 여부로 검증합니다.
- **트레이드오프**: 버전 행이 누적되고 `VersionActivationScheduler` 배치가 필요하지만, 상품 마스터 행 수는 거래 원장 대비 소규모이므로 감사 추적성과 상태 정합성 이점을 우선합니다.

### 결과 및 후속 조치 (Consequences & Follow-ups)
- `D3`의 `Partial Unique Index` 및 `EXCLUDE USING gist` 제약과 1:1로 연동됩니다.
- Step 3에서 `VersionActivationScheduler`의 트랜잭션 전이 시퀀스를 확정합니다.

---

## ADR-002: 외부 상태 의존 규칙(회원별 기본연회비·플레이트 재고)의 책임 경계

- **상태**: Accepted (2026-12-05 작성 · 2026-12-06 보완)

### 배경 (Context)
- 기본연회비 부과 단위는 `CARD_LEVEL` 외에 `MEMBER_LEVEL`이 존재하며, 공식 자료 확인 결과 `MEMBER_LEVEL` 내부에도 서로 다른 3가지 계산 방식이 존재합니다.
- 실물 플레이트 재고 소진 시 신청 화면 노출을 막아야 하지만, 팩토리 DB에 회원 보유카드 원장이나 창고 재고 수량 테이블을 두면 회원원장·WMS 경계를 침범합니다.

### 결정 (Decision)
1. **기본연회비 부과 전략 세분화 (`BaseFeeBillingPolicy`)**:
   - `CARD_LEVEL`: 보유 카드와 무관하게 카드별 기본연회비 청구
   - `MEMBER_HIGHEST_ONCE`: 동일 발급사 본인 명의 유효 카드 중 최상위 기본연회비 1회 기준 청구
   - `MEMBER_WAIVE_IF_EXISTING`: 동일 발급사 기존 보유 카드가 있으면 신규 카드 기본연회비 면제
   - `MEMBER_FOLLOW_PHYSICAL_IF_HELD`: 모바일 단독카드와 일반 실물 카드를 동시 보유하면 일반 실물 카드 기준으로 기본연회비 청구(`KB My WE:SH` 2025-01-01 이전 발급분 확인 기준)
2. **무상태(Stateless) 컨텍스트 입력 방식**:
   - 검증·가격 계산 API 요청에 `memberContext: MemberContext(heldCards: List<HeldCardSummary>)`를 입력받습니다.
   - `HeldCardSummary`에는 `productCode`, `formFactor`, `baseAnnualFee`, `issuedAt`을 포함해 발급일 분기 규칙까지 무상태로 판정합니다.
3. **플레이트 재고 소진 — 이벤트 구독 기반 노출 동기화**:
   - 팩토리는 플레이트(`plateCode`)별 `stockExposureStatus`(`IN_STOCK` / `OUT_OF_STOCK`)만 보유하며, Kafka `inventory.plate-stock.events` 토픽의 `PlateStockDepleted` / `PlateStockRestored` 이벤트를 멱등하게 구독해 토글합니다.

### 검토한 대안 및 기각 이유
- **대안 A: 상품팩토리 DB에 회원 보유카드 원장 테이블과 플레이트 재고 수량(EA) 테이블 직접 구축**  
  → 회원 탈회·해지 원장과 창고 입출고 트랜잭션이 팩토리로 유입되어 Bounded Context 독립성이 무너지므로 기각했습니다.
- **대안 B: `MEMBER_LEVEL` 판정을 청구 시스템에 완전 위임**  
  → 발급 채널 신청 단계에서 고객에게 예상 연회비를 즉시 계산해 보여주어야 하는 `UC-03` 요구사항을 충족하지 못해 기각했습니다.

### 근거 및 트레이드오프 (Rationale & Trade-offs)
- **검증 가능 기준**: 팩토리 스키마 내 회원원장/재고수량 테이블 0개 유지, 동일 보유카드 입력에 대해 4가지 `BaseFeeBillingPolicy` 전략 단위 테스트 통과 여부로 검증합니다.
- **트레이드오프**: API 호출자가 `memberContext`를 전달해야 하며, 재고 이벤트 지연 시 짧은 상태 불일치가 발생할 수 있습니다(Idempotent Consumer 및 DLQ로 완화).

### 결과 및 후속 조치 (Consequences & Follow-ups)
- `D1`의 `UC-03` 입력 파라미터명을 `memberContext`로 통일합니다.

---

## ADR-003: 비공개 내부 운영 정보의 Non-Goal 분리 및 포트폴리오 표준 연동 코드 규약

- **상태**: Accepted (2026-12-05 작성 · 2026-12-06 보완)

### 배경 (Context)
- 자재 원가, 제작사 단가, 제휴 분담률, 해지 공제 내부 원가, 카드사 실제 내부 코드/BIN 체계는 공개 자료로 확인할 수 없습니다.
- 또한 실제 카드 혜택 조건을 분석하면 업종(`mccGroupCode`)뿐 아니라 특정 가맹점명(`쿠팡`, `GS25`), 결제경로(`KB Pay`, `인앱 제외`), 입점 형태(`백화점 임대매장 제외`), 결제방식(`정기결제`) 키가 함께 필요합니다.

### 결정 (Decision)
1. **비공개 운영·재무 영역 Non-Goal 선언**:
   - 자재 원가, 제조사 단가, 제휴 분담률, 재무 손익(P&L) 시뮬레이션은 명시적 Non-Goal로 제외합니다(외부 재무/BI 시스템이 정책 스냅샷 이벤트를 구독하는 경계만 설정).
   - 팩토리 내 시뮬레이터는 **정책 동작 시뮬레이션(Policy Dry-Run)** 에만 집중합니다.
2. **포트폴리오 표준 외부 연동 식별자(가상 규약) 확정**:
   - 모든 식별자는 **실존 카드사 코드가 아닌 본 프로젝트 전용 테스트 규약** 임을 명시합니다.
   - `binPrefix`는 실존 금융사 BIN과의 충돌을 막기 위해 ISO/IEC 7812 MII `9`(국가/내부 시험용 비금융 대역) 기반 테스트 대역을 사용합니다.

| 식별자 키 | 용도 | 포트폴리오 표준 규약 및 예시 *(가상 테스트 규약)* |
| :--- | :--- | :--- |
| `productCode` | 상품 불변 식별 코드 | `CRD-{ISSUER_ALIAS}-{PRODUCT_ALIAS}` (예: `CRD-HYUNDAI-M24`, `CRD-KB-MYWESH`) |
| `plateCode` | 디자인·소재 단위 플레이트 코드 | `PLT-{PRODUCT_ALIAS}-{MATERIAL}-{SEQ}` (예: `PLT-M24-PVC-01`, `PLT-M24-MTL-01`) |
| `binPrefix` | 테스트용 BIN 대역 매핑 키 | `990001` / `990002` *(ISO/IEC 7812 MII `9` 테스트용 가상 대역)* |
| `mccGroupCode` | 가맹점 업종 묶음 키 | `MCC_GRP_{CATEGORY}` (예: `MCC_GRP_COFFEE`, `MCC_GRP_CONV_STORE`) |
| `merchantGroupCode` | 특정 가맹점명 묶음 키 | `MRC_GRP_{NAME}` (예: `MRC_GRP_ONLINE_MALL_7`, `MRC_GRP_OTT_5`) |
| `paymentChannelCode` | 결제 수단·경로 키 | `PAY_CH_{TYPE}` (예: `PAY_CH_KB_PAY`, `PAY_CH_IN_APP`, `PAY_CH_PG`) |
| `storeLocationType` | 가맹점 입점 형태 키 | `LOC_{TYPE}` (예: `LOC_STANDALONE`, `LOC_DEPT_MALL_LEASE`) |
| `billingType` | 결제 방식 구분 키 | `BILL_{TYPE}` (예: `BILL_ONE_TIME`, `BILL_RECURRING`) |

### 검토한 대안 및 기각 이유
- **대안 A: 가상 원가·제휴 분담률을 가정해 카드사 손익(P&L) 시뮬레이터까지 포함**  
  → 조달금리·가맹점 수수료·대손율 등 근거 없는 수치를 대거 가정해야 하고 재무/BI 도메인 책임이 섞여 기각했습니다.
- **대안 B: 가맹점 조건을 `mccGroupCode` 단일 키로만 제한**  
  → Golden Samples 5종의 핵심 조건(`쿠팡·GS25`, `KB Pay`, `임대매장 제외`, `OTT 공식홈 정기결제`)을 표현할 수 없어 4개 키를 추가했습니다.

### 근거 및 트레이드오프 (Rationale & Trade-offs)
- **검증 가능 기준**: Golden Samples 5종(19건 테스트 케이스)을 상품별 하드코딩 없이 위 8개 표준 키만으로 전부 표현할 수 있는지 여부로 검증합니다.
- **트레이드오프**: 재무 수익성 지표 화면은 제외되지만 정책 도메인 경계의 일관성을 유지할 수 있습니다.

### 결과 및 후속 조치 (Consequences & Follow-ups)
- `G0~G2`의 5종 Golden Samples에 위 표준 키 체계를 적용합니다.

---

## ADR-004: 기술 스택(Kotlin + Spring Boot + PostgreSQL + Kafka + React/Next.js) 및 학습 친화 전략

- **상태**: Accepted (2026-12-05 작성 · 2026-12-06 보완)

### 배경 (Context)
- 완성도 높은 포트폴리오 구현과 동시에 백엔드 언어인 **Kotlin과 Spring Boot 학습을 병행** 해야 합니다.
- 카드 상품 정책은 버전·생애주기 뼈대의 관계형 무결성과 반정형 혜택/조합 규칙의 검색·검증을 동시에 요구합니다.

### 결정 (Decision)
1. **핵심 기술 스택**:
   - **Backend**: Kotlin + Spring Boot (Gradle Kotlin DSL)
   - **Database**: **PostgreSQL** (`JSONB + GIN`, `Partial Unique Index`, `EXCLUDE USING gist`, `SKIP LOCKED + UPDATE RETURNING`, 트랜잭션 DDL 활용 — 상세 비교는 [D3. DB 선정 비교](./03-database-selection-postgresql-vs-mysql.md) 참조)
   - **Messaging**: Apache Kafka + Transactional Outbox Pattern
   - **Frontend**: React / Next.js (TypeScript)
2. **모듈러 모놀리스 패키지 경계 (Phase 1 → Phase 2 대비)**:
   - Phase 1부터 `product-catalog`, `policy-engine`, `event-relay`, `mock-consumers` 4개 모듈 간 직접 DB 조인·엔티티 공유를 금지하고 공개 인터페이스/DTO·이벤트로만 통신합니다.
3. **Kotlin 학습 친화 원칙 & 통일된 혜택 모델 축**:
   - 과도한 DSL 매직 대신 `data class`(불변 스냅샷), `sealed interface`(다형성 규칙 + `when` 완전성 검사), `@JvmInline value class`(도메인 식별자·금액) 등 가독성 높은 관용적 Kotlin을 사용하며, 순수 도메인 객체와 JPA 엔티티를 분리합니다.
   - 혜택 규칙 모델은 `RewardVariant`(상품 선택형)와 `RewardCurrency`(지급 통화)를 분리하고, `BenefitRule`을 **`RewardCurrency × BenefitFormula × BenefitCondition × EligibilityGuard × CapBucket × StackingPolicy`** 축으로 통일합니다.

### 검토한 대안 및 기각 이유
- **언어/프레임워크 대안 (`Java 21`, `TypeScript/NestJS`, `Go/Python FastAPI`, `4단계 후 결정`)**: Java 21도 충분히 가능하나 사용자의 Kotlin 학습 목표와 `sealed interface`/`data class` 기반 룰 모델링 편의성을 우선해 Kotlin을 채택했습니다.
- **데이터베이스 대안 (`MySQL 8.0 InnoDB`)**: [D3. DB 선정 비교](./03-database-selection-postgresql-vs-mysql.md)에서 4가지 워크로드를 비교한 결과, MySQL은 부분 유니크/기간 비중복/범용 JSON 검색에서 생성 컬럼·락 우회가 필요해 PostgreSQL을 유지했습니다.
- **아키텍처 진화 대안 (`단일 서비스+문서만 작성` vs `초기부터 MSA 분리`)**: 문서만 남기면 연동 실증이 약하고 초기 MSA 분리는 개발 오버헤드가 커서 Phase 1 모듈러 모놀리스+Outbox+Kafka 완성 후 Phase 2 분리 전략을 택했습니다.

### 근거 및 트레이드오프 (Rationale & Trade-offs)
- **검증 가능 기준**: PostgreSQL `GIN` 인덱스 검색, `Partial Unique Index`, `EXCLUDE USING gist` 제약이 Testcontainers 통합 테스트에서 동작하고, Golden Samples 5종이 `BenefitRule` 스키마로 파싱·실행되는지로 검증합니다.
- **트레이드오프**: Kotlin + Hibernate 6 설정(`kotlin-jpa`, `all-open`)과 PostgreSQL 확장(`btree_gist`) 학습 비용이 있으나, 순수 도메인 모델 분리로 프레임워크 결합도를 낮춰 관리합니다.

### 결과 및 후속 조치 (Consequences & Follow-ups)
- 영속성·테스트 도구 상세는 [ADR-006](#adr-006-도구persistencetest-스택-확정-및-나머지-경계-질문b2b5b6b8-결정)에 분리 기록합니다.

---

## ADR-005: 도메인 이벤트 목록, Kafka 토픽 및 Outbox 순서·복구 보장

- **상태**: Accepted (2026-12-06 — 리뷰 C10·T6·B1·B3 반영)

### 배경 (Context)
- `D1`과 `ADR-001/002`에서 언급된 이벤트 이름이 일관되지 않았고, 동일 상품의 연속 이벤트(`ProductVersionPublished` → `ProductVersionScheduled` → `ProductLifecycleFlagsUpdated`)가 다중 워커 `SKIP LOCKED` 환경에서 순서가 뒤바뀌거나, `PROCESSING` 상태로 고착된 행의 복구 규칙이 빠져 있었습니다.

### 결정 (Decision)
1. **Kafka 토픽·파티션 키·도메인 이벤트 표준 목록**:

| 토픽명 | 파티션 키 | 방향 | 이벤트 목록 |
| :--- | :--- | :--- | :--- |
| `catalog.product.events` | `productCode` | Outbound (팩토리 → Mock 소비자) | `ProductVersionPublished`, `ProductVersionScheduled`, `ProductVersionActivated`, `ProductLifecycleFlagsUpdated`, `ProductDocumentUpdated` |
| `inventory.plate-stock.events` | `plateCode` | Inbound (Mock 재고 → 팩토리) | `PlateStockDepleted`, `PlateStockRestored` |

2. **상품 단위 순서 보장 (Ordering)**:
   - 다중 스레드/다중 인스턴스가 동일 `productCode`의 Outbox 행을 `SKIP LOCKED`로 병렬 집으면 먼저 생성된 이벤트가 느리게 발행되어 순서가 역전될 수 있습니다.
   - 따라서 **Phase 1 Outbox Relay는 단일 활성 리더 폴러(Single Active Poller)로 `created_at ASC, id ASC` 순서대로 발행** 하고, Phase 2 수평 확장 시에도 `aggregate_id(productCode)` 해시 버킷별로 전담 워커를 고정해 동일 상품 내 발송 순서를 직렬화합니다.
   - Kafka 토픽 파티션 키도 `productCode`로 고정해 소비자 측 순서 역전을 방지합니다.
3. **`PROCESSING` 고착 복구 및 중복 방지**:
   - Outbox 테이블에 `locked_at`, `retry_count`, `last_error`를 두고, **Lock Timeout Sweeper** 가 `PROCESSING` 상태로 일정 시간(예: 60초) 초과 고착된 행을 `PENDING`으로 되돌리고 `retry_count`를 증가시킵니다.
   - 최대 재시도(예: 5회) 초과 시 `DEAD_LETTER` 상태로 격리하고 알림을 남깁니다.
   - 모든 소비자는 `eventId` 기반 Idempotent Consumer(`processed_event` 테이블)로 중복 발행을 흡수합니다.

### 검토한 대안 및 기각 이유
- **대안 A: 단순 다중 워커 `SKIP LOCKED` 무질서 병렬 발행**  
  → 동일 상품의 버전 발행과 단종 플래그 변경 순서가 뒤바뀔 수 있어 기각했습니다.
- **대안 B: Kafka Connect(Debezium CDC) 직접 도입**  
  → 포트폴리오 Phase 1 범위 대비 인프라·운영 복잡도가 과도해 폴링 기반 Outbox Relay + 명확한 복구 정책으로 결정했습니다.

### 근거 및 트레이드오프 (Rationale & Trade-offs)
- **검증 가능 기준**: 동일 상품 연속 이벤트 순서 보존 통합 테스트 및 강제 타임아웃 후 Sweeper 재발행 테스트 통과 여부로 확인합니다.
- **트레이드오프**: 단일 폴러/해시 샤딩은 무작위 병렬 폴링보다 처리량이 낮지만, 상품 마스터 이벤트 빈도가 거래 원장 대비 소규모이므로 순서 정합성이 우선입니다.

---

## ADR-006: 도구(Persistence/Test) 스택 확정 및 나머지 경계 질문(B2·B5·B6·B8) 결정

- **상태**: Accepted (2026-12-06 — 리뷰 C12·B2·B5·B6·B8 반영)

### 배경 (Context)
- `D3`에서 사용된 Spring Boot 3.x, Flyway, Hibernate 6, Testcontainers가 공식 ADR로 확정되어 있지 않았고, `R3` 경계 질문 중 `B2`(자격 경계), `B5`(혜택 엔진 일치성), `B6`(종속·세트 오케스트레이션), `B8`(약관·심의필 보관)에 대한 최종 결정이 분산되어 있었습니다.

### 결정 (Decision)
1. **Persistence · Migration · Test 도구 확정**:
   - **애플리케이션 프레임워크**: Spring Boot 3.x (Hibernate 6 포함)
   - **JSONB 매핑**: 외부 서드파티 의존성 대신 Hibernate 6 내장 `@JdbcTypeCode(SqlTypes.JSON)` 사용
   - **스키마 마이그레이션**: **Flyway** (PostgreSQL 트랜잭션 DDL 기반 버전 관리)
   - **통합 테스트**: **Testcontainers (PostgreSQL + Kafka)** — H2 호환 모드 대신 실제 PostgreSQL 엔진에서 `GIN`, `Partial Unique Index`, `EXCLUDE USING gist`, `SKIP LOCKED`를 검증
2. **나머지 경계 질문(`B2`, `B5`, `B6`, `B8`) 최종 확정**:
   - **B2(자격 경계)**: 상품 고유 자격(상품 연령 기준, 제휴 멤버십, `allowedMemberTypes`)과 법정 연령 기준 버전은 상품팩토리가 소유하고, 개인 신용평점(CSS)·소득 심사는 외부 심사 시스템에 위임합니다.
   - **B5(Dry-Run vs 실행 엔진 일치성)**: 상품팩토리가 배포하는 단일 JSON Schema 정책 문서를 Mock 승인·혜택 소비자(`mock-consumers`)가 공유(또는 동일 평가 라이브러리 참조)하고, Golden Samples 19건 동등성 테스트(Parity Test)로 결과 일치를 검증합니다.
   - **B6(종속 플레이트·세트 오케스트레이션)**: v1은 종속 플레이트(`requiresBasePlate`) 메타 정의와 외부 원장의 기본 플레이트 해지 이벤트에 따른 연계 안내까지만 다루며, 실제 카드원장 연쇄 해지 오케스트레이션 및 세트카드/원카드 매핑은 v2로 분리합니다.
   - **B8(약관·심의필 보관)**: v1은 약관 링크·관리번호·심의필 번호·유효기간 메타데이터와 만료 30일 전 사전 알림 배치를 팩토리가 담당하며, 약관 PDF 바이너리 장기 아카이빙(EDMS) 연동은 v2로 분리합니다.

### 검토한 대안 및 기각 이유
- **H2 인메모리 DB 테스트 / JPA `ddl-auto` 운영**: PostgreSQL 고유 인덱스·제약(`GIN`, `EXCLUDE`)과 스키마 이력 검증이 불가능해 기각했습니다.
- **팩토리 내부 PDF 바이너리 직접 저장 (B8 대안)**: 정책 메타DB가 대용량 파일 저장소화되는 것을 피하기 위해 링크·버전 스냅샷 메타만 소유하기로 했습니다.

### 근거 및 트레이드오프 (Rationale & Trade-offs)
- **검증 가능 기준**: CI/로컬 `./gradlew test` 실행 시 Testcontainers PostgreSQL 위에서 Flyway 마이그레이션과 제약 조건 테스트가 무중단 통과하는지 여부로 검증합니다.
- **트레이드오프**: 통합 테스트 실행 시 Docker 환경이 필요하지만, 프로덕션 DB와의 방언 불일치 결함을 사전에 차단합니다.

---

> **내비게이션**: [전체 목차](../README.md) · [이전: D1. 범위·경계·유스케이스](./01-scope-and-bounded-context.md) · **현재: D2. 아키텍처 결정 기록(ADR)** · [다음: D3. DB 선정 비교](./03-database-selection-postgresql-vs-mysql.md)
