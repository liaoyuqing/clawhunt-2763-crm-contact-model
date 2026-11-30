# crm_contact 字段表

所有业务表共用「公共字段」约定；`crm_contact` 在此之上增加联系人业务字段。
类型按 PostgreSQL 16 实际落库类型书写，`timestamptz` 即 `timestamp with time zone`。

## 公共字段（来自 `crm.models.base.PublicFieldsMixin`）

| 字段名 | 类型 | 可空 | 默认 | 约束 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `id` | `uuid` | 否 | 应用侧 `uuid4()` | 主键 `crm_contact_pkey` | 联系人主键 |
| `org_id` | `uuid` | 否 | 无 | — | 所属组织（租户），多租户隔离粒度；所有按 org 的唯一性都以它为前缀 |
| `site_id` | `uuid` | 是 | `NULL` | — | 所属站点；未归属站点时为空 |
| `created_at` | `timestamptz` | 否 | `now()` | — | 创建时间 |
| `created_by` | `uuid` | 是 | `NULL` | — | 创建人用户 ID；系统任务写入时为空 |
| `updated_at` | `timestamptz` | 否 | `now()` | — | 最后更新时间；ORM `onupdate` 维护 |
| `deleted_at` | `timestamptz` | 是 | `NULL` | — | 软删除时间；`NULL` 表示未删除，全部部分唯一索引都以它为前提 |

## 业务字段

| 字段名 | 类型 | 可空 | 默认 | 约束 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `company_id` | `uuid` | 是 | `NULL` | `fk_crm_contact_company` → `crm_company(id)` `ON DELETE SET NULL` | 所属企业；尚未关联企业的线索联系人为空。企业删除只置空，不级联删联系人 |
| `name` | `varchar(50)` | 否 | 无 | — | 姓名，必填 |
| `title` | `varchar(50)` | 是 | `NULL` | — | 职务 |
| `mobile` | `varchar(16)` | 是 | `NULL` | `ck_crm_contact_mobile_e164`；部分唯一索引 `uq_crm_contact_org_mobile` | 手机号，E.164（`+8613800000001`）；入库前由 `crm.phone.normalize_mobile` 清洗，库层只兜底拒绝 |
| `email` | `varchar(120)` | 是 | `NULL` | — | 邮箱；格式校验在应用层，本表不建库级正则 |
| `member_identity` | `varchar(20)` | 否 | `'none'` | `ck_crm_contact_member_identity_enum`；`ck_crm_contact_identity_needs_company` | 会员身份：`none` 非会员 / `primary` 企业主联系人 / `staff` 会员企业员工 |
| `wechat_unionid` | `varchar(64)` | 是 | `NULL` | 部分唯一索引 `uq_crm_contact_org_unionid` | 微信 UnionID |
| `wechat_openid` | `varchar(64)` | 是 | `NULL` | — | 小程序 openid；单小程序内唯一，跨小程序不唯一，故不建库级唯一 |
| `wechat_bind_status` | `varchar(20)` | 否 | `'unbound'` | `ck_crm_contact_wechat_bind_status_enum`；`ck_crm_contact_wechat_bound_unionid` | 绑定状态：`unbound` 未绑定 / `bound` 已绑定 / `revoked` 已解绑 |
| `wechat_bound_at` | `timestamptz` | 是 | `NULL` | — | 最近一次绑定成功时间；解绑后保留历史值 |
| `merged_into_id` | `uuid` | 是 | `NULL` | `fk_crm_contact_merged_into` → `crm_contact(id)` `ON DELETE SET NULL` | 重复联系人合并后指向保留记录；为空表示未合并 |

## 索引

| 名称 | 列 | 类型 | 谓词 |
| --- | --- | --- | --- |
| `uq_crm_contact_org_unionid` | `(org_id, wechat_unionid)` | 部分唯一 | `deleted_at IS NULL AND wechat_unionid IS NOT NULL` |
| `uq_crm_contact_org_mobile` | `(org_id, mobile)` | 部分唯一 | `deleted_at IS NULL AND mobile IS NOT NULL` |
| `uq_crm_contact_company_primary` | `(company_id)` | 部分唯一 | `member_identity = 'primary' AND deleted_at IS NULL` |
| `idx_crm_contact_org_company` | `(org_id, company_id)` | 普通 | — |
| `idx_crm_contact_org_identity` | `(org_id, member_identity)` | 普通 | — |

约束的 SQL 形态与拒绝样例见 [constraints.md](constraints.md)。
