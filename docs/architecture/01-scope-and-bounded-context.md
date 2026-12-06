# D1. 카드 상품팩토리 범위 · 경계 · 핵심 유스케이스

- **최초 작성일**: 2026-12-05
- **마지막 사실 확인 및 개정일**: 2026-12-06

> **내비게이션**: [전체 목차](../README.md) · [이전: D0. 1단계 설계 인터뷰 기록](./00-design-interview-log.md) · **현재: D1. 범위·경계·유스케이스** · [다음: D2. 아키텍처 결정 기록(ADR)](./02-architecture-decision-records.md)

---

## 1. 프로젝트 정체성과 목표

본 프로젝트(`card-product-factory`)는 [R0. 도메인 조사 목차](../card-product-research/README.md)의 16개 영역 조사와 [D0. 1단계 설계 인터뷰 기록](./00-design-interview-log.md)을 바탕으로 설계하는 **개인 포트폴리오 겸 아키텍처 학습 프로젝트** 입니다.

### 핵심 강조 역량
1. **도메인 모델링(DDD) & Bounded Context 설계**: 카드 상품 정책을 단일 거대 테이블이 아닌 명확한 책임 경계와 불변 버전 스냅샷 모델로 구조화
2. **백엔드 코어 엔진 구현**: 선언적 옵션 조합 검증, 연회비·발급비 계산, 거래 단위 혜택·실적·제외 규칙 시뮬레이션 엔진
3. **이벤트 기반 연동 아키텍처**: Outbox + 메시지 브로커 기반 정책 배포 및 외부 상태 이벤트 구독(Phase 1 → Phase 2 MSA 확장)
4. **어드민 & 정책 시뮬레이터 UI**: 상품 기획자가 코드를 수정하지 않고 상품을 조립·검증·테스트할 수 있는 웹 UI

### 시스템 정체성
> **Card Product Factory = `Control Plane(상품 정의·불변 버전·생애주기·정책 배포)` + `내장 검증·정책 시뮬레이션 API(조합 검증·연회비/발급비 계산·혜택 Dry-Run)`**

상품팩토리는 카드사 전체 원장이나 실시간 결제 엔진을 대체하지 않으며, **“상품 정책의 단일 진실원천(SSOT, Single Source of Truth)”** 역할을 수행하는 Control Plane이자 정책 판정·시뮬레이션 엔진입니다.

---

## 2. Bounded Context 경계 (IN vs OUT / Non-Goals)

### 내부 모듈(패키지) 경계
v1(Phase 1) 모듈러 모놀리스는 다음 4개의 독립 모듈 경계로 구성하며, Phase 2에서 독립 서비스로 분리할 수 있도록 모듈 간 직접 DB 조인을 금지합니다([ADR-004](./02-architecture-decision-records.md#adr-004-기술-스택kotlin--spring-boot--postgresql--kafka--reactnextjs-및-학습-친화-전략)).
- **`product-catalog`**: 상품 마스터, 불변 버전 스냅샷(`ProductVersion`), 생애주기 상태·5대 발급 플래그, 약관·심의필 메타데이터 관리
- **`policy-engine`**: 옵션 조합 유효성 검증, 연회비·발급비 계산, 거래 단위 혜택·실적·제외 Dry-Run 시뮬레이션
- **`event-relay`**: Outbox 폴링 및 정책 이벤트 발행, 외부 플레이트 재고 이벤트 소비·동기화
- **`mock-consumers`**: Phase 1 E2E 연동 실증용 경량 Mock 소비자(발급·승인·청구/고지·재고 트리거)

### IN: 상품팩토리가 직접 책임지는 영역
1. **Control Plane (상품 정의 · 버전 · 생애주기 관리)**
   - 상품 기본 메타데이터(자금유형, 허용 회원유형, Edition 구분, 기본 유효기간, 연동 코드 규약)
   - 선택 옵션 매트릭스(`국제브랜드 × 발급형태 × 플레이트 × 부가기능 × 회원유형`) 및 조합 제약 선언
   - **불변 버전 스냅샷(`ProductVersion`)** 생성·예약 발효·배포
   - 생애주기 상태 전이:
     - 상품 판매 상태(`Product.salesStatus`): `PREPARING → ON_SALE → DISCONTINUED`
     - 버전 상태(`ProductVersion.versionStatus`): `DRAFT → REVIEW → SCHEDULED / ACTIVE → SUPERSEDED / RETIRED`
   - 단종·판매 제어용 **5대 발급 행위 플래그(`newIssue`, `additionalIssue`, `reissue`, `replacement`, `renewal`) 독립 제어** *(상품 자체의 가족카드 미제공 여부는 옵션 제약 `allowedMemberTypes`로 분리)*
   - 부가서비스 축소·변경 시 **의무유지기간(기본 3년, 구형 상품 예외 5년) 및 6개월 사전고지 리드타임 검증**
   - 약관·상품설명서·핵심설명서·여신금융협회 심의필 메타데이터(심의번호, 유효기간, 법정 의무 경고문구) 매핑
2. **내장 검증 & 정책 동작 시뮬레이션 API (Policy Dry-Run)**
   - **옵션 조합 유효성 검증**: 신청 조합의 발급 가능 여부 및 위반 사유 반환
   - **가격(연회비·발급비) 계산**: 기본연회비(`MEMBER_LEVEL` 3종 하위규칙 / `CARD_LEVEL`, 발급일 분기 포함)·제휴연회비·특수발급비(메탈 등)·모바일 단독 감면 계산
   - **거래 시뮬레이션(Dry-Run)**: 월간 거래 목록을 입력받아 실적 집계(`승인일/매입일/교통 M-2`), `실적 제외 ≠ 혜택 제외`, `할인매출 포함/제외`, `혜택 중복(Stacking) vs 배타`, `취소 소급/접수월 차감`, `선택형 서비스(고정/익월/즉시)`, `신규 유예`, `채워드림/생일월 2배` 판정 근거 추적
   - **스냅샷 조회**: 가입 시점(또는 버전 번호) 기준 적용 조건 및 약관 링크 스냅샷 조회([ADR-001](./02-architecture-decision-records.md#adr-001-불변-버전-스냅샷-5대-발급-플래그-독립-제어-및-예약-발효-규칙-검증))
3. **이벤트 기반 정책 배포 및 외부 상태 동기화**
   - 상품 발행·예약·활성화·플래그 변경·문서 변경 이벤트를 브로커에 배포하고, 외부 재고 시스템의 `PlateStockDepleted` / `PlateStockRestored` 이벤트를 구독해 플레이트 노출 상태 동기화
4. **어드민 & 정책 시뮬레이터 UI**
   - 상품 조립 위저드, 조합 제약 매트릭스 편집기, 버전 타임라인, 정책 Dry-Run 시뮬레이터 화면

### OUT / Non-Goals: 외부 시스템 책임 영역 (팩토리 범위 밖)
| 제외 영역 | 담당 외부 시스템 | 상품팩토리와의 경계 방식 |
| :--- | :--- | :--- |
| **신용심사(CSS) · 개인한도 산정 · 외국인 체류검증** | 신용심사 / 회원원장 시스템 | 팩토리는 상품별 표면 자격 정책(연령·제휴조건)만 정의하고, 개인 신용평점/결제능력 심사는 위임 |
| **실물 제작(퍼소) · 제조사 계약 · 재고 수량 관리** | 카드제작 / 재고관리(WMS) 시스템 | 팩토리는 `plateCode`와 노출 가능 여부만 관리; 실제 재고 수량 차감 없이 소진/복구 이벤트만 구독 |
| **실시간 거래 승인 · 매입 · 정산 · MCC 마스터 관리** | 승인 / 매입 / 가맹점 시스템 | 팩토리는 `mccGroupCode`·`merchantGroupCode` 등 참조 키로 혜택·제외 규칙을 배포하고 Dry-Run만 제공; 실제 승인/매입은 외부 실행 |
| **정기 연회비 배치 청구 · 회계 처리 · 해지 환불 집행** | 청구 / 정산 / 회계 시스템 | 팩토리는 연회비 금액·부과단위·반환/공제 정책과 계산 API를 제공; 실제 청구·1년 미사용 판정·환불 집행은 외부 실행 |
| **포인트 원장 · 5년 소멸 · 현금화 처리** | 포인트 / 마일리지 원장 시스템 | 팩토리는 리워드 통화·적립률 규칙만 정의; 잔액 원장과 소멸 배치는 외부 담당 |
| **자재 원가 · 제조사 단가 · 제휴 분담률 · 재무 손익(P&L) 분석** | 재무 · 경영관리 / BI·DW 시스템 | **명시적 Non-Goal** — 외부 재무/BI 시스템이 상품팩토리의 정책 스냅샷 이벤트를 구독해 손익을 분석하는 구조로 경계 설정 |

---

## 3. System Context Diagram *(기술 스택 세부 선정은 [D2. ADR](./02-architecture-decision-records.md) 참조)*

```mermaid
flowchart LR
    PM["상품 기획자 / 컴플라이언스 담당자"] -->|"상품 조립 · 버전 발행 · 단종 · Dry-Run"| UI["Admin & Policy Simulator UI"]
    UI -->|"REST API"| CORE["Card Product Factory Core (Control Plane + Validation/Simulation Engine)"]

    CORE <-->|"Persistence + Outbox"| DB[("Policy Store & Outbox")]
    CORE -->|"Outbox Relay -> Domain Events"| BROKER["Event Broker"]

    CH["발급 채널 / 비대면 신청 BFF"] -->|"조합 검증 · 연회비/발급비 계산 · 스냅샷 조회"| CORE

    BROKER -->|"ProductVersionPublished / Activated / FlagsUpdated"| MOCK_ISS["Mock 발급 시스템 (원장 · 스냅샷 소비)"]
    BROKER -->|"Policy Rules (Benefit / Exclusion / Caps)"| MOCK_AUTH["Mock 승인·혜택 시스템 (실거래 룰 소비)"]
    BROKER -->|"Fee & Lifecycle Events"| MOCK_BILL["Mock 청구·고지 시스템 (연회비 · 6개월 사전고지)"]
    BROKER -.->|"Policy Snapshot Events (Future Integration)"| EXT_BI["외부 재무/BI 시스템 (P&L 분석 - Non-Goal)"]

    EXT_WMS["외부 플레이트 재고 시스템 (Mock)"] -->|"PlateStockDepleted / Restored"| BROKER
    BROKER -->|"Plate Exposure Sync"| CORE
```

---

## 4. 16개 도메인 조사 결과 기반 v1 MVP vs v2 확장 포인트 매핑

[16개 영역 분류표](../card-product-research/README.md#분류표-개정-요약-초기-10개--확장-16개-영역)를 기준으로, **v1에서는 개인 신용카드를 심화 구현** 하고 **v2 영역은 v1 모델이 막히지 않도록 확장 포인트(Extension Hook)만 구조적으로 확보** 합니다.

| 영역 | 영역명 | v1 MVP 포함 범위 (개인 신용카드 심화) | v2 확장 포인트 (구조적 Hook만 확보) |
| :---: | :--- | :--- | :--- |
| **1** | 상품 기본정보와 분류 | `CREDIT` 자금유형, `INDIVIDUAL_MAIN` / `FAMILY_ADULT`, Edition 구분, 기본 유효기간, 연동 코드 규약 | `CHECK`, `HYBRID_CHECK`, `PREPAID`, `CORPORATE`, `HIPASS_ONLY`, `FAMILY_YOUTH` 확장 |
| **2** | 발급 대상과 신청 조건 | 상품 수준 연령(만 19세 / 만 18세 **재직 예외**), 제휴 자격(멤버십 필수 여부), 중복 보유 단위(`PRODUCT` vs `PRODUCT_AND_BRAND`), 모집 경제적 이익 법정 한도(연회비 100%·평균 1만 원) | 체크카드 연령 분기(비교통 만 7세 / 후불교통 만 12세, 모범규준·내규), 미성년 가족카드(만 12세+, 법령해석 2026-05-04 제도화), 외국인 체류검증 훅, 가족카드 최대 매수 |
| **3** | 국내외 이용 범위와 국제브랜드 | `LOCAL`, 글로벌(`VISA`, `MASTERCARD`, `AMEX`, `UPI`, `JCB`), 토종 해외제휴(`S_AND`, `URS`, `K_WORLD`), 브랜드 등급(`PLATINUM`, `SIGNATURE`, `WORLD`), 출시 시점별 Visa 수수료(1.0%/1.1%)·해외서비스 수수료 속성 | `BC_GLOBAL`(BC망 연계), 브랜드별 컨택리스·해외 ATM 우대·체크/환율선택서비스 환율 메타데이터 |
| **4** | 디자인, 캐릭터, 소재 | 기본·친환경(`ECO`)·캐릭터 디자인, 메탈 플레이트(재발급·갱신 동일 과금, 브랜드·본인·기간 한정 제약), 점자카드 | 제고/제휴 종료 시 대체 플레이트(`fallbackPlateCode`), 포토·LED 수수료 세부 원문 반영 |
| **5** | 실물·모바일 발급 형태와 부가 기능 | 실물(`PHYSICAL`), 모바일 단독(`MOBILE_ONLY`), 즉시선사용 여부, 후불교통, Apple Pay 지원 브랜드 조건, 모바일 단독 제약(`오프라인·해외 일부 가맹점·특수실물 제한` + 상품별 `가족·후불교통` 제한) | 체크카드 ATM 현금카드(`CASH_IC`) 기능, 실물 하이패스, 모바일→실물 전환 이력 |
| **6** | 연회비와 각종 발급·이용 비용 | 기본+제휴 연회비 분리, `MEMBER_LEVEL`(3종 하위규칙) vs `CARD_LEVEL`(발급일 분기 포함), 혜택형×브랜드별 차등, 가족카드 연회비, 특수발급비, 일할 반환·공제 규칙 | 체크카드 회원별 연간 재발급 초과 수수료(예: 연 3회 초과 4회차 2,000원), SMS 월정액 비용 |
| **7** | 혜택, 실적, 한도와 예외 | 청구할인/캐시백/자사포인트/마일리지/바우처, `승인일/매입일/교통 M-2`, `실적제외 ≠ 혜택제외`, `할인매출 실적포함/제외`, `혜택 중복(Stacking) vs 배타`, `취소 소급/접수월`, `신규 유예`, `채워드림/생일월 2배`, `mccGroupCode`·`merchantGroupCode`·`paymentChannelCode`·`storeLocationType`·`billingType` 조건, 시간·요일·횟수·건당·통합한도 | 항공사 마일리지 전환율 상세, 바우처 사용처 실시간 검증 |
| **8** | 선택형 서비스 | 발급 시 고정(`FIXED_AT_ISSUANCE`), 월별 변경(**익월 1일 `NEXT_MONTH_1ST`** vs **즉시 `IMMEDIATE`**), 변경 주체·월 횟수 제한 | 즉시 적용형 월중 변경 시 기사용 한도 이월/차감 및 미매입 정산 세부 규칙(원문 확보 후) |
| **9** | 상품 출시·변경·판매 중단·갱신 | `Product.salesStatus` & `ProductVersion.versionStatus` 분리, 예약 발효 + **의무유지(3년/구형 5년)·6개월 사전고지** 검증, **5대 발급 플래그 독립 제어**, 갱신 통보 메타정책 | 휴면카드(1년 무실적→통보→이용정지·갱신제한) 연계 배치, 단종 후 대체 상품 자동전환 매핑 |
| **10** | 약관과 상품설명서의 적용 관계 | 문서 계층(`강행법규 → 개별약관 → 표준약관 → 상품설명서/핵심설명서`), 버전 스냅샷별 약관·문서 링크 매핑 | 발급 시점 약관 PDF 스냅샷 및 전자문서시스템(EDMS) 연동 |
| **11** | (신규) 결제망·매입망 및 자금원 스위칭 | v1에서는 `OWN_NETWORK` 기본값 및 확장 필드만 유지 | 독자망 vs `BC_NETWORK`, 체크+소액신용 하이브리드(30만 원·타사 2개사 제한 안내), 트래블로그 외화 스위치, 결제계좌 제약 |
| **12** | (신규) 다중 카드 결합·종속·매핑 | **종속 플레이트(메탈→기본카드 유효기간 공유·동시해지)** 및 **가족카드(본인한도 공유, 실적합산 vs 별도)** v1 포함 | 세트카드(2장 실적합산, 1장 해지 시 단독전환), 원카드 멀티매핑(알파원) |
| **13** | (신규) 이용 통제와 금융·결제 기본 스펙 | 결제일별 이용기간 메타(14일 등), 일시불/할부/무이자/부분무이자 허용 여부, 해외원화결제(DCC) 차단 지원 여부 | 청소년/법인 클린카드 MCC 화이트·블랙리스트 통제, 리볼빙·현금서비스·카드론·연체금리(대부업법 시행령 제9조④·연 20% 상한) |
| **14** | (신규) 제휴 생태계·공공 바우처 연동 | 제휴 멤버십 필요 여부, 자사 vs 제휴포인트 유형 구분 | 국민행복카드·K-패스(외부 등록) 바우처 인터페이스 |
| **15** | (신규) 유료·무료 부가옵션 및 제3자 서비스 | 국제브랜드 등급 서비스 참조 설명 | 유료 SMS vs 앱푸시, 선지급 포인트(M 긴급적립), 별도 약관 연계 보험 |
| **16** | (신규) 규제·소비자보호·공시·심의 | 여신금융협회 심의필 번호·심의 유효기간, 법정 의무 경고문구 메타, 점자 안내장 지원 여부 | 금소법 청약철회권(14일)·위법계약해지권(1년/5년)·금리인하요구권·자료열람요구권·개인신용평가대응권 처리 워크플로우 |

---

## 5. 단계 체계 및 진화형 아키텍처 로드맵

### 작업 단계(Step) · 아키텍처 단계(Phase) · 상품 범위(v1/v2) 대응표
| 구분 | Phase 1 *(v1 우선 구현)* | Phase 2 *(MSA 확장)* |
| :--- | :--- | :--- |
| **아키텍처 형태** | 모듈러 모놀리스(`product-catalog`, `policy-engine`, `event-relay`, `mock-consumers`) + Outbox + 브로커 + UI | 독립 배포 서비스 분리(`product-catalog-service`, `policy-evaluation-service`, `mock-issuance-service` 등, HTTP + 이벤트 통신) |
| **포함 상품 범위** | **v1**: 개인 신용카드 심화 (Step 1~4로 완성) | **v1 + v2 확장**: 체크·하이브리드·법인·청소년 가족·바우처 등 순차 확장 |

---

## 6. 핵심 유스케이스 & Golden Samples 5종

### v1 핵심 유스케이스
1. **UC-01 상품 조립 및 불변 버전 발행**: 기획자가 기본정보·옵션 매트릭스·연회비·혜택규칙·약관/심의필을 구성해 `ACTIVE` 불변 스냅샷으로 발행하고 이벤트를 배포
2. **UC-02 옵션 변경·단종 및 법령 검증**: 부가서비스 축소·변경 시 의무유지기간(3년/구형 5년)·6개월 사전고지 규칙을 검증해 `SCHEDULED` 예약하고, 단종 시 **5대 발급 플래그(`newIssue`, `additionalIssue`, `reissue`, `replacement`, `renewal`)** 를 독립 설정
3. **UC-03 발급 가능 조합 검증 & 연회비/발급비 계산**: 신청 채널이 보낸 `(productCode, brand, formFactor, plateCode, memberType, features, memberContext)` 입력에 대해 유효성, 제약 위반 사유, 부과 단위별 비용을 응답
4. **UC-04 거래 시뮬레이션(Policy Dry-Run)**: 가상의 전월/당월 거래 내역을 넣어 할인·적립·중복적용·실적·취소·유예 판정 근거를 단계별로 추적
5. **UC-05 시점/버전 스냅샷 조회**: 특정 가입 시점 또는 버전 번호 기준의 약관·연회비·혜택 스냅샷 반환

### 2단계 검증 기준: Golden Samples 5종 ([G0. Golden Samples 목차](../golden-samples/README.md))
1. **현대카드 M (2024 리뉴얼)** (`CRD-HYUNDAI-M24`)
2. **신한카드 Mr.Life** (`CRD-SHINHAN-MRLIFE`)
3. **KB국민 My WE:SH** (`CRD-KB-MYWESH`)
4. **신한카드 The BEST-F** (`CRD-SHINHAN-BESTF`)
5. **하나카드 원더카드 2.0 (FREE+)** (`CRD-HANA-WONDER2`)

---

> **내비게이션**: [전체 목차](../README.md) · [이전: D0. 1단계 설계 인터뷰 기록](./00-design-interview-log.md) · **현재: D1. 범위·경계·유스케이스** · [다음: D2. 아키텍처 결정 기록(ADR)](./02-architecture-decision-records.md)
