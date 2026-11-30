# crm_contact 约束清单（SQL 形态与拒绝样例）

每条约束都由 `migrations/versions/0002_crm_contact.py` 在真实 PostgreSQL 16 上落地，
并由 `tests/` 下的用例逐条验证「该拒的拒、该放的放」。下表里的错误文本是本机
PostgreSQL 16.2 返回的原文。

## 1. 部分唯一索引 `uq_crm_contact_org_unionid`

```sql
CREATE UNIQUE INDEX uq_crm_contact_org_unionid
    ON crm_contact (org_id, wechat_unionid)
    WHERE deleted_at IS NULL AND wechat_unionid IS NOT NULL;
```

拒绝样例：同一 `org_id` 已有未删除联系人使用 `unionid-A`，再插入一条同 unionid、
`deleted_at` 为空的记录：

```text
duplicate key value violates unique constraint "uq_crm_contact_org_unionid"
```

放行样例：不同 `org_id` 可共用同一 unionid；`unionid` 为空的行可以有多条；
已软删除的行不占用名额。

## 2. 部分唯一索引 `uq_crm_contact_org_mobile`

```sql
CREATE UNIQUE INDEX uq_crm_contact_org_mobile
    ON crm_contact (org_id, mobile)
    WHERE deleted_at IS NULL AND mobile IS NOT NULL;
```

拒绝样例（同 org 第二条同号）：

```text
duplicate key value violates unique constraint "uq_crm_contact_org_mobile"
```

## 3. 部分唯一索引 `uq_crm_contact_company_primary`

```sql
CREATE UNIQUE INDEX uq_crm_contact_company_primary
    ON crm_contact (company_id)
    WHERE member_identity = 'primary' AND deleted_at IS NULL;
```

拒绝样例（同一企业第二条 primary）：

```text
duplicate key value violates unique constraint "uq_crm_contact_company_primary"
```

放行样例：同一企业可以有多条 `staff`；把已有 primary 改成 `staff` 后可以再插入 primary；
primary 被软删除后名额释放。

## 4. CHECK `ck_crm_contact_wechat_bound_unionid`

```sql
ALTER TABLE crm_contact ADD CONSTRAINT ck_crm_contact_wechat_bound_unionid
    CHECK (NOT (wechat_bind_status = 'bound' AND wechat_unionid IS NULL));
```

拒绝样例：`wechat_bind_status = 'bound'` 且 `wechat_unionid` 为 `NULL`。

```text
new row for relation "crm_contact" violates check constraint "ck_crm_contact_wechat_bound_unionid"
```

## 5. CHECK `ck_crm_contact_identity_needs_company`

```sql
ALTER TABLE crm_contact ADD CONSTRAINT ck_crm_contact_identity_needs_company
    CHECK (NOT (member_identity <> 'none' AND company_id IS NULL));
```

拒绝样例：`member_identity` 为 `primary` 或 `staff`，`company_id` 为 `NULL`。

```text
new row for relation "crm_contact" violates check constraint "ck_crm_contact_identity_needs_company"
```

放行样例：线索联系人 `member_identity = 'none'` 且 `company_id IS NULL`。

## 6. CHECK `ck_crm_contact_mobile_e164`

```sql
ALTER TABLE crm_contact ADD CONSTRAINT ck_crm_contact_mobile_e164
    CHECK (mobile IS NULL OR mobile ~ '^\+[1-9][0-9]{7,14}$');
```

拒绝样例：直接写库的 `13800138000`（缺国家码）、`+86 13800000007`（含空格）、
`+8613800000008x`（尾部非数字）：

```text
new row for relation "crm_contact" violates check constraint "ck_crm_contact_mobile_e164"
```

放行样例：`+8613800000009`。

## 7. 枚举值域 CHECK

```sql
ALTER TABLE crm_contact ADD CONSTRAINT ck_crm_contact_member_identity_enum
    CHECK (member_identity IN ('none', 'primary', 'staff'));
ALTER TABLE crm_contact ADD CONSTRAINT ck_crm_contact_wechat_bind_status_enum
    CHECK (wechat_bind_status IN ('unbound', 'bound', 'revoked'));
```

取值只在 `crm/enums.py` 定义一次，上面的 IN 列表由 `crm.enums` 的函数生成，
迁移与模型共用同一份值域。拒绝样例（`vip` / `会员` / `NONE` / `linked`）：

```text
new row for relation "crm_contact" violates check constraint "ck_crm_contact_member_identity_enum"
```

## 8. 外键

```sql
ALTER TABLE crm_contact ADD CONSTRAINT fk_crm_contact_company
    FOREIGN KEY (company_id) REFERENCES crm_company (id) ON DELETE SET NULL;
ALTER TABLE crm_contact ADD CONSTRAINT fk_crm_contact_merged_into
    FOREIGN KEY (merged_into_id) REFERENCES crm_contact (id) ON DELETE SET NULL;
```

两条外键都是 `ON DELETE SET NULL`：删企业不删人，删被合并目标不清空重复记录本身。
测试 `test_merged_into_is_set_null_when_target_deleted` 验证了自引用外键的置空行为。

## 9. 普通索引

```sql
CREATE INDEX idx_crm_contact_org_company  ON crm_contact (org_id, company_id);
CREATE INDEX idx_crm_contact_org_identity ON crm_contact (org_id, member_identity);
```

对应「按企业拉联系人」「按会员身份筛联系人」两类列表查询。
