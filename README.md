# crm_contact 联系人表：SQLAlchemy 2 模型 + Alembic 迁移 + 约束测试

工单 2763【S2-CRM-002】的交付仓库。落一张 CRM 联系人表 `crm_contact`：手机号以 E.164 规范存储、
微信身份绑定字段、软删除下的部分唯一索引与跨字段 CHECK，并配一套**真连 PostgreSQL 16**的约束测试。

技术栈：Python 3.11 / SQLAlchemy 2.0 / Alembic 1.13 / PostgreSQL 16（psycopg 3）。

## 目录结构

```text
crm/
  enums.py                 枚举唯一来源：MemberIdentity、WechatBindStatus
  phone.py                 手机号 E.164 规范化（normalize_mobile / is_e164）
  models/
    base.py                Base + 公共字段 Mixin（id/org_id/site_id/created_at/created_by/updated_at/deleted_at）
    company.py             crm_company 最小桩表（外键与约束测试的落点）
    contact.py             本单主交付：crm_contact 模型与全部约束
migrations/
  env.py                   Alembic 环境（CRM_DATABASE_URL 优先）
  versions/0001_company_stub.py   down_revision = None
  versions/0002_crm_contact.py    down_revision = '0001_company_stub'
tests/                     5 个测试文件 + conftest（pgserver 起 PG16）
docs/schema.md             字段表（字段名/类型/可空/默认/约束/说明）
docs/constraints.md        每条约束的 SQL 形态与拒绝样例
docs/environment.md        PostgreSQL 16 版本证据（`select version()` 原样输出）与本机环境说明
scripts/local_pg.py        手动起内嵌 PG16 并打印 CRM_DATABASE_URL
logs/pytest-output.txt     最近一次全量测试的原始输出
```

## 环境与依赖

```bash
python -m pip install -r requirements.txt
```

依赖：`SQLAlchemy>=2.0.30`、`alembic>=1.13`、`psycopg[binary]>=3.2`、`pytest>=8`，测试另需 `pgserver`。
本机实测版本：Python 3.11.9、SQLAlchemy 2.0.36、psycopg 3.2.3、alembic 1.14.0、pytest 8.4.2、
pgserver 0.1.4 自带 PostgreSQL 16.2。不需要预装系统 PostgreSQL，也不需要 Docker。

输入与输出：

* **输入**：`CRM_DATABASE_URL`（指向任意 PostgreSQL 16 实例，只从环境变量读取）；跑测试时无需外部输入，
  `tests/conftest.py` 自动起内嵌实例并建 `crm_contact_test` 库。
* **输出**：Alembic 生成的 `crm_company` / `crm_contact` DDL、pytest 报告与 `logs/pytest-output.txt`
  （最近一次全量原始输出）、`docs/schema.md` 与 `docs/constraints.md`（字段与约束清单）。

## 运行

### 跑测试（含起库、迁移、约束断言）

```bash
python -m pytest -q          # 约 20s，43 passed
```

`tests/conftest.py` 用 `pgserver.get_server(<临时目录>, cleanup_mode='stop')` 起一个内嵌 PostgreSQL 16，
建独立测试库 `crm_contact_test`；每个用例执行 `DROP SCHEMA public CASCADE` + `CREATE SCHEMA public`，
再从 `upgrade head` 重建结构，因此用例之间互不污染，也不需要手工清库。测试结束实例即停、临时目录丢弃。

**为什么必须真连 PG16**：本单的约束核心是部分唯一索引（`WHERE deleted_at IS NULL ...`）与多列
CHECK 的组合。SQLite 没有部分唯一索引语义，`ON DELETE SET NULL`、`regclass`/`pg_indexes` 目录也
对不上，用 SQLite 会假通过。所以测试直接连真实 PG16，并用 `pg_indexes`、`pg_constraint` 核对
索引谓词与外键删除行为。

### 手动跑迁移（可选）

```bash
# 终端 1：起一个临时 PG16，打印 URL（Ctrl+C 停止）
python scripts/local_pg.py

# 终端 2：把打印出的 URL 写进环境变量，再跑迁移
# 终端 2：把脚本打印的 URL 换成 psycopg 驱动（scheme 改成 postgresql+psycopg），写入环境变量
#   PowerShell: $env:CRM_DATABASE_URL = "postgresql+psycopg://postgres:@<db-host>:<db-port>/postgres"
#   bash:       export CRM_DATABASE_URL="postgresql+psycopg://postgres:@<db-host>:<db-port>/postgres"
python -m alembic upgrade head
python -m alembic check          # 期望：No new upgrade operations detected.
python -m alembic downgrade base # 往返验证
```

`alembic.ini` 里的 `sqlalchemy.url` 只是保留域名下的模板值（`db.invalid`，不可解析），真实连接串一律从
`CRM_DATABASE_URL` 读取，仓库里没有任何口令。也可以把 `CRM_DATABASE_URL` 指向任意 PostgreSQL 16 实例。

> Windows 提示：`pgserver` 的 `initdb` 在**非 ASCII 路径**下会因输出解码失败而报
> `UnicodeDecodeError`，所以 `scripts/local_pg.py` 默认把数据目录放在系统临时目录；
> 需要保留数据时用 `--data-dir` 指一个纯 ASCII 目录。pytest 用的是 pytest 自己的临时目录，不受影响。

## 表结构与约束

字段表见 [docs/schema.md](docs/schema.md)，每条约束的 SQL 形态与拒绝样例见
[docs/constraints.md](docs/constraints.md)。摘要：

* 公共字段：`id`(uuid, 主键) / `org_id` / `site_id` / `created_at` / `created_by` / `updated_at` / `deleted_at`（软删除）。
* 业务字段：`company_id`、`name`(varchar 50, 必填)、`title`、`mobile`(varchar 16, E.164)、`email`、
  `member_identity`(默认 `none`)、`wechat_unionid`、`wechat_openid`、`wechat_bind_status`(默认 `unbound`)、
  `wechat_bound_at`、`merged_into_id`(自引用)。
* 三个部分唯一索引：`(org_id, wechat_unionid)`、`(org_id, mobile)`、`(company_id)` 仅 primary。
* 两个跨字段 CHECK：`bound` 必须有 `wechat_unionid`；`member_identity <> 'none'` 必须有 `company_id`。
* 两个普通索引：`(org_id, company_id)`、`(org_id, member_identity)`；两条外键均 `ON DELETE SET NULL`。

## 设计选型

1. **枚举用 `varchar(20)` + 命名 CHECK，不用 PostgreSQL 原生 ENUM**。取值只在 `crm/enums.py` 定义一次，
   模型与迁移都通过 `member_identity_check_sql()` / `wechat_bind_status_check_sql()` 取同一份值域；
   原生 ENUM 增删值要 `ALTER TYPE`，迁移回滚与多环境同步都更重，而本表值域稳定、查询不需要类型转换。
2. **手机号两层**：入库前由 `crm.phone.normalize_mobile()` 清洗（`13800138000` → `+8613800138000`，
   `+1 (415) 555-0100` → `+14155550100`，无法判定国家码的输入抛 `InvalidMobileError`）；
   数据库层只做兜底拒绝 `CHECK (mobile ~ '^\+[1-9][0-9]{7,14}$')`，不承担清洗职责。
3. **软删除 + 部分唯一索引**：所有唯一性都带 `deleted_at IS NULL`，删除后同号/同 unionid 可重新占用；
   `primary` 名额也随软删除释放，无需应用层补逻辑。
4. **`updated_at` 由 ORM `onupdate` 维护**，数据库只给 `DEFAULT now()`；本单不装触发器，避免与应用层
   双写冲突。批量 `UPDATE` 走 Core 时需应用自行设置该列。
5. **合并用自引用外键**而非中间表：`merged_into_id` 指向保留记录，`ON DELETE SET NULL` 保证删目标不连带
   删除重复记录本身。

## 测试

| 文件 | 覆盖 |
| --- | --- |
| `tests/test_migration_roundtrip.py` | AC1：`upgrade → downgrade → upgrade` 往返、`alembic check` 零漂移、索引谓词/外键/CHECK 目录核对 |
| `tests/test_constraints_primary.py` | AC2：同企业第二个 primary 被拒、改 staff 后可插入、软删除释放名额、UPDATE 同样受限 |
| `tests/test_constraints_check.py` | AC3：`bound` 缺 unionid 被拒、`member_identity` 非 none 缺企业被拒、两个枚举值域、自引用外键置空 |
| `tests/test_constraints_wechat_unique.py` | AC4：同 org 同 unionid 被拒、跨 org 可共存、软删除可复用、mobile 唯一性同规则 |
| `tests/test_e164_and_public_fields.py` | 手机号规范化/拒绝、库层兜底、公共字段默认值与时间戳时区 |

最近一次全量结果（原始输出见 `logs/pytest-output.txt`）：**43 passed in 25.12s**（首跑要等 pgserver 初始化，耗时有几秒浮动）。

## 已知边界与对接点

* **企业表是桩**：`crm_company` 只含 `id/org_id/name` + 公共字段，正式迁移由企业域兄弟工单交付。
  合入时把本仓库 `0001_company_stub` 换成正式迁移，或让正式迁移的 `down_revision` 接在 `0001_company_stub`
  之后；`crm_contact` 只依赖 `crm_company(id)` 存在。
* **微信身份字段由小程序会员端工单写入**：本单只定义字段、枚举、`bound` 与 unionid 的一致性约束；
  `openid` 的换绑/解绑流程、`wechat_bound_at` 的取值时机在会员端实现。`wechat_openid` 不建唯一索引
  （单小程序内唯一、跨小程序不唯一，唯一性应落在 `(appid, openid)` 维度，超出本表范围）。
* **手机号清洗调用方**：所有写入路径（工作台录入、小程序授权、批量导入）都要先调
  `crm.phone.normalize_mobile()`；绕过它直接写库会被 `ck_crm_contact_mobile_e164` 拒绝。
* **`member_identity` 的晋升/降级**：企业主联系人的转移要在一个事务内先降级旧 primary 再写新 primary，
  否则会撞 `uq_crm_contact_company_primary`（部分唯一索引是立即生效的，不是延迟约束）。
* **合并语义**：`merged_into_id` 只表达指针，不自动搬迁手机号/微信绑定；被合并记录的 `mobile`/`wechat_unionid`
  需先置空或软删除，否则会与保留记录撞唯一索引。
* **未包含**：`email` 的库级格式校验、`crm_company` 的业务字段与索引、`org_id` 的外键（组织表不在本单范围）。

## 数据与保密

仓库内所有姓名、企业名、手机号、unionid 均为虚构测试数据（手机号使用 `+86138000000xx` 连号测试段，
`+1 415 555 01xx` 为北美保留的虚构号段），不含任何真实个人信息或客户信息；不含任何密钥、令牌或
外部数据上报 SDK。
