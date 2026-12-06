# D0. 1단계 설계 인터뷰 기록 및 결정 주체 요약

- **인터뷰 진행일**: 2026-12-05
- **문서 작성 및 보완일**: 2026-12-06

> **내비게이션**: [전체 목차](../README.md) · [이전: R3. 책임 경계 및 후속 과제](../card-product-research/03-factory-boundary-and-next-steps.md) · **현재: D0. 1단계 설계 인터뷰 기록** · [다음: D1. 범위·경계·유스케이스](./01-scope-and-bounded-context.md)

본 문서는 [D1. 범위·경계·유스케이스](./01-scope-and-bounded-context.md) 및 [D2. 아키텍처 결정 기록(ADR)](./02-architecture-decision-records.md)의 결정 근거를 추적할 수 있도록, 1단계 설계 인터뷰에서 오간 질문·답변과 결정 주체를 기록합니다.

---

## 1. 1단계 설계 인터뷰 질문 및 답변 기록

| 라운드 | 질문 주제 | 선택지 및 논의 내용 | 사용자 확정 답변 | 반영 문서 |
| :---: | :--- | :--- | :--- | :--- |
| **사전 1** | 포트폴리오 핵심 강조 역량 | ① DDD·아키텍처 설계 ② 백엔드 코어 엔진 ③ 어드민 UI 풀스택 ④ 이벤트 기반 연동 | ① + ② + ④ 선택 + **어드민/시뮬레이터 UI도 깔끔하게 포함** | [D1 §1](./01-scope-and-bounded-context.md#1-프로젝트-정체성과-목표) |
| **사전 2** | 시작 단계 | 1단계(경계·MVP·ADR) 먼저 vs 2단계(카드 분해) 먼저 vs 병행 | **1단계(경계·MVP·ADR) 확정 후 2단계(대표 카드 분해) 진행** | [전체 목차 §2](../README.md#2-용어-체계-작업-단계step--아키텍처-단계phase--상품-범위v1v2) |
| **사전 3** | 1단계 진행 방식 | 인터뷰 방식 vs 초안 선제시 | **인터뷰 방식으로 하나씩 질문받아 확정 후 문서화** | 본 문서(D0) |
| **R1-1** | 상품팩토리 Bounded Context | Control Plane + 내장 검증·시뮬레이션 API vs 순수 Control Plane vs 통합 코어 원장 | **Control Plane + 내장 검증·시뮬레이션 API** 선택 | [D1 §2](./01-scope-and-bounded-context.md#2-bounded-context-경계-in-vs-out--non-goals) |
| **R1-2** | v1 MVP 상품 유형 범위 | 개인 신용카드 심화 vs 체크 포함 vs 법인·바우처 전체 | **v1은 개인 신용카드에 집중** *(체크·법인·공공바우처는 v2 확장 포인트만 확보)* | [D1 §4](./01-scope-and-bounded-context.md#4-16개-도메인-조사-결과-기반-v1-mvp-vs-v2-확장-포인트-매핑) |
| **R1-3** | 혜택·실적·선택형 깊이 | 선언적 스키마+거래 시뮬레이터 vs 유효성 검증 중심 vs 단순 정률·정액 | **선언적 규칙 스키마 + 실제 거래 시뮬레이터로 엣지케이스 검증** | [D1 §2](./01-scope-and-bounded-context.md#2-bounded-context-경계-in-vs-out--non-goals) |
| **R1-4** | 이벤트 연동 구현 방식 | ① Outbox+Kafka+경량 Mock 소비자 vs ② 독립 MSA 분리 vs ③ 단일 서비스+문서 | **Phase 1(Outbox+Kafka+Mock) 먼저 구현 후 Phase 2(독립 서비스 MSA 분리)로 확장** | [D1 §5](./01-scope-and-bounded-context.md#5-단계-체계-및-진화형-아키텍처-로드맵) |
| **R2-1** | `[ADR-001]` 버전·단종 전략 | 불변 스냅샷+독립 플래그+예약 발효(3년·6개월 검증) vs 단순 버전(v1, v2) | **불변 스냅샷 + 발급 행위 플래그 독립 제어 + 예약 발효(3년·6개월 검증)** | [ADR-001](./02-architecture-decision-records.md#adr-001-불변-버전-스냅샷-5대-발급-플래그-독립-제어-및-예약-발효-규칙-검증) |
| **R2-2** | `[ADR-002]` 외부 상태 경계 | 정책·노출 상태만 소유(컨텍스트 입력/재고 이벤트 구독) vs 팩토리 DB 내 보유카드·재고 직접 관리 | **팩토리는 정책·노출 상태만 소유 (무상태 컨텍스트 입력 / 재고 이벤트 구독)** | [ADR-002](./02-architecture-decision-records.md#adr-002-외부-상태-의존-규칙회원별-기본연회비플레이트-재고의-책임-경계) |
| **R2-3** | `[ADR-003]` 비공개 운영·원가 처리 | 원가·분담률 Non-Goal 제외+연동 코드 규약 정의 vs 가상 원가로 수익성(P&L) 시뮬레이션 포함 | *"무슨 말인지 모르겠어."* → 재설명 후 *"보통 상품팩토리에 가상원가/제휴 부담률까지 포함해서 시뮬레이션 기능도 만들어주나?"* 질문 → 실무 분리(정책 Dry-Run vs 재무 P&L) 확인 후 **Non-Goal 분리 확정** | [ADR-003](./02-architecture-decision-records.md#adr-003-비공개-내부-운영-정보의-non-goal-분리-및-포트폴리오-표준-연동-코드-규약) |
| **R2-4** | `[ADR-004]` 기술 스택 및 언어 | Java/Kotlin+Spring Boot vs NestJS vs Go/Python vs 미정 | **Kotlin + Spring Boot + PostgreSQL + Kafka + React/Next.js** 선택 + *"코틀린을 잘 몰라 학습도 같이 하고 싶어"* 의사 반영 | [ADR-004](./02-architecture-decision-records.md#adr-004-기술-스택kotlin--spring-boot--postgresql--kafka--reactnextjs-및-학습-친화-전략) |
| **R2-4 보충** | DB 재검토 (PostgreSQL vs MySQL) | *"굳이 postgresql로 설정한 이유가 있어? mysql도 있잖아"* 질의 후 4가지 패턴 비교 및 MySQL 대체안 검토 | 비교 설명 및 문서 작성 요청 뒤 **PostgreSQL 유지 최종 확정** | [D3. DB 선정 비교](./03-database-selection-postgresql-vs-mysql.md) |
| **2단계 진입** | Golden Samples 카드 선정 | 기본 3종(현대 M, 신한 Mr.Life, KB My WE:SH) + A(BEST-F) / B(원더카드) / C(둘 다, 5종) | **C 선택 (총 5종: 현대 M 2024, 신한 Mr.Life, KB My WE:SH, 신한 The BEST-F, 하나 원더카드 2.0)** | [G0. Golden Samples](../golden-samples/README.md) |

---

## 2. 결정 주체 구분 (사용자 직접 선택 vs AI 제안 채택)

포트폴리오 문서 리뷰 시 각 결정이 어디에서 비롯되었는지 투명하게 구분합니다.

| 결정 대상 | 사용자(사람)가 직접 선택한 사항 | AI가 제안해 채택되거나 후속 문서에서 구체화한 사항 |
| :--- | :--- | :--- |
| **Scope & 로드맵 (`D1`)** | • 어드민/시뮬레이터 UI 포함<br>• Phase 1(Outbox+Kafka+Mock) → Phase 2(MSA) 순차 확장<br>• 1단계 확정 → 2단계 5종 분해 순서 | • Control Plane + 내장 검증·시뮬레이터 API 경계<br>• v1 개인 신용카드 중심 및 16개 영역 v2 확장 포인트 매핑 |
| **ADR-001** | 추천안 채택 (불변 스냅샷·독립 플래그·예약 발효) | • 불변 스냅샷 vs 변경 가능 전이 필드 구분, 5대 발급 플래그(`replacement` 추가), `ACTIVE` 1개·기간 비중복 원칙은 리뷰 후 명문화 |
| **ADR-002** | 추천안 채택 (보유 컨텍스트 입력 / 재고 이벤트 구독) | • `MemberContext`, `PlateStockDepleted`/`PlateStockRestored` 인터페이스 및 `MEMBER_LEVEL` 3종 하위 규칙 세분화 |
| **ADR-003** | 실무 손익 분리 질문·검토 후 **원가/분담률 Non-Goal 분리** 직접 확정 | • 정책 Dry-Run vs 재무 P&L 분리 구조, 포트폴리오 표준 코드 규약(`productCode`, `plateCode`, `binPrefix`, `mccGroupCode` 등) |
| **ADR-004 ~ 006** | • **Kotlin + Spring Boot** 직접 선택(학습 병행)<br>• MySQL 질의 및 비교 확인 후 **PostgreSQL 유지** 직접 확정 | • PostgreSQL `JSONB + GIN` / `EXCLUDE USING gist` / `SKIP LOCKED` 활용 제안<br>• Flyway, Hibernate 6 `@JdbcTypeCode`, Testcontainers, Outbox 순서·복구 규칙(`ADR-005`, `ADR-006`으로 분리 확정) |

---

> **내비게이션**: [전체 목차](../README.md) · [이전: R3. 책임 경계 및 후속 과제](../card-product-research/03-factory-boundary-and-next-steps.md) · **현재: D0. 1단계 설계 인터뷰 기록** · [다음: D1. 범위·경계·유스케이스](./01-scope-and-bounded-context.md)
