# 3. 데이터베이스 선정 비교: PostgreSQL vs MySQL 8.0

> **내비게이션**: [도메인 조사 목차](../card-product-research/README.md) · [1. Scope & Bounded Context](./01-scope-and-bounded-context.md) · [2. 아키텍처 결정 기록(ADR)](./02-architecture-decision-records.md) · **현재: 3. DB 선정 비교(PostgreSQL vs MySQL)**

---

## 1. 문서 목적 및 결론 요약

[ADR-004](./02-architecture-decision-records.md#adr-004-기술-스택kotlin--spring-boot--postgresql--kafka--reactnextjs-및-학습-친화-전략)에서 `card-product-factory`의 주 데이터베이스로 **PostgreSQL**을 채택한 이유를 **카드 상품팩토리 도메인 특유의 저장·조회·무결성 패턴** 관점에서 정리합니다.

### 한눈에 보는 결론
- **MySQL 8.0으로도 구현 자체는 완전히 가능합니다.** 특히 *“상품코드+버전으로 정책 스냅샷 JSON을 통째로 읽어 Kotlin 도메인 엔진에서 평가하는”* 핵심 실행 경로만 보면 두 DB의 기능 차이는 크지 않습니다.
- 그럼에도 **PostgreSQL을 기본 선택안으로 둔 이유**는, 상품팩토리가 요구하는 ① **반정형 혜택/제약 정책(`JSONB + GIN`)**, ② **DB 레벨 버전 무결성(`Partial Unique Index` + 기간 비중복 `EXCLUDE USING gist`)**, ③ **Outbox 폴링 동시성(`SKIP LOCKED + UPDATE RETURNING`)**, ④ **트랜잭션 DDL 기반 Flyway 마이그레이션**이 별도 우회 트릭 없이 가장 자연스럽게 맞물리기 때문입니다.

---

## 2. 카드 상품팩토리의 데이터 저장·조회 패턴 특성

카드 상품팩토리는 일반 CRUD 게시판이나 단순 거래 원장과 달리 **관계형 무결성**과 **반정형 정책 유연성**을 동시에 요구하는 4가지 핵심 워크로드를 가집니다.

| 워크로드 패턴 | 설명 | 관련 요구사항 |
| :--- | :--- | :--- |
| **1. 버전 단위 스냅샷 조회** | `productCode` + `versionNo`(또는 가입 기준 시점)로 불변 정책 스냅샷 1건을 통째로 조회해 Kotlin 검증/시뮬레이션 엔진에 적재 | UC-03, UC-04, UC-05, ADR-001 |
| **2. 어드민 정책 내부 조건 검색** | *"특정 업종(`MCC_GRP_COFFEE`) 할인이나 메탈 플레이트(`PLT-...`) 옵션을 포함한 `ACTIVE` 상품 목록 조회"*처럼 정책 JSON 내부를 조건 검색 | 어드민 UI 카탈로그 탐색·영향도 파악 |
| **3. 불변 버전·기간 무결성 보장** | 한 상품(`product_id`)에 `ACTIVE` 버전은 동시에 최대 1개만 존재해야 하며, `ACTIVE`/`SCHEDULED` 버전의 유효기간이 서로 겹치면 안 됨 | ADR-001(예약 발효 · 불변 스냅샷) |
| **4. Transactional Outbox 이벤트 발행** | 상품 발행/변경 저장과 동일 DB 트랜잭션에 Outbox 이벤트를 기록하고, 다중 워커/스레드가 중복 없이 안전하게 폴링·발행 | Phase 1 이벤트 배포 아키텍처 |

---

## 3. PostgreSQL vs MySQL 8.0 핵심 비교

### 3.1 반정형 정책 저장 및 내부 검색 (`JSONB + GIN` vs `JSON`)

카드 상품의 혜택 규칙(시간대·요일·횟수·건당 한도·전월실적 구간·제외 목록)과 옵션 조합 제약은 상품마다 구조가 달라 PostgreSQL `JSONB` 또는 MySQL `JSON` 컬럼에 스냅샷으로 저장하는 하이브리드 전략을 취합니다.

- **핵심 스냅샷 단건 조회(`WHERE product_id = ? AND version_no = ?`)**만 본다면 PostgreSQL과 MySQL 8.0 모두 기본 키/인덱스를 타므로 차이가 거의 없습니다.
- 차이는 **어드민에서 JSON 내부 필드로 검색·필터링**할 때 나타납니다.

| 비교 항목 | PostgreSQL (`JSONB`) | MySQL 8.0 (`JSON`) |
| :--- | :--- | :--- |
| **저장 방식** | 파싱된 **바이너리(`JSONB`)** 저장 (입력 시 파싱 비용 발생, 조회·연산 시 재파싱 불필요) | UTF-8 기반 내부 바이너리 포맷(`JSON`) 저장 |
| **범용 JSON 인덱싱** | **`GIN` 인덱스 1개**로 포함 연산(`@>`), 키 존재(`?`) 등 다목적 검색 지원 | JSON 컬럼 직접 인덱싱 불가 → 검색 대상 경로마다 **Generated Column + 보조 인덱스** 또는 **Multi-Valued Index(8.0.17+)** 개별 선언 필요 |

```sql
-- [PostgreSQL] JSONB + GIN 인덱스: 정책 JSON 내부 배열/키 포함 검색을 인덱스 1개로 처리
CREATE TABLE product_version (
    id             BIGSERIAL PRIMARY KEY,
    product_id     BIGINT NOT NULL,
    version_no     INT NOT NULL,
    status         VARCHAR(20) NOT NULL,
    policy_payload JSONB NOT NULL
);

CREATE INDEX idx_product_version_policy_gin
    ON product_version USING GIN (policy_payload);

-- 예: 커피 업종 그룹(MCC_GRP_COFFEE) 혜택이 들어있는 ACTIVE 버전 검색
SELECT id, product_id, version_no
FROM product_version
WHERE status = 'ACTIVE'
  AND policy_payload @> '{"benefitRules": [{"mccGroupCode": "MCC_GRP_COFFEE"}]}'::jsonb;
```

```sql
-- [MySQL 8.0] JSON 배열 검색을 위해 경로별로 Multi-Valued Index를 명시적으로 선언해야 함
CREATE TABLE product_version (
    id             BIGINT AUTO_INCREMENT PRIMARY KEY,
    product_id     BIGINT NOT NULL,
    version_no     INT NOT NULL,
    status         VARCHAR(20) NOT NULL,
    policy_payload JSON NOT NULL,
    INDEX idx_mcc_groups (
        (CAST(policy_payload->'$.benefitRules[*].mccGroupCode' AS CHAR(64) ARRAY))
    )
);
```

---

### 3.2 버전 무결성 보장: 단일 `ACTIVE` & 발효 기간 비중복 (ADR-001)

ADR-001에서 정한 **“동일 상품에 `ACTIVE` 버전 1개 제한”**과 **“예약 발효(`SCHEDULED`) 기간 겹침 금지”**는 동시 요청 시 애플리케이션 체크만으로는 레이스 컨디션이 발생할 수 있어 DB 제약이 강력하게 작용하는 지점입니다.

#### ① 단일 `ACTIVE` 버전 제약
- **PostgreSQL**: **Partial Unique Index**(`WHERE` 조건부 유니크 인덱스)로 의도를 그대로 선언합니다.
- **MySQL 8.0**: Partial Index가 없으므로 `VIRTUAL` Generated Column이 `ACTIVE`일 때만 `product_id`를 반환하고 그 외에는 `NULL`을 반환하게 만든 뒤 `UNIQUE INDEX`를 거는 우회 패턴(`UNIQUE`는 다중 `NULL` 허용)을 사용합니다.

```sql
-- [PostgreSQL] 조건부 유니크 인덱스로 직접 강제
CREATE UNIQUE INDEX uq_product_single_active_version
    ON product_version (product_id)
    WHERE status = 'ACTIVE';
```

```sql
-- [MySQL 8.0] Virtual Generated Column 우회 패턴
ALTER TABLE product_version
    ADD COLUMN active_product_guard BIGINT
        GENERATED ALWAYS AS (IF(status = 'ACTIVE', product_id, NULL)) VIRTUAL,
    ADD UNIQUE INDEX uq_product_single_active_version (active_product_guard);
```

#### ② 예약 발효 기간(`effective_period`) 비중복 제약
- **PostgreSQL**: `btree_gist` 확장과 `TSTZRANGE` 타입, **`EXCLUDE USING gist`** 제약을 사용하면 DB 엔진이 기간 겹침(`&&`)을 원천 차단합니다.
- **MySQL 8.0**: Exclusion 제약과 Range 타입이 없으므로, 상위 `product` 행에 비관적 락(`SELECT ... FOR UPDATE`)을 건 뒤 애플리케이션(도메인 서비스)에서 기간 겹침을 검증해야 합니다.

```sql
-- [PostgreSQL] DB 레벨에서 동일 상품의 발효 기간 겹침을 원천 차단
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE product_version
    ADD COLUMN effective_period TSTZRANGE NOT NULL,
    ADD CONSTRAINT ex_product_version_no_overlap
        EXCLUDE USING gist (
            product_id WITH =,
            effective_period WITH &&
        )
        WHERE (status IN ('ACTIVE', 'SCHEDULED'));
```

---

### 3.3 Transactional Outbox 폴링 동시성

Phase 1의 Outbox Relay는 아직 발행되지 않은(`PENDING`) 이벤트를 여러 워커/인스턴스가 중복 없이 집어 와야 합니다.

- **공통점**: 두 DB 모두 `FOR UPDATE SKIP LOCKED`를 지원합니다(MySQL 8.0.1+).
- **차이점**: PostgreSQL은 `UPDATE ... RETURNING`을 지원해 **선점(`PROCESSING` 마킹)과 페이로드 조회를 단일 SQL 왕복으로 원자적 처리**할 수 있지만, MySQL은 `SELECT ... FOR UPDATE SKIP LOCKED` 후 `UPDATE`를 한 트랜잭션 안에서 2단계로 실행해야 합니다.

```sql
-- [PostgreSQL] 단일 쿼리로 선점 + 조회 동시 처리
WITH picked AS (
    SELECT id
    FROM outbox_event
    WHERE status = 'PENDING'
    ORDER BY created_at ASC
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
ORDER BY created_at ASC
LIMIT 50
FOR UPDATE SKIP LOCKED;

UPDATE outbox_event
SET status = 'PROCESSING',
    locked_at = NOW()
WHERE id IN (...);
COMMIT;
```

---

### 3.4 스키마 마이그레이션(Flyway) 및 타입/제약

| 항목 | PostgreSQL | MySQL 8.0 (InnoDB) | 설계 체감 차이 |
| :--- | :--- | :--- | :--- |
| **트랜잭션 DDL** | **지원** (`CREATE/ALTER TABLE`도 롤백 가능) | **미지원** (DDL 실행 시 암묵적 커밋 발생) | Flyway 마이그레이션 중간 실패 시 PostgreSQL은 깔끔하게 롤백되지만 MySQL은 부분 반영 복구가 번거로움 |
| **CHECK 제약** | 완전 지원 | 완전 지원 (8.0.16+) | 단종 4대 플래그·음수 연회비 차단 등 무결성 체크는 양쪽 모두 가능 |
| **배열·범위 타입** | 네이티브 배열(`TEXT[]`), 범위(`TSTZRANGE`) 지원 | 미지원 (`JSON` 배열이나 별도 정규화 테이블 사용) | 예약 발효 구간·허용 브랜드 목록 표현 시 PostgreSQL이 간결 |

---

### 3.5 Kotlin + Spring Boot + Hibernate 6 연동 포인트

1. **JSONB 매핑 단순화**: Hibernate 6(Spring Boot 3.x 기본)에서는 별도 외부 서드파티 라이브러리(`hypersistence-utils`) 없이도 `@JdbcTypeCode(SqlTypes.JSON)` 어노테이션만으로 Kotlin 불변 정책 DTO를 PostgreSQL `JSONB` 컬럼에 직접 매핑할 수 있습니다.
2. **Testcontainers 기반 실DB 테스트**: H2 인메모리 DB의 PostgreSQL 호환 모드는 `GIN`, `EXCLUDE USING gist`, `TSTZRANGE`, `SKIP LOCKED`를 완벽히 흉내 내지 못합니다. 통합 테스트는 **Testcontainers(PostgreSQL)**로 실제 DB 엔진 위에서 돌려 위 무결성 제약을 검증합니다.

---

## 4. MySQL 8.0을 선택해도 좋은 경우 및 전환 시 대체 설계

다음 목적이라면 MySQL 8.0으로 전환해도 아키텍처 완성도는 충분히 확보됩니다.
- 이미 운영·학습 경험이 풍부한 **MySQL(InnoDB)의 락·인덱스·MVCC** 역량을 포트폴리오에서 직접 보여주고 싶을 때
- 지원 목표 조직의 표준 RDBMS가 MySQL 8.0이고, **“제약이 있는 환경에서 어떻게 정합성을 보장했는가”**를 트레이드오프 스토리로 풀어내고 싶을 때

만약 추후 MySQL 8.0으로 전환한다면, 아래 **3가지 항목만 대체 설계로 교체**하면 됩니다.

| 영역 | PostgreSQL 기준 (현재 ADR-004) | MySQL 8.0 전환 시 대체 설계 |
| :--- | :--- | :--- |
| **1. 단일 `ACTIVE` · 기간 비중복** | `Partial Unique Index` + `EXCLUDE USING gist` | `VIRTUAL` Generated Column 유니크 인덱스 트릭 + 상위 `product` row `SELECT ... FOR UPDATE` 락 기반 기간 검증 |
| **2. 정책 JSON 검색** | `JSONB` + 범용 `GIN` 인덱스 1개 | 검색이 필요한 핵심 키만 Generated Column 또는 Multi-Valued Index로 선별 인덱싱(나머지는 Kotlin 엔진 평가) |
| **3. Outbox 폴링** | CTE + `UPDATE ... RETURNING *` 단일 쿼리 | `@Transactional` 내부에서 `SELECT ... FOR UPDATE SKIP LOCKED` 후 `UPDATE` 2단계 처리 |

---

## 5. 최종 결론

본 프로젝트는 **[ADR-004](./02-architecture-decision-records.md#adr-004-기술-스택kotlin--spring-boot--postgresql--kafka--reactnextjs-및-학습-친화-전략)에 따라 PostgreSQL을 기본 데이터베이스로 유지**합니다.
- 상품팩토리의 핵심 난제인 **불변 버전/기간 무결성**, **반정형 정책 JSON 저장·검색**, **Outbox 원자적 폴링**을 애플리케이션 우회 코드 없이 DB 기본 기능으로 가장 깔끔하게 해결할 수 있기 때문입니다.
- 동시에 위 4장의 대체 설계표를 기준으로 **MySQL 8.0 환경으로 이식 가능한 경계**까지 명확히 문서화하여, 기술 선택의 근거와 트레이드오프를 명확히 설명할 수 있도록 했습니다.

---

> [도메인 조사 목차](../card-product-research/README.md) · [1. Scope & Bounded Context](./01-scope-and-bounded-context.md) · [2. 아키텍처 결정 기록(ADR)](./02-architecture-decision-records.md) · [다음: 2단계 Golden Samples](../golden-samples/README.md)
