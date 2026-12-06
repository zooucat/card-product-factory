# 2. 아키텍처 결정 기록 (Architecture Decision Records)

> **내비게이션**: [도메인 조사 목차](../card-product-research/README.md) · [이전: 1. Scope & Bounded Context](./01-scope-and-bounded-context.md) · **현재: 2. 아키텍처 결정 기록(ADR)** · [다음: 3. DB 선정 비교(PostgreSQL vs MySQL)](./03-database-selection-postgresql-vs-mysql.md)

본 문서는 `card-product-factory`의 핵심 경계, 상태 소유권, 데이터 규약, 기술 스택에 대해 1단계 설계 인터뷰에서 확정된 결정을 기록합니다.

---

## ADR 목차

| 번호 | 제목 | 상태 |
| :--- | :--- | :---: |
| [ADR-001](#adr-001-불변-버전-스냅샷-단종-4대-플래그-독립-제어-및-예약-발효-규칙-검증) | 불변 버전 스냅샷, 단종 4대 플래그 독립 제어 및 예약 발효 규칙 검증 | Accepted |
| [ADR-002](#adr-002-외부-상태-의존-규칙회원별-기본연회비플레이트-재고의-책임-경계) | 외부 상태 의존 규칙(회원별 기본연회비·플레이트 재고)의 책임 경계 | Accepted |
| [ADR-003](#adr-003-비공개-내부-운영-정보의-non-goal-분리-및-포트폴리오-표준-연동-코드-규약) | 비공개 내부 운영 정보의 Non-Goal 분리 및 포트폴리오 표준 연동 코드 규약 | Accepted |
| [ADR-004](#adr-004-기술-스택kotlin--spring-boot--postgresql--kafka--reactnextjs-및-학습-친화-전략) | 기술 스택(Kotlin + Spring Boot + PostgreSQL + Kafka + React/Next.js) 및 학습 친화 전략 | Accepted |

---

## ADR-001: 불변 버전 스냅샷, 단종 4대 플래그 독립 제어 및 예약 발효 규칙 검증

- **상태**: Accepted (2026-12-05)

### 배경 (Context)
- 신용카드 상품은 출시 이후에도 연회비·부가서비스·약관이 변경될 수 있으며, 같은 상품이라도 가입 시점과 세대(예: `the Red Edition5`, `현대카드 M 2024 리뉴얼`)에 따라 고객에게 적용되는 조건이 달라집니다.
- 「여신전문금융업법 감독규정」 및 「신용카드 개인회원 표준약관」에 따라, 수익성 악화 등으로 부가서비스를 축소·변경하려면 **출시 후 3년 이상 유지** 및 **변경일 6개월 이전부터 사전고지** 요건을 충족해야 합니다(법령상 불가피한 사유·제휴사 중단 등 예외 제외).
- 또한 상품 판매 중단(단종) 시에도 실무에서는 `신규 발급`은 막지만 기존 회원의 `분실/훼손 재발급`은 잔여 유효기간 동안 허용해야 하며, `유효기간 만료 갱신`이나 `가족카드 추가`는 상품마다 허용 여부가 다릅니다.

### 결정 (Decision)
1. **불변 버전 스냅샷(Immutable Product Version)**: 한 번 `ACTIVE`로 발행된 상품 버전은 직접 수정(In-place Update)하지 않고, 변경 시 새로운 버전(`v1 → v2`)을 생성해 별도의 스냅샷으로 영구 보존합니다.
2. **예약 발효 & 법령 규칙 검증**: 변경 버전은 즉시 발효 외에 `SCHEDULED` 상태로 미래 발효일(`effectiveFrom`)을 지정할 수 있습니다.
   - 일반 부가서비스 축소·변경 시 최초 출시일 대비 **3년 경과** 및 요청일 대비 **6개월 사전고지 리드타임** 충족 여부를 도메인 서비스가 검증합니다.
   - 법령상 예외 변경 사유(`REGULATORY_EXCEPTION`, `PARTNER_TERMINATION` 등)가 명시된 경우 예외 사유 코드와 근거 문서를 기록해 우회할 수 있도록 설계합니다.
3. **단종 시 4대 행위 플래그 독립 제어**: 상품 상태를 단순 `ACTIVE / DISCONTINUED` 이분법으로 두지 않고, 다음 4가지 발급 행위 허용 플래그를 독립적으로 제어합니다.
   - `NEW_ISSUE` (신규 발급 허용 여부)
   - `ADDITIONAL_OR_FAMILY` (기존 회원의 추가·가족카드 발급 허용 여부)
   - `REISSUE` (기존 회원의 분실·훼손 재발급 허용 여부 — 단종 시에도 원칙적 허용 기본값)
   - `RENEWAL` (유효기간 만료 시 갱신 발급 허용 여부)

### 근거 및 트레이드오프 (Rationale & Trade-offs)
- **장점**: 과거 시점 가입자의 약관·혜택 스냅샷 조회(UC-05)가 데이터 정합성 손실 없이 가능하며, 단종 후 재발급/갱신 민원에 대응하는 카드사 도메인 현실을 정확히 반영합니다.
- **트레이드오프**: 버전별 JSONB/테이블 데이터가 누적되어 저장 구조가 다소 복잡해지지만, 상품 마스터 건수는 거래 원장에 비해 극소수이므로 저장 용량 부담보다 감사 추적성과 무결성 이점이 훨씬 큽니다.

### 결과 및 후속 조치 (Consequences & Follow-ups)
- `Product`(상품 루트)와 `ProductVersion`(불변 스냅샷)을 분리해 모델링하고, 상태 전이 시 Outbox 이벤트(`ProductVersionPublished`, `ProductVersionScheduled`, `ProductLifecycleFlagsUpdated`)를 발행합니다.
- 2단계(Golden Samples)와 3단계(상태 전이 정의)에서 4대 플래그의 조합 검증 규칙(예: `NEW_ISSUE=false, REISSUE=true, RENEWAL=false`)을 구체화합니다.

---

## ADR-002: 외부 상태 의존 규칙(회원별 기본연회비·플레이트 재고)의 책임 경계

- **상태**: Accepted (2026-12-05)

### 배경 (Context)
- 도메인 조사 결과, 카드 상품 정책에는 상품 자체의 속성뿐 아니라 **외부 실시간/회원 상태**가 개입하는 두 가지 대표 규칙이 존재합니다.
  1. **기본연회비 부과 단위**: 신상품 대부분은 `CARD_LEVEL`(카드별 청구)이지만, 전통적 KB국민카드 상품이나 신한 구형 상품(`The BEST-F` 등)은 `MEMBER_LEVEL`(회원이 기존 카드를 보유 중이면 중복 면제 또는 최상위 1회 청구)을 따릅니다.
  2. **실물 플레이트 재고 소진**: 한정판·캐릭터·메탈 플레이트의 실물 재고가 떨어지면 신청 화면에서 노출·발급을 막아야 합니다.
- 만약 상품팩토리 DB 내부에 “회원별 보유 카드 원장 테이블”과 “창고별 플레이트 실물 재고 수량 테이블”을 직접 두면, 상품팩토리가 회원원장·WMS 시스템의 역할까지 침범해 Bounded Context가 무너집니다.

### 결정 (Decision)
1. **회원별 기본연회비 판정 — 무상태(Stateless) 컨텍스트 입력 방식**:
   - 상품팩토리는 각 상품/버전의 `baseFeeBillingUnit`(`MEMBER_LEVEL` vs `CARD_LEVEL`) 정책과 금액만 소유합니다.
   - 연회비 계산 API 호출 시, 호출자(발급 채널 또는 Mock 청구 시스템)가 **고객의 현재 보유 카드 컨텍스트(`callerHeldCards`: 보유 상품코드, 기본연회비 금액, 보유 형태 등)**를 요청 페이로드로 전달하면, 팩토리가 무상태로 최종 기본연회비 청구액·면제 사유를 계산해 반환합니다.
   - 상품팩토리 DB에는 고객 개인의 보유 카드 원장을 저장하지 않습니다.
2. **플레이트 재고 소진 — 이벤트 구독 기반 노출 상태 동기화**:
   - 실물 플레이트의 실제 재고 수량(EA), 발주(MOQ), 창고 관리는 외부 재고/제작 시스템이 소유합니다.
   - 상품팩토리는 플레이트(`plateCode`)의 정책적 활성 상태 외에 외부 재고 상태 플래그(`IN_STOCK` / `OUT_OF_STOCK`)만 보유하며, Kafka로부터 `PlateStockDepleted` / `PlateStockRestored` 이벤트를 소비해 해당 플레이트의 발급 가능 여부·노출 상태만 토글합니다.

### 근거 및 트레이드오프 (Rationale & Trade-offs)
- **장점**: 상품팩토리의 단일 책임(정책과 상태 정의)을 엄격히 지키면서도, 실제 카드 도메인의 핵심 예외(`회원별 연회비 면제`, `재고 품절 차단`)를 빠짐없이 동작시킬 수 있습니다.
- **트레이드오프**: 연회비 계산 API를 부르는 쪽이 보유 카드 컨텍스트를 넘겨주어야 하며, 재고 이벤트 유실·지연 시 일시적 상태 불일치 가능성이 있습니다. 이는 Kafka Idempotent Consumer, Dead Letter Queue(DLQ), 어드민 UI 내 Mock 재고 이벤트 트리거로 안전하게 검증·보완합니다.

### 결과 및 후속 조치 (Consequences & Follow-ups)
- 검증/가격 계산 API 요청 스키마에 `MemberContext(heldCards: List<HeldCardSummary>)` 필드를 설계합니다.
- Phase 1 Kafka 토픽 계약에 `inventory.plate-stock.events` 토픽과 `PlateStockDepleted` / `PlateStockRestored` 스키마를 포함합니다.

---

## ADR-003: 비공개 내부 운영 정보의 Non-Goal 분리 및 포트폴리오 표준 연동 코드 규약

- **상태**: Accepted (2026-12-05)

### 배경 (Context)
- [조사 보고서 Q4](../card-product-research/02-options-pricing-and-boundaries.md#q4-고객-청구-비용-vs-내부-운영-정보-구분-추정-금지--현업-확인-사항)에서 확인했듯, 카드 플레이트 자재 원가, 제작사 계약, 제휴사 비용 분담률(Co-funding), 해지 시 공제되는 내부 발급 원가, 카드사 내부 상품/자재코드 및 실제 BIN 체계는 공개 자료로 확인할 수 없습니다.
- 또한 시뮬레이션 역시 **“정책이 규칙대로 동작하는지 보는 정책 동작 시뮬레이션(Policy Dry-Run)”**과 **“원가·조달금리·가맹점 수수료까지 따지는 재무 손익 시뮬레이션(P&L)”**이 구분됩니다.

### 결정 (Decision)
1. **비공개 운영·재무 영역의 명시적 Non-Goal 선언**:
   - 자재 원가, 제작사/퍼소센터 단가, 제휴사 분담률, 해지 공제 내부 원가 산정식, 재무 손익(P&L) 시뮬레이션은 상품팩토리 범위에서 **명시적 Non-Goal로 제외**합니다.
   - 대신 아키텍처상 외부 재무/BI 시스템이 상품팩토리의 정책 스냅샷 이벤트를 구독해 손익을 분석하는 연동 경계만 정의합니다.
   - 상품팩토리 내 시뮬레이터는 고객·기획자 관점의 **정책 동작 시뮬레이션(Policy Dry-Run: 조합 검증, 비용 계산, 거래별 혜택/실적/제외 판정 추적)**에만 집중합니다.
2. **포트폴리오 표준 외부 연동 식별자(Code Convention) 정의**:
   - 실제 카드사 내부 코드 체계를 추정하거나 모방해 실존 코드인 것처럼 서술하지 않습니다.
   - 대신 외부 시스템(발급·승인·재고·청구)과 이벤트를 주고받기 위한 **본 프로젝트 전용 포트폴리오 표준 코드 규약**을 명시적으로 정의해 사용합니다.

| 식별자 키 | 용도 | 포트폴리오 표준 규약 예시 *(가상 규약 명시)* |
| :--- | :--- | :--- |
| `productCode` | 상품 자체의 불변 식별 코드 | `CRD-{SERIES}-{SEQ}` (예: `CRD-HYUNDAI-M24`, `CRD-SHINHAN-MRLIFE`) |
| `plateCode` | 디자인·소재 단위 실물/디지털 플레이트 코드 | `PLT-{PROD}-{MAT}-{SEQ}` (예: `PLT-M24-PVC-01`, `PLT-M24-MTL-01`) |
| `binPrefix` | 카드번호 앞자리(BIN) 대역 매핑 키 | `{6~8자리 숫자 패턴}` (예: `451800` / `524100` — 실존 발급 BIN이 아닌 테스트용 대역) |
| `mccGroupCode` | 가맹점 업종 묶음(업종 프로필) 참조 키 | `MCC_GRP_{CATEGORY}` (예: `MCC_GRP_COFFEE`, `MCC_GRP_CONV_STORE`, `MCC_GRP_UTILITY`) |

### 근거 및 트레이드오프 (Rationale & Trade-offs)
- **장점**: 공개 자료에 없는 원가·분담률을 임의로 지어내 도메인 모델이 왜곡되는 위험을 막고, 실무에서 상품팩토리가 가맹점 MCC 마스터 전체 대신 **업종 그룹 코드(`mccGroupCode`)**를 참조하고 발급·승인 시스템에 표준화된 식별자를 배포하는 현실적인 계약을 명확히 표현할 수 있습니다.
- **트레이드오프**: 수익성(P&L) 화면이 없으므로 경영진용 재무 지표 데모는 제외되지만, 아키텍처 포트폴리오 관점에서는 Bounded Context 순수성이 훨씬 돋보입니다.

### 결과 및 후속 조치 (Consequences & Follow-ups)
- 모든 문서와 코드 주석에서 위 4개 코드 규약은 **실제 카드사 코드가 아닌 본 프로젝트 연동 규약**임을 일관되게 명시합니다.
- 2단계 Golden Samples 작성 시 위 코드 규약을 적용해 4개 실제 카드 데이터를 구조화합니다.

---

## ADR-004: 기술 스택(Kotlin + Spring Boot + PostgreSQL + Kafka + React/Next.js) 및 학습 친화 전략

- **상태**: Accepted (2026-12-05)

### 배경 (Context)
- 본 프로젝트는 완성도 높은 아키텍처 포트폴리오 구현과 동시에, 백엔드 주력 언어로 선택한 **Kotlin과 Spring Boot 학습을 병행**하는 것이 목표입니다.
- 카드 상품 정책은 공통 뼈대(상품 메타, 버전, 생애주기)는 관계형 데이터로 강하게 무결성을 지켜야 하지만, 상품마다 천차만별인 **혜택 조건(시간·요일·구간·예외 목록)·조합 제약 규칙**은 고정 스키마만으로 표현하면 수십 개의 조인 테이블로 과도하게 복잡해집니다.
- 또한 Phase 1은 모듈러 모놀리스 + Outbox + Kafka로 빠르게 완성하되, Phase 2에서 독립 MSA 서비스로 자연스럽게 분리할 수 있어야 합니다.

### 결정 (Decision)
1. **핵심 기술 스택**:
   - **Backend**: **Kotlin + Spring Boot** (Gradle Kotlin DSL)
   - **Database**: **PostgreSQL** — 관계형 테이블(상품 마스터, 버전 메타, 생애주기, Outbox 이벤트, 문서/심의필) + **JSONB**(유연한 혜택 DSL·조합 제약·선택형 룰 페이로드) 하이브리드 저장 전략
   - **Messaging**: **Apache Kafka** + **Transactional Outbox Pattern**
   - **Frontend**: **React / Next.js (TypeScript)** — 어드민 상품 조립기 & 정책 Dry-Run 시뮬레이터 UI
2. **Phase 2 MSA 분리를 대비한 모듈러 모놀리스 패키지 전략**:
   - Phase 1에서부터 내부 도메인 모듈 간 직접 DB 조인이나 엔티티 공유를 금지하고, 공개 인터페이스/DTO 및 도메인 이벤트로만 통신하도록 패키지 경계(`catalog`, `policy`, `relay`, `mock-consumers`)를 강제합니다.
3. **Kotlin 학습 친화적 구현 원칙**:
   - 과도한 연산자 오버로딩, 복잡한 DSL 빌더 매직, 난해한 코루틴 추상화는 초기 단계에서 지양합니다.
   - 카드 도메인과 1:1로 맞닿는 **가독성 높은 관용적 Kotlin 문법**을 우선 채택하고, 구현 시 도메인 개념과의 연결 해설을 함께 문서/코드에 남깁니다.
     - `data class`: 불변 스냅샷(`ProductVersionSnapshot`), 시뮬레이션 결과 객체
     - `sealed interface`: 혜택 유형(`DiscountRule`, `PointRule`, `VoucherRule`), 조건 분기(`TimeWindowCondition`, `DayOfWeekCondition`), 제약 위반 사유를 컴파일 타임 완전성 검사(`when`)로 안전하게 표현
     - `@JvmInline value class` *(또는 명시적 도메인 래퍼)*: `ProductCode`, `Money(KRW)` 등 원시 타입 혼동 방지

### 근거 및 트레이드오프 (Rationale & Trade-offs)
- **장점**: Kotlin의 `sealed interface`와 `when` 분기는 카드 상품팩토리의 다형적 규칙 엔진을 버그 없이 모델링하는 데 Java 대비 매우 간결하며, PostgreSQL `JSONB`는 v1 개인 신용카드에서 v2 체크·법인 확장 시 스키마 마이그레이션 비용을 크게 줄여줍니다.
- **트레이드오프**: Kotlin + JPA(Hibernate) 조합에서는 엔티티 `open` 처리(`kotlin-jpa` 플러그인), `equals/hashCode` 주의 등 초기 학습 포인트가 있으므로, **도메인 코어 모델(순수 Kotlin 불변 객체)과 JPA 영속성 엔티티를 분리**하는 패턴으로 Spring/JPA 함정을 원천 회피합니다.

### 결과 및 후속 조치 (Consequences & Follow-ups)
- PostgreSQL 채택 근거, MySQL 8.0과의 상세 비교 및 전환 시 대체 설계는 [3. 데이터베이스 선정 비교: PostgreSQL vs MySQL 8.0](./03-database-selection-postgresql-vs-mysql.md)에 별도 기록합니다.
- 2단계(Golden Samples 4종 분해) 직후, 도메인 모델링(4단계)에서 순수 Kotlin 도메인 객체 구조와 PostgreSQL 테이블 + JSONB 스키마를 설계합니다.
- 프로젝트 초기화 시 `all-open` / `kotlin-jpa` 설정과 모듈러 모놀리스 Gradle 서브프로젝트/패키지 구조를 함께 정리합니다.

---

> [도메인 조사 목차](../card-product-research/README.md) · [이전: 1. Scope & Bounded Context](./01-scope-and-bounded-context.md) · [다음: 3. DB 선정 비교(PostgreSQL vs MySQL)](./03-database-selection-postgresql-vs-mysql.md)
