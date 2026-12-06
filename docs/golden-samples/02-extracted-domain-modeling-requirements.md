# 2. 5종 Golden Samples에서 추출한 12대 도메인 모델링 요구사항

> **내비게이션**: [Golden Samples 목차](./README.md) · [이전: 1. 5종 상세 정책 명세](./01-golden-samples-detailed-specs.md) · **현재: 2. 도메인 모델링 요구사항**

실제 시중 카드 5종을 분해한 결과, 단순한 “연회비 컬럼 1개 + 할인율 컬럼 1개” 스키마로는 **단 1장의 실제 카드도 제대로 표현할 수 없음**이 드러났습니다.  
아래 **12가지 요구사항**은 4단계(Kotlin 도메인 모델 & PostgreSQL 스키마 설계)에서 반드시 만족해야 할 구조적 계약입니다.

---

## 12대 도메인 모델링 요구사항

### 1. 다축 연회비 매트릭스 & 동적 애드온 연회비
- **발견 근거**: 신한 The BEST-F(혜택형×브랜드 4종 + 가족 5만 + `MEMBER_LEVEL` 기본 5k 면제), KB My WE:SH(실물 15k vs 모바일 단독 9k), 신한 Mr.Life(S& 15k vs VISA 18k), 하나 원더카드 2.0(기본 12k + 혜택플러스 애드온 선택 시 제휴 7.9k 추가).
- **단순 모델이 깨지는 지점**: `annualFee: Int` 단일 필드로는 “선택한 옵션 조합 + 고객의 선택형 애드온 + 기존 카드 보유 컨텍스트(`MEMBER_LEVEL` vs `CARD_LEVEL`)”에 따라 가격이 달라지는 현상을 담을 수 없음.
- **필수 설계**: `FeeSchedule`을 `(MemberType × Brand × RewardVariant × FormFactor)` 매트릭스 + `OptionalAddonFee` + `baseFeeBillingUnit(MEMBER_LEVEL | CARD_LEVEL)` + `memberContext` 입력 평가 구조로 모델링.

### 2. 종속 플레이트(Companion Plate) 모델
- **발견 근거**: 현대카드 M 메탈 플레이트 (`10만 원/10만 M`, 최초·재발급·갱신 동일 과금, 본인+특정 브랜드 한정, 기본 플라스틱과 유효기간 공유·동시 해지, 일부 ATM 제약).
- **단순 모델이 깨지는 지점**: 플레이트를 단순한 색상/디자인 문자열(`designName`)로만 두면, “본인만 가능 · 특정 브랜드 전용 · 기본 플레이트에 종속 · 재발급/갱신 시 10만 원 반복 부과” 규칙을 검증할 수 없음.
- **필수 설계**: `PlateOption`에 `materialType`, `issuanceFeeByTrigger(NEW/REISSUE/RENEWAL)`, `allowedBrands`, `allowedMemberTypes`, `requiresBasePlate(isDependent)`, `exposureStatus(IN_STOCK/OUT_OF_STOCK)` 포함.

### 3. 다중 리워드 통화(Multi-Currency Reward)
- **발견 근거**: 신한 The BEST-F 마일리지형은 전 가맹점 **대한항공 마일리지(`MILEAGE`)**와 요식/커피 **마이신한포인트(`POINT`)**를 한 카드에 동시 적립; Mr.Life·My WE:SH·원더카드는 **청구할인/캐시백(`KRW`)**; The BEST-F 기프트는 **`VOUCHER`**.
- **단순 모델이 깨지는 지점**: 카드당 적립 통화가 1개라고 가정하면 마일리지+마이신한포인트 병행 카드가 모델링 불가.
- **필수 설계**: 각 `BenefitRule` 단위로 `RewardCurrency(KRW_DISCOUNT, KRW_CASHBACK, POINT, AIRLINE_MILEAGE, VOUCHER)`를 소유.

### 4. 정률(%) 외 단가·단위 기반 계산(Unit-Based Calculation)
- **발견 근거**: 신한 Mr.Life 주유(**리터당 60원**, 단가/리터 입력 기반), 신한 The BEST-F 마일리지(**1,500원당 1마일리지**, 스텝 나눗셈), 연 1회 바우처 정액.
- **단순 모델이 깨지는 지점**: `ratePercent: Double`만으로는 리터당 60원이나 1,500원당 1마일을 표현할 수 없음.
- **필수 설계**: Kotlin `sealed interface BenefitFormula`로 `PercentageRate`, `PerUnitAmount(unitAmountKRW, rewardPerUnit)`, `PerLiterDiscount(wonPerLiter)`, `FixedVoucher`를 다형성으로 분리.

### 5. 한도 초과 Fallback 체인
- **발견 근거**: 현대카드 M(2024) — 5% 추가적립(월 1만 M포인트 한도)을 다 채운 이후의 거래는 0P가 아니라 **기본 혜택 1.5%(무제한)로 자동 폴백**.
- **단순 모델이 깨지는 지점**: 한도 소진 시 즉시 `0원`으로 끝내는 엔진은 나머지 금액의 1.5% 적립을 누락함(게다가 한 거래가 한도 경계를 넘어가면 일부는 5%, 잔여는 1.5%로 분할 계산될 수도 있음).
- **필수 설계**: `BenefitRule`에 `fallbackRuleId: String?` 및 분할 계산(Split-on-Cap) 옵션 부여.

### 6. 복합 조건부 혜택 권한 Guard
- **발견 근거**: 신한 The BEST-F 더라운지 무제한 무료는 **`[마일리지형] × [VISA] × [본인카드]` 3중 조건**을 전부 만족해야 활성화.
- **단순 모델이 깨지는 지점**: 혜택이 상품(`productCode`)에만 붙어 있으면 캐시백형이나 가족카드에도 라운지가 노출됨.
- **필수 설계**: 모든 혜택 규칙이 선택적 `EligibilityGuard(allowedBrands, allowedMemberTypes, allowedRewardVariants, allowedFormFactors)`를 가질 수 있도록 설계.

### 7. 다차원 한도 스코프 & 적용 순서(`매입 순서`)
- **발견 근거**: 신한 Mr.Life(건당 1만/5만 상한, 일 1회, 월 5/10회, 영역별 월 통합한도, 전표 매입 순서 적용) & KB My WE:SH(건당 2.5k + 월 5k + 영화 연 4회·연 2만 원).
- **단순 모델이 깨지는 지점**: `monthlyLimit: Int` 단일 필드로는 건당 승인금액 캡, 일/월/연 횟수 캡, 여러 규칙이 하나의 월 통합한도 풀(Pool)을 공유하는 구조를 못 다룸.
- **필수 설계**: `CapBucket(POOL_ID)` 기반 다차원 한도(`PER_TX_BASE_CAP`, `PER_TX_BENEFIT_CAP`, `DAILY_COUNT`, `MONTHLY_COUNT`, `MONTHLY_AMOUNT`, `ANNUAL_COUNT`, `ANNUAL_AMOUNT`) 및 거래 정렬 기준(`CLEARING_ORDER` vs `APPROVAL_ORDER`) 모델링.

### 8. 거래 유형별 실적 산정 시점 분화
- **발견 근거**: 신한 Mr.Life — 국내 일반(**전월 승인일**), 교통(**전전월 M-2**), 해외(**매입일자**); 현대 M — 할부(**최초 승인월 전액**).
- **단순 모델이 깨지는 지점**: 모든 거래를 무조건 `approvalDate`로 월 집계하면 Mr.Life의 교통·해외 실적 계산이 틀림.
- **필수 설계**: `PerformanceAggregationPolicy`에 `txCategory(DOMESTIC_GENERAL, TRANSIT, OVERSEAS, INSTALLMENT) -> DateBasis(APPROVAL_MONTH, CLEARING_MONTH, M_MINUS_2_MONTH)` 매핑 테이블 구비.

### 9. `실적 제외 ≠ 혜택 제외` 분리 + 규칙별 조건부 실적 포함 플래그
- **발견 근거**:
  - 현대 M: 아파트관리비·도시가스·4대보험은 **적립 제외(0P)**이지만 **전월 실적에는 포함**.
  - 신한 Mr.Life: 할인매출 **실적 포함**.
  - KB My WE:SH: 할인매출 **전체 실적 제외**.
  - 하나 원더카드 2.0: 원칙적 혜택매출 실적 제외이나 **전가맹점 ≤1.0% · 간편결제 ≤1.2% 혜택 매출은 실적 포함**.
- **단순 모델이 깨지는 지점**: 단일 `excludedMccGroups` 리스트만 두면 “혜택은 0인데 실적은 인정” 또는 “이 혜택 규칙을 탄 매출만 실적에서 제외”를 표현할 수 없음.
- **필수 설계**: ① `performanceExcludedTargets`와 `benefitExcludedTargets`를 완전 분리, ② 각 `BenefitRule`에 `countsTowardPerformance: Boolean` 플래그(또는 상품 기본값 + 규칙별 오버라이드) 부여.

### 10. 취소 소급 차감 & 부분 무이자할부 처리
- **발견 근거**: 현대카드 M — 매출 취소 시 취소월이 아닌 **원래 승인월 실적에서 소급 차감**(익월 혜택 자격 재판정), 부분 무이자할부는 **수수료 납부 개월분만 적립**.
- **단순 모델이 깨지는 지점**: 당월 순매출(`승인 - 취소`)만 합산하는 시뮬레이터는 전월 결제분을 다음 달에 취소했을 때의 소급 영향을 재현 못 함.
- **필수 설계**: Dry-Run 시뮬레이터 거래 입력 모델에 `originalApprovalDate`(취소 원거래 승인일)와 `installmentType(LUMP_SUM, INTEREST_BEARING, INTEREST_FREE, PARTIAL_INTEREST_FREE)` 포함.

### 11. 신규 유예기간 파라미터화 & 상호 배타 특화 규칙
- **발견 근거**:
  - 유예기간 기산점/비율 차이: 현대 M(**수령등록월+익월**, 100% 유예), 신한 Mr.Life(**사용등록월+익월**, 30~50만 구간), 하나 원더2(**최초사용등록일~다음달 말일**, 40~80만 구간), KB My WE:SH(**최초사용등록일~다음달 말일**, **1구간 한도의 50% 비율** + 등록월 40만 달성 시 익월 100%).
  - 상호 배타 규칙: KB My WE:SH `Happy Birth Month(더욱진심 한도 2배)` 활성 월에는 `전월실적 채워드림(35~40만 구제, 신청 익일~월말)` 신청 불가.
- **단순 모델이 깨지는 지점**: 유예기간을 `graceMonths = 2` 불리언 하나로 두면 My WE:SH의 50% 비율이나 원더2/Mr.Life의 지정 구간 매핑이 불가.
- **필수 설계**: `GracePeriodPolicy(anchorEvent, endRule, grantedTierId, limitRatioPercent, earlyAchievementOverride)` 및 `SpecialModifier` 상호 배타(`mutuallyExclusiveWith`) 선언.

### 12. 선택형 서비스 반영 시점 3분화 & 단종 4대 행위 플래그 실증
- **발견 근거**:
  - 선택형 반영 시점: 신한 The BEST-F(**`FIXED_AT_ISSUANCE`**), KB My WE:SH(**`NEXT_MONTH_1ST`**, 월 1회), 하나 원더카드 2.0(**`IMMEDIATE`**, 월 1회).
  - 단종 4대 플래그: 신한 The BEST-F가 2026-06-25 17시에 `NEW_ISSUE=false`, `RENEWAL=false`이면서 `REISSUE=true`로 전환된 실제 사례.
- **단순 모델이 깨지는 지점**: 선택형 옵션을 단순 업데이트하면 “당월 15일에 바꿨을 때 오늘 결제에 적용되나, 다음 달 1일에 적용되나?”가 깨짐.
- **필수 설계**: `SelectableGroup(selectionTiming = FIXED_AT_ISSUANCE | NEXT_MONTH_1ST | IMMEDIATE, maxChangesPerMonth)` 및 `LifecycleActionFlags(newIssue, additionalOrFamily, reissue, renewal)`.

---

## 다음 단계(3단계 & 4단계) 연결 계획

1. **3단계: 핵심 유스케이스 시퀀스 & 상품 생애주기 상태 전이 정의**
   - `DRAFT → REVIEW → ACTIVE → SCHEDULED → DISCONTINUED` 상태 전이도와 `3년/6개월 법령 검증`, `4대 행위 플래그` 전이 조건, `UC-01 ~ UC-05` 입출력 계약(API & Kafka 이벤트) 확정
2. **4단계: Kotlin 도메인 모델 & PostgreSQL(JSONB) 스키마 설계 + Golden Samples 18건 대입 검증**
   - 위 12대 요구사항을 순수 Kotlin `sealed interface` / `data class` / `value class`와 PostgreSQL 테이블 + JSONB 구조로 설계하고, 5종 카드(18개 테스트 케이스)를 JSON 데이터로 매핑해 빈틈이 없는지 검증

---

> [이전: 1. 5종 상세 정책 명세](./01-golden-samples-detailed-specs.md) · [Golden Samples 목차](./README.md)
