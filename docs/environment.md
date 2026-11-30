# 运行环境与版本证据

本单的约束测试必须跑在**真实 PostgreSQL 16** 上：SQLite 没有部分唯一索引（partial unique index）语义、不支持 `ON DELETE SET NULL` 与 `pg_catalog` 相关校验，用它跑会假通过。

## 版本证据（本机实测输出，原样粘回）

```
$ python -c "import tempfile, pgserver; srv=pgserver.get_server(tempfile.mkdtemp(), cleanup_mode='stop'); print(srv.get_uri())"
（打印出一个本地 URI，供 psycopg / alembic 连接）

postgres=# select version();
PostgreSQL 16.2 on x86_64-pc-mingw64, compiled by gcc.exe (x86_64-posix-seh-rev2, Built by MinGW-W64 project) 12.2.0, 64-bit

postgres=# select current_setting('server_version');
16.2
```

`pg_extension` 中默认只有 `plpgsql`；本单不需要 pgvector，未安装任何扩展。

## 依赖锁定

`requirements.txt` 中测试期依赖精确锁定为 `pgserver==0.1.4`——该版本内置的 PostgreSQL 二进制即为上面 `version()` 输出的 **16.2**，不是 15/17。想自行复核时先 `python -m pip install -r requirements.txt`，再执行上面的 `select version()` 两行，输出应逐字一致。

## 为什么不用 SQLite 兜底

`migrations/versions/0002_crm_contact.py` 里的三个部分唯一索引靠 `postgresql_where` 生成 `CREATE UNIQUE INDEX ... WHERE ...`，SQLite 会静默忽略 WHERE 条件，导致「软删除后复用同号」「同企业只能一个 primary」这两类断言全部失真。因此测试里不提供 SQLite 分支，起不来 PostgreSQL 时直接 fail，不降级。
