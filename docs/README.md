# 카드 상품팩토리 (`card-product-factory`) 문서 전체 목차

- **최초 작성일**: 2026-12-05
- **마지막 사실 확인 및 개정일**: 2026-12-06
- **단일 진실원천(SSOT) 위치**: 저장소 `docs/` 디렉터리 (모든 문서 간 링크는 저장소 내 **상대 경로 `.md`** 사용)

> **내비게이션**: **현재: 전체 목차** · [다음: R0. 도메인 조사 목차](./card-product-research/README.md)

---

## 1. 문서 목록 (R0 ~ R3 · D0 ~ D3 · G0 ~ G2)

| ID | 분류 | 문서 제목 | 파일 | 핵심 내용 |
| :---: | :--- | :--- | :--- | :--- |
| **R0** | 도메인 조사 | [도메인 조사 목차 및 분류표](./card-product-research/README.md) | `card-product-research/README.md` | 3단계 조사 방법, 사실 구분 라벨 원칙, 16개 영역 개정 분류표 |
| **R1** | 도메인 조사 | [카드 상품 구성 요소 16개 영역 상세 조사](./card-product-research/01-product-components-taxonomy.md) | `card-product-research/01-product-components-taxonomy.md` | 16개 영역별 `쉬운 설명 → 실제 사례 → 달라지는 조건 → 출처` |
| **R2** | 도메인 조사 | [동일 상품 선택 축·비용·내부 운영·사실 구분](./card-product-research/02-options-pricing-and-boundaries.md) | `card-product-research/02-options-pricing-and-boundaries.md` | Q1~Q4 심층 정리, 충돌·미확인·해당 없음·통념 정리표 |
| **R3** | 도메인 조사 | [상품팩토리 책임 경계 및 후속 조사 과제](./card-product-research/03-factory-boundary-and-next-steps.md) | `card-product-research/03-factory-boundary-and-next-steps.md` | 경계 질문 8건(`B1~B8`) ADR 추적, 신규 발견 및 미확인 영역 |
| **D0** | 아키텍처 설계 | [1단계 설계 인터뷰 기록 및 결정 주체 요약](./architecture/00-design-interview-log.md) | `architecture/00-design-interview-log.md` | 사전·Round 1·Round 2 인터뷰 Q&A, 사용자 vs AI 결정 주체 |
| **D1** | 아키텍처 설계 | [카드 상품팩토리 범위·경계·핵심 유스케이스](./architecture/01-scope-and-bounded-context.md) | `architecture/01-scope-and-bounded-context.md` | Control Plane + 시뮬레이터 BC, v1 vs v2 16개 영역 매핑, UC-01~05 |
| **D2** | 아키텍처 설계 | [아키텍처 결정 기록 (ADR-001 ~ ADR-006)](./architecture/02-architecture-decision-records.md) | `architecture/02-architecture-decision-records.md` | 버전·생애주기, 외부 상태 경계, 코드 규약, 기술 스택, Outbox, 도구·보조 경계 |
| **D3** | 아키텍처 설계 | [데이터베이스 선정 비교: PostgreSQL vs MySQL 8.0](./architecture/03-database-selection-postgresql-vs-mysql.md) | `architecture/03-database-selection-postgresql-vs-mysql.md` | ADR-004 사후 근거 정리, SQL 패턴 비교, MySQL 8.0 대체 설계 |
| **G0** | Golden Samples | [Golden Samples 목차 및 5종 교차 비교](./golden-samples/README.md) | `golden-samples/README.md` | 대표 신용카드 5종 가상 코드 규약 및 핵심 속성 교차 매트릭스 |
| **G1** | Golden Samples | [대표 시중 신용카드 5종 상세 정책 명세](./golden-samples/01-golden-samples-detailed-specs.md) | `golden-samples/01-golden-samples-detailed-specs.md` | 5종 카드 8개 표준 섹션 분해 및 Golden Test Cases 19건 |
| **G2** | Golden Samples | [5종에서 추출한 13대 도메인 모델링 요구사항](./golden-samples/02-extracted-domain-modeling-requirements.md) | `golden-samples/02-extracted-domain-modeling-requirements.md` | 단순 모델이 깨지는 지점 13가지와 Kotlin/DB 설계 계약 |

---

## 2. 용어 체계: 작업 단계(Step) · 아키텍처 단계(Phase) · 상품 범위(v1/v2)

문서 전반에서 혼동하지 않도록 **작업 순서(Step)**, **아키텍처 진화 단계(Phase)**, **상품 기능 범위(v1/v2)** 를 다음 표와 같이 분리해 사용합니다.

| 구분 | 식별자 | 의미 | 현재 상태 |
| :--- | :--- | :--- | :--- |
| **조사 절차** | 조사 1~3단계 | 공개 자료 수집·교차 비교·분류표 개정 (R0~R3 산출) | 완료 (2026-12-06 현행화) |
| **작업 단계** | **Step 1** | 범위·Bounded Context·설계 인터뷰·ADR 확정 (`D0~D3`) | 완료 |
| **작업 단계** | **Step 2** | 대표 신용카드 5종 Golden Samples 분해 (`G0~G2`) | 완료 |
| **작업 단계** | **Step 3** | 핵심 유스케이스 API · 상태 전이도 · Kafka 이벤트 스키마 확정 | 예정 |
| **작업 단계** | **Step 4** | Kotlin 도메인 모델 · PostgreSQL(JSONB) DDL · 테스트 구현 | 예정 |
| **아키텍처 단계** | **Phase 1** | 모듈러 모놀리스(`product-catalog`, `policy-engine`, `event-relay`, `mock-consumers`) + Outbox + Kafka + UI | v1 구현 우선 |
| **아키텍처 단계** | **Phase 2** | `product-catalog-service`, `policy-evaluation-service`, `mock-issuance-service` 등 독립 서비스 MSA 분리 | Phase 1 이후 확장 |
| **상품 범위** | **v1** | 개인 신용카드 심화 (`CREDIT`, `INDIVIDUAL_MAIN`, `FAMILY_ADULT`) | Phase 1 구현 대상 |
| **상품 범위** | **v2** | 체크·하이브리드·법인·청소년 가족·공공바우처·세트카드·외화 스위치·유료 부가옵션 | 구조적 확장 Hook 확보 |

---

> **내비게이션**: **현재: 전체 목차** · [다음: R0. 도메인 조사 목차](./card-product-research/README.md)
