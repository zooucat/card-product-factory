# G2. 5종 Golden Samples에서 추출한 13대 도메인 모델링 요구사항

- **최초 작성일**: 2026-12-05
- **마지막 사실 확인 및 개정일**: 2026-12-06

> **내비게이션**: [전체 목차](../README.md) · [이전: G1. 5종 상세 정책 명세](./01-golden-samples-detailed-specs.md) · **현재: G2. 13대 도메인 모델링 요구사항**

실제 시중 카드 5종을 분해한 결과, 단순한 “연회비 컬럼 1개 + 할인율 컬럼 1개” 스키마로는 실제 상품 정책을 표현할 수 없습니다.  
아래 **13가지 요구사항** 은 Step 4(Kotlin 도메인 모델 & PostgreSQL 스키마 설계)에서 반드시 만족해야 할 구조적 계약입니다. *(단, G1에서 `[공개 자료에서 미확인]`으로 분류된 수치는 구조 모델링 패턴으로만 채택하고 실제 테스트 픽스처는 공식 원문 확인분 기준으로 고정합니다.)*

---

## 13대 도메인 모델링 요구사항

### 1. 다축 연회비 매트릭스 · 발급일 분기 · 동적 애드온 연회비
- **발견 근거**: `KB My WE:SH`(실물 15k vs 모바일 단독 9k, **발급일 `2025-01-01/02` 기준 부과단위 분기**), `신한 Mr.Life`(S& vs VISA 차등, `CARD_LEVEL`), `신한 The BEST-F`(혜택형×브랜드 매트릭스 및 `MEMBER_LEVEL` 면제 모델), `하나 원더카드 2.0`(선택형 애드온 연회비).
- **단순 모델이 깨지는 지점**: `annualFee: Int` 단일 필드로는 선택 옵션·애드온·기존 보유카드 발급일에 따라 달라지는 청구액을 계산할 수 없음.
- **필수 설계**: `FeeSchedule`을 `(MemberType × Brand × RewardVariant × FormFactor)` 매트릭스 + `OptionalAddonFee` + `BaseFeeBillingPolicy(CARD_LEVEL, MEMBER_HIGHEST_ONCE, MEMBER_WAIVE_IF_EXISTING, MEMBER_FOLLOW_PHYSICAL_IF_HELD)` + `memberContext.heldCards[].issuedAt` 입력 평가로 모델링([ADR-002](../architecture/02-architecture-decision-records.md#adr-002-외부-상태-의존-규칙회원별-기본연회비플레이트-재고의-책임-경계)).

### 2. 종속 플레이트(Companion Plate) 모델
- **발견 근거**: `현대카드 M` 메탈 플레이트(`10만 원/10만 M`, Visa 본인 한정, `2026.1.1~12.31` 기간 한정, 재발급·갱신 동일 과금, 기본 플레이트와 유효기간 공유·동시 해지, 일부 ATM 제약).
- **단순 모델이 깨지는 지점**: 플레이트를 단순 디자인 문자열로 두면 본인·브랜드·기간 한정·종속 해지·반복 과금을 검증할 수 없음.
- **필수 설계**: `PlateOption`에 `plateCode`, `materialType`, `issuanceFeeByTrigger(NEW/REISSUE/RENEWAL)`, `allowedBrands`, `allowedMemberTypes`, `requiresBasePlate`, `availablePeriod`, `stockExposureStatus(IN_STOCK/OUT_OF_STOCK)` 포함.

### 3. 리워드형(`RewardVariant`) vs 리워드 통화(`RewardCurrency`) 분리 및 다통화 병행
- **발견 근거**: `신한 The BEST-F` 모델에서 발급 시 고르는 리워드형(`CASHBACK_TYPE`, `MILEAGE_TYPE`)과 실제 적립 통화(`KRW_DISCOUNT`, `KRW_CASHBACK`, `POINT`, `AIRLINE_MILEAGE`, `VOUCHER`)가 구분되며 한 카드에 2개 통화가 공존할 수 있음.
- **단순 모델이 깨지는 지점**: `MILEAGE` 문자열을 리워드형과 통화에 섞어 쓰면 타입 안전성과 교차 조합 매핑이 깨짐.
- **필수 설계**: `RewardVariant`와 `RewardCurrency`를 별도 enum으로 분리하고 각 `BenefitRule`이 `RewardCurrency`를 소유([ADR-004](../architecture/02-architecture-decision-records.md#adr-004-기술-스택kotlin--spring-boot--postgresql--kafka--reactnextjs-및-학습-친화-전략)).

### 4. 정률(%) 외 단가·단위 기반 계산 (`BenefitFormula`)
- **발견 근거**: `신한 Mr.Life` 주유(**리터당 60원**, 정유사 공시 휘발유가 환산 기준), 마일리지형(**1,500원당 1마일리지**), 연 1회 바우처 정액.
- **단순 모델이 깨지는 지점**: `ratePercent: Double`만으로는 리터당 단가 환산이나 스텝 나눗셈을 표현할 수 없음.
- **필수 설계**: Kotlin `sealed interface BenefitFormula`로 `PercentageRate`, `PerUnitAmount(unitAmountKRW, rewardPerUnit)`, `PerLiterDiscount(wonPerLiter, referenceFuelPrice)`, `FixedVoucher`를 분리.

### 5. 한도 초과 Fallback 체인
- **발견 근거**: `현대카드 M` 추가 혜택(월 1만 M포인트 한도) 초과 거래의 기본 혜택 전환 구조.
- **단순 모델이 깨지는 지점**: 한도 소진 시 무조건 `0원`을 반환하면 한도 초과분이나 경계 분할 거래의 기본 적립을 누락함.
- **필수 설계**: `BenefitRule`에 `fallbackRuleId: String?` 및 Split-on-Cap 옵션 부여.

### 6. 복합 조건부 혜택 권한 Guard (`EligibilityGuard`)
- **발견 근거**: `현대카드 M` 메탈(`Visa × 본인`)이나 프리미엄 카드의 `리워드형 × 브랜드 × 본인카드` 다중 조건부 혜택.
- **단순 모델이 깨지는 지점**: 혜택이 상품(`productCode`)에만 붙어 있으면 비대상 브랜드·가족카드에도 혜택이 노출됨.
- **필수 설계**: 모든 `BenefitRule`이 `EligibilityGuard(allowedBrands, allowedMemberTypes, allowedRewardVariants, allowedFormFactors)`를 소유.

### 7. 다차원 한도 스코프(`CapBucket`) & 적용 순서(`매입 순서` / `이용 순서`)
- **발견 근거**: `신한 Mr.Life`(건당 1만/5만/10만 승인 상한, 일 1회, 월 5/10회, 월 승인 30만, 영역별 월 통합한도, **전표 매입 순서** 적용) & `KB My WE:SH`(건당 2,500원, 노는데 진심 **월 통합한도 5천 원 공유 + 영화 연 4회/연 2만 원**, **이용 순서** 적용).
- **단순 모델이 깨지는 지점**: `monthlyLimit: Int` 단일 필드만으로는 복수 규칙이 하나의 월 통합 풀(Pool)을 공유하면서 개별 항목에 연 횟수·건당 한도가 중첩되는 구조를 표현할 수 없음.
- **필수 설계**: `CapBucket(poolId)` 기반 다차원 한도(`PER_TX_BASE_CAP`, `PER_TX_BENEFIT_CAP`, `DAILY_COUNT`, `MONTHLY_COUNT`, `MONTHLY_AMOUNT`, `ANNUAL_COUNT`, `ANNUAL_AMOUNT`) 및 정렬 기준(`CLEARING_ORDER` vs `APPROVAL_ORDER`) 모델링.

### 8. 거래 유형별 실적 산정 시점 분화
- **발견 근거**: `신한 Mr.Life` — **교통 전전월(M-2)**, **해외 매입일자**; `KB My WE:SH` — 국내 일시불·할부 **전월 승인시점**, 해외 **일시불 매입완료**.
- **단순 모델이 깨지는 지점**: 모든 거래를 무조건 `approvalDate`로 월 집계하면 교통 M-2·해외 매입일 실적 계산이 틀림.
- **필수 설계**: `PerformanceAggregationPolicy`에 `txCategory(DOMESTIC_GENERAL, TRANSIT, OVERSEAS, INSTALLMENT) -> DateBasis(APPROVAL_MONTH, CLEARING_MONTH, M_MINUS_2_MONTH)` 매핑 구비.

### 9. `실적 제외 ≠ 혜택 제외` 분리 · 규칙별 실적 포함 플래그 · 5대 조건 키
- **발견 근거**:
  - `KB My WE:SH`: `무이자할부`는 **할인 제외** 이나 **전월 실적 제외 목록에 미포함**, 반대로 할인받은 매출 전체는 실적 제외.
  - `신한 Mr.Life`: 전월 제외 목록에 할인매출이 없음.
  - `하나 원더카드 2.0`: 저율 기본혜택 매출의 조건부 실적 포함 패턴.
  - 가맹점·경로 조건: `쿠팡·GS25`, `KB Pay`, `백화점 입점 매장 제외`, `OTT 공식홈 정기결제`, `인테이크몰 직접접속`.
- **단순 모델이 깨지는 지점**: 단일 `mccGroupCode`와 단일 제외 목록만으로는 “할인 제외지만 실적 포함”, “이 규칙 매출만 실적 제외”, “결제경로·입점형태 조건”을 표현할 수 없음.
- **필수 설계**: `performanceExcludedTargets`와 `benefitExcludedTargets` 분리 + 규칙별 `countsTowardPerformance` 플래그 + 5대 키(`mccGroupCode`, `merchantGroupCode`, `paymentChannelCode`, `storeLocationType`, `billingType`, [ADR-003](../architecture/02-architecture-decision-records.md#adr-003-비공개-내부-운영-정보의-non-goal-분리-및-포트폴리오-표준-연동-코드-규약)) 지원.

### 10. 취소 처리 시점 분화 (`APPROVAL_MONTH_RETROACTIVE` vs `RECEIPT_MONTH`) & 할부 처리
- **발견 근거**: `KB My WE:SH` PDF p.5는 **취소전표가 카드사에 접수된 월(`RECEIPT_MONTH`)** 실적에서 차감하는 반면, 일부 카드는 **원래 승인월(`APPROVAL_MONTH_RETROACTIVE`)** 에서 소급 차감함.
- **단순 모델이 깨지는 지점**: 취소 처리 시점을 하나로 고정하면 상품별 실적 차감 결과가 틀림.
- **필수 설계**: `CancellationDateBasis(RECEIPT_MONTH, APPROVAL_MONTH_RETROACTIVE)` 정책화 + 시뮬레이터 거래 입력에 `originalApprovalDate`, `clearingDate`, `installmentType` 포함.

### 11. 신규 유예기간 정책화 · 규칙별 유예 제외 · 상호 배타 특화 규칙
- **발견 근거**:
  - `KB My WE:SH` PDF p.2~4: 사용등록일부터 다음 달 말일까지 전월실적 조건 없이 할인 제공(**50% 제한 없음**), 단 **`Happy Birth Month`는 유예기간 미제공(`graceEligible=false`)**.
  - `전월실적 채워드림`: `35만~40만 미만`, **월 1회·연 2회**, **매달 1~25일 신청**, **신청 익일~말일 적용(당일 미적용)**, **신청 후 취소 불가**, **`Happy Birth Month` 생일월 신청 불가(상호 배타)**.
- **단순 모델이 깨지는 지점**: 유예기간을 상품 전체 불리언 하나로 두면 생일월 혜택이 유예기간에 잘못 적용되거나, 채워드림의 신청일 제약·당일 미적용·상호 배타를 표현할 수 없음.
- **필수 설계**: `GracePeriodPolicy(anchorEvent, endRule, grantedTierId)` + 규칙별 `graceEligible: Boolean` + `SpecialModifier` 제약(`allowedRequestDaysOfMonth`, `effectiveDelayDays`, `mutuallyExclusiveWith`).

### 12. 선택형 서비스 반영 시점 3분화 & 단종 5대 발급 플래그 분리
- **발견 근거**: 선택형 반영 시점(`FIXED_AT_ISSUANCE` / `NEXT_MONTH_1ST` / `IMMEDIATE`), 단종 시 5대 행위(`newIssue`, `additionalIssue`, `reissue`, `replacement`, `renewal`), 상품 자체의 가족카드 미제공(`allowedMemberTypes`, [ADR-001](../architecture/02-architecture-decision-records.md#adr-001-불변-버전-스냅샷-5대-발급-플래그-독립-제어-및-예약-발효-규칙-검증)).
- **필수 설계**: `SelectableGroup(selectionTiming, maxChangesPerMonth)` + `LifecycleActionFlags(newIssue, additionalIssue, reissue, replacement, renewal)` + `allowedMemberTypes`.

### 13. 혜택 중복(Stacking) vs 배타(Non-stacking) 정책
- **발견 근거**: `KB My WE:SH` FAQ는 **KB Pay 10% + 음식점 10%(또는 더욱 진심) 중복 적용(최대 20%)** 을 허용하는 반면, `현대카드 M` 매거진은 **추가 혜택(5%) 적용 시 기본 혜택(1.5%) 중복 제공 불가** 로 명시함.
- **단순 모델이 깨지는 지점**: 한 거래에 항상 최고 1개 규칙만 적용하거나 무조건 모든 규칙을 합산하면 두 카드 중 하나가 반드시 오답을 냄.
- **필수 설계**: `BenefitRule`에 `stackingPolicy(STACKABLE, EXCLUSIVE_GROUP(groupId), EXCLUSIVE_WITH_PRIORITY(priority))` 모델링.

---

## 다음 단계(Step 3 & Step 4) 연결 계획

1. **Step 3: 핵심 유스케이스 입출력 계약 · 상태 전이도 · Kafka 이벤트 스키마 확정**
   - `Product.salesStatus` / `ProductVersion.versionStatus` / `VersionActivationScheduler` 전이도와 `UC-01 ~ UC-05` API·Kafka 스키마 확정
2. **Step 4: Kotlin 도메인 모델 & PostgreSQL(JSONB) 스키마 설계 + Golden Samples 대입 검증**
   - 위 13대 요구사항을 Kotlin `sealed interface` / `data class` / `value class`와 PostgreSQL DDL로 구현하고 Golden Samples 테스트 케이스 19건 검증

---

> **내비게이션**: [전체 목차](../README.md) · [이전: G1. 5종 상세 정책 명세](./01-golden-samples-detailed-specs.md) · **현재: G2. 13대 도메인 모델링 요구사항**
