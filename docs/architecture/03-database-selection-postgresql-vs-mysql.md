# D3. 데이터베이스 선정 비교: PostgreSQL vs MySQL 8.0 (사후 근거 정리)

- **최초 작성일**: 2026-12-05
- **마지막 사실 확인 및 개정일**: 2026-12-06
- **문서 성격**: [ADR-004](./02-architecture-decision-records.md#adr-004-기술-스택kotlin--spring-boot--postgresql--kafka--reactnextjs-및-학습-친화-전략)에서 PostgreSQL을 채택한 뒤, “MySQL 8.0 대비 왜 PostgreSQL을 유지하는가”에 대한 설계 질의를 바탕으로 작성한 **사후 비교·근거 정리 문서** 입니다.

> **내비게이션**: [전체 목차](../README.md) · [이전: D2. 아키텍처 결정 기록(ADR)](./02-architecture-decision-records.md) · **현재: D3. DB 선정 비교** · [다음: G0. Golden Samples 목차](../golden-samples/README.md)

---

## 1. 문서 목적 및 결론 요약

[ADR-004](./02-architecture-decision-records.md#adr-004-기술-스택kotlin--spring-boot--postgresql--kafka--reactnextjs-및-학습-친화-전략)에서 주 데이터베이스로 채택한 **PostgreSQL** 과 대안인 **MySQL 8.0(InnoDB)** 을 카드 상품팩토리 워크로드 기준으로 비교합니다.

### 한눈에 보는 결론
- **MySQL 8.0으로도 구현 자체는 가능합니다.** 특히 *“상품코드+버전으로 정책 스냅샷 JSON을 통째로 읽어 Kotlin 도메인 엔진에서 평가하는”* 핵심 실행 경로만 보면 두 DB의 기능 차이는 작습니다.
- 그럼에도 **PostgreSQL을 유지하는 이유** 는 다음 **4가지 특성** 때문입니다.
  1. **반정형 혜택/제약 정책 검색 (`JSONB + GIN`)**
  2. **DB 레벨 버전·기간 무결성 (`Partial Unique Index` + `EXCLUDE USING gist`)** — [ADR-001](./02-architecture-decision-records.md#adr-001-불변-버전-스냅샷-5대-발급-플래그-독립-제어-및-예약-발효-규칙-검증)
  3. **Outbox 단일 왕복 선점·조회 (`SKIP LOCKED + UPDATE RETURNING`)** — [ADR-005](./02-architecture-decision-records.md#adr-005-도메인-이벤트-목록-kafka-토픽-및-outbox-순서복구-보장)
  4. **트랜잭션 DDL 기반 Flyway 마이그레이션 및 배열·범위 타입** — [ADR-006](./02-architecture-decision-records.md#adr-006-도구persistencetest-스택-확정-및-나머지-경계-질문b2b5b6b8-결정)
- 이 중 **1~3번은 MySQL 8.0에서 대체 설계로 구현 가능** 하며, **4번(트랜잭션 DDL)은 대체 기능이 없어 마이그레이션 분할 및 수동 복구 절차로 위험을 수용** 해야 합니다.

---

## 2. 카드 상품팩토리의 데이터 저장·조회 패턴 특성

| 워크로드 패턴 | 설명 | 관련 결정 |
| :--- | :--- | :--- |
| **1. 버전 단위 스냅샷 조회** | `productCode` + `versionNo`(또는 가입 기준 시점)로 불변 정책 스냅샷 1건을 조회해 Kotlin 검증/시뮬레이션 엔진에 적재 | `UC-03`, `UC-04`, `UC-05`, ADR-001 |
| **2. 어드민 정책 내부 조건 검색** | *"특정 업종(`MCC_GRP_COFFEE`) 할인이나 메탈 플레이트(`PLT-...`) 옵션을 포함한 `ACTIVE` 상품 목록 조회"*처럼 정책 JSON 내부 조건 검색 | 어드민 UI 카탈로그 탐색 |
| **3. 불변 버전·기간 무결성 보장** | 한 상품(`product_id`)에 `ACTIVE` 버전은 동시에 최대 1개만 존재하며, `ACTIVE`/`SCHEDULED` 버전의 `effectivePeriod`가 서로 겹치지 않아야 함 | ADR-001 |
| **4. Transactional Outbox 이벤트 발행** | 상품 발행/변경 저장과 동일 DB 트랜잭션에 Outbox 이벤트를 기록하고, 상품별 발송 순서를 지키며 안전하게 폴링·복구 | ADR-005 |

---

## 3. PostgreSQL vs MySQL 8.0 핵심 비교

### 3.1 반정형 정책 저장 및 내부 검색 (`JSONB + GIN` vs `JSON`)

- **스냅샷 단건 조회(`WHERE product_id = ? AND version_no = ?`)** 만 보면 두 DB 모두 기본 키/유니크 인덱스를 사용하므로 차이가 거의 없습니다.
- 차이는 **어드민에서 JSON 내부 필드로 검색·필터링** 할 때 발생합니다.

| 비교 항목 | PostgreSQL (`JSONB`) | MySQL 8.0 (`JSON`) |
| :--- | :--- | :--- |
| **저장 방식** | 파싱된 **바이너리(`JSONB`)** 저장 (조회·연산 시 재파싱 불필요) | UTF-8 기반 내부 바이너리 포맷(`JSON`) 저장 |
| **범용 JSON 인덱싱** | **`GIN` 인덱스 1개** 로 포함 연산(`@>`), 키 존재(`?`) 등 검색 지원 | JSON 컬럼 직접 인덱싱 불가 → 검색 경로마다 **Generated Column** 또는 **Multi-Valued Index(8.0.17+)** 개별 선언 필요 |

```sql
-- [PostgreSQL] JSONB + GIN 인덱스: 정책 JSON 내부 배열/키 포함 검색
CREATE TABLE product_version (
    id             BIGSERIAL PRIMARY KEY,
    product_id     BIGINT NOT NULL,
    version_no     INT NOT NULL,
    version_status VARCHAR(20) NOT NULL,
    policy_payload JSONB NOT NULL
);

CREATE INDEX idx_product_version_policy_gin
    ON product_version USING GIN (policy_payload);

-- 예: 커피 업종 그룹(MCC_GRP_COFFEE) 혜택이 들어있는 ACTIVE 버전 검색
SELECT id, product_id, version_no
FROM product_version
WHERE version_status = 'ACTIVE'
  AND policy_payload @> '{"benefitRules": [{"mccGroupCode": "MCC_GRP_COFFEE"}]}'::jsonb;
```

```sql
-- [MySQL 8.0] JSON 배열 검색을 위해 경로별로 Multi-Valued Index를 개별 선언해야 함
CREATE TABLE product_version (
    id             BIGINT AUTO_INCREMENT PRIMARY KEY,
    product_id     BIGINT NOT NULL,
    version_no     INT NOT NULL,
    version_status VARCHAR(20) NOT NULL,
    policy_payload JSON NOT NULL,
    INDEX idx_mcc_groups (
        (CAST(policy_payload->'$.benefitRules[*].mccGroupCode' AS CHAR(64) ARRAY))
    )
);
```

---

### 3.2 버전 무결성 보장: 단일 `ACTIVE` & 발효 기간 비중복 (ADR-001)

ADR-001에서 정한 **단일 `ACTIVE` 제한** 과 **발효 기간 비중복** 은 동시 예약·발효 요청 시 레이스 컨디션을 막기 위해 DB 제약으로 이중 방어합니다.  
*(참고: `policy_payload`는 불변이지만, 버전이 `SCHEDULED → ACTIVE → SUPERSEDED`로 전이될 때 `VersionActivationScheduler`가 기존 `ACTIVE` 버전의 `effective_to` 마감 및 `version_status` 전이를 원자적으로 갱신하도록 ADR-001에서 예외 필드를 정의했습니다.)*

#### ① 단일 `ACTIVE` 버전 제약
```sql
-- [PostgreSQL] Partial Unique Index로 직접 강제
CREATE UNIQUE INDEX uq_product_single_active_version
    ON product_version (product_id)
    WHERE version_status = 'ACTIVE';
```

```sql
-- [MySQL 8.0] Virtual Generated Column 우회 패턴 (UNIQUE는 다중 NULL 허용)
ALTER TABLE product_version
    ADD COLUMN active_product_guard BIGINT
        GENERATED ALWAYS AS (IF(version_status = 'ACTIVE', product_id, NULL)) VIRTUAL,
    ADD UNIQUE INDEX uq_product_single_active_version (active_product_guard);
```

#### ② 예약 발효 기간(`effective_period`) 비중복 제약
- **PostgreSQL**: `btree_gist` 확장과 `TSTZRANGE`, `EXCLUDE USING gist` 제약으로 DB 엔진이 기간 겹침(`&&`)을 직접 차단합니다.
- **MySQL 8.0**: Exclusion 제약과 Range 타입이 없으므로, 상위 `product` 행에 비관적 락(`SELECT ... FOR UPDATE`)을 걸고 애플리케이션 서비스에서 기간 겹침을 검증해야 합니다.

```sql
-- [PostgreSQL] DB 레벨에서 동일 상품의 발효 기간 겹침 차단
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE product_version
    ADD COLUMN effective_period TSTZRANGE NOT NULL,
    ADD CONSTRAINT ex_product_version_no_overlap
        EXCLUDE USING gist (
            product_id WITH =,
            effective_period WITH &&
        )
        WHERE (version_status IN ('ACTIVE', 'SCHEDULED'));
```

---

### 3.3 Transactional Outbox 폴링, 순서 보장 및 고착 복구 (ADR-005)

- **공통점**: 두 DB 모두 `FOR UPDATE SKIP LOCKED`를 지원합니다(MySQL 8.0.1+).
- **주의할 설계 포인트(순서 보장 — ADR-005)**: 동일 상품(`productCode`)의 연속 이벤트(`ProductVersionPublished` → `ProductVersionScheduled`)를 여러 워커가 `SKIP LOCKED`로 무작위 병렬 집으면 발송 순서가 역전될 수 있습니다. 따라서 **Phase 1에서는 단일 활성 리더 폴러(또는 Phase 2 확장 시 `aggregate_id` 샤딩)** 로 상품별 순서를 직렬화하고, `locked_at` 타임아웃 초과 행은 Lock Timeout Sweeper가 복구합니다.
- **DB 왕복 차이**: PostgreSQL은 `UPDATE ... RETURNING`으로 선점(`PROCESSING`)과 페이로드 조회를 단일 SQL 왕복으로 끝내지만, MySQL은 `SELECT ... FOR UPDATE` 후 `UPDATE`를 2단계로 실행해야 합니다.

```sql
-- [PostgreSQL] 단일 쿼리로 선점 + 조회 동시 처리 (단일 리더 또는 샤드 단위 호출)
WITH picked AS (
    SELECT id
    FROM outbox_event
    WHERE status = 'PENDING'
    ORDER BY created_at ASC, id ASC
    LIMIT 50
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_event e
SET status = 'PROCESSING',
    locked_at = now()
FROM picked
WHERE e.id = picked.id
RETURNING e.*;
```

```sql
-- [MySQL 8.0] 동일 트랜잭션 내 2단계 조회 -> 상태 변경
START TRANSACTION;
SELECT id, aggregate_id, event_type, payload
FROM outbox_event
WHERE status = 'PENDING'
ORDER BY created_at ASC, id ASC
LIMIT 50
FOR UPDATE SKIP LOCKED;

UPDATE outbox_event
SET status = 'PROCESSING',
    locked_at = NOW()
WHERE id IN (...);
COMMIT;
```

---

### 3.4 스키마 마이그레이션(Flyway) 및 타입/제약 (ADR-006)

| 항목 | PostgreSQL | MySQL 8.0 (InnoDB) | 설계 체감 차이 |
| :--- | :--- | :--- | :--- |
| **트랜잭션 DDL** | **지원** (`CREATE/ALTER TABLE`도 롤백 가능) | **미지원** (DDL 실행 시 암묵적 커밋 발생) | Flyway 마이그레이션 중간 실패 시 PostgreSQL은 롤백되지만, MySQL은 부분 반영을 수동 복구해야 함 |
| **CHECK 제약** | 완전 지원 | 완전 지원 (8.0.16+) | 5대 플래그·음수 연회비 차단 등 무결성 체크 양쪽 가능 |
| **배열·범위 타입** | 네이티브 배열(`TEXT[]`), 범위(`TSTZRANGE`) 지원 | 미지원 (`JSON` 배열이나 정규화 테이블 사용) | 예약 발효 구간·허용 브랜드 목록 표현 시 PostgreSQL이 간결 |

---

### 3.5 Kotlin + Spring Boot 3.x + Hibernate 6 연동 포인트 (ADR-006)

1. **JSONB 매핑**: Hibernate 6(Spring Boot 3.x 기본)에서는 외부 라이브러리(`hypersistence-utils`) 없이 `@JdbcTypeCode(SqlTypes.JSON)`으로 Kotlin 불변 정책 DTO를 PostgreSQL `JSONB` 컬럼에 직접 매핑합니다.
2. **Testcontainers(PostgreSQL)**: H2 호환 모드는 `GIN`, `EXCLUDE USING gist`, `TSTZRANGE`, `SKIP LOCKED`를 온전히 재현하지 못하므로, 통합 테스트는 실제 PostgreSQL 컨테이너 위에서 실행해 DB 제약을 검증합니다.

---

## 4. MySQL 8.0 전환 시 대체 설계 및 수용 범위

MySQL 8.0으로 전환해야 할 상황이라면 **4가지 근거 중 1~3번은 아래 대체 설계로 구현하고, 4번(트랜잭션 DDL)은 운영·마이그레이션 절차로 위험을 수용** 합니다.

| 근거 항목 | PostgreSQL 기준 (현재 채택) | MySQL 8.0 전환 시 대응 |
| :--- | :--- | :--- |
| **1. 정책 JSON 검색** | `JSONB` + 범용 `GIN` 인덱스 1개 | 검색이 필요한 핵심 키만 Generated Column 또는 Multi-Valued Index로 선별 인덱싱(나머지는 Kotlin 엔진 평가) |
| **2. 단일 `ACTIVE` · 기간 비중복** | `Partial Unique Index` + `EXCLUDE USING gist` | `VIRTUAL` Generated Column 유니크 인덱스 트릭 + 상위 `product` row `SELECT ... FOR UPDATE` 락 기반 기간 검증 |
| **3. Outbox 선점·조회** | CTE + `UPDATE ... RETURNING *` 단일 쿼리 | `@Transactional` 내 `SELECT ... FOR UPDATE SKIP LOCKED` 후 `UPDATE` 2단계 처리(동일 상품 직렬화·타임아웃 복구는 동일) |
| **4. 트랜잭션 DDL & 범위 타입** | Flyway 트랜잭션 DDL + `TSTZRANGE` | **DB 대체 기능 없음(위험 수용)** — Flyway 스크립트 1파일 1DDL 분할 및 실패 시 수동 롤백 스크립트 운영 |

---

## 5. 최종 결론

본 프로젝트는 **[ADR-004](./02-architecture-decision-records.md#adr-004-기술-스택kotlin--spring-boot--postgresql--kafka--reactnextjs-및-학습-친화-전략)에 따라 PostgreSQL을 기본 데이터베이스로 유지** 합니다.  
상품팩토리의 핵심 요구인 **불변 버전·기간 무결성(ADR-001)**, **반정형 정책 JSON 검색**, **Outbox 원자적 폴링(ADR-005)**, **트랜잭션 DDL 안전성(ADR-006)** 을 애플리케이션 우회 코드 최소화 상태로 보장하기 위함이며, 동시에 MySQL 8.0 전환 시 대체 가능한 3가지 패턴과 수용해야 할 1가지 제약까지 경계를 확정했습니다.

---

> **내비게이션**: [전체 목차](../README.md) · [이전: D2. 아키텍처 결정 기록(ADR)](./02-architecture-decision-records.md) · **현재: D3. DB 선정 비교** · [다음: G0. Golden Samples 목차](../golden-samples/README.md)
