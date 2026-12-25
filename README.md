# 城市轨道交通客流数据处理与查询服务

一个面向“后端开发实习生（数据方向）”求职作品的最小完整项目：CSV 数据清洗入库、MySQL 表结构与索引、FastAPI 查询接口、异常检测、接口测试和性能验证。

> 说明：项目使用你在 DSC6004 中已经熟悉的 NYC MTA 地铁客流场景。示例数据由脚本生成；正式简历建议使用真实 MTA 数据，并只写你实际跑通、能讲清楚的内容。

---

## 1. 项目最终包含什么

```text
metro-data-api/
├── app/
│   ├── main.py              # FastAPI 接口
│   ├── db.py                # 数据库连接
│   └── models.py            # ORM 表模型
├── etl/
│   ├── load_ridership.py    # CSV 清洗、聚合、入库、日汇总
│   └── detect_anomalies.py  # EWMA 异常检测（可选）
├── sql/
│   ├── schema_mysql.sql     # MySQL 建库建表和索引
│   └── benchmark.sql        # 查询性能验证 SQL
├── scripts/
│   └── generate_sample.py   # 生成可跑通的示例 CSV
├── tests/
│   └── test_api.py          # 接口测试
├── docker-compose.yml       # 可选 MySQL 8
└── requirements.txt
```

完成后你可以在简历中写：

- Python ETL：数据清洗、站点—小时聚合、重复数据处理、幂等重跑；
- 数据库：MySQL/SQLite、表结构设计、索引、日级汇总；
- 后端接口：FastAPI、分页查询、日期过滤、聚合统计；
- 数据质量与测试：空值/无效时间校验、pytest 接口测试；
- 可选增强：EWMA 异常检测和查询耗时对比。

---

## 2. 本地运行（先用 SQLite，零数据库安装）

要求：Python 3.10 及以上。

```bash
cd metro-data-api

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

生成示例数据：

```bash
python -m scripts.generate_sample
```

执行 ETL：

```bash
python -m etl.load_ridership --file data/sample_ridership.csv
```

启动 API：

```bash
uvicorn app.main:app --reload
```

打开接口文档：

```text
http://127.0.0.1:8000/docs
```

也可以用命令行验证：

```bash
curl "http://127.0.0.1:8000/health"

curl "http://127.0.0.1:8000/ridership/hourly?station_id=100&page_size=5"

curl "http://127.0.0.1:8000/ridership/daily?station_id=100"

curl "http://127.0.0.1:8000/rankings/peak-hours?start=2025-03-03T00:00:00&end=2025-03-10T00:00:00"
```

运行测试：

```bash
pytest -q
```

---

## 3. 接入真实 MTA 数据

### 3.1 下载数据

在浏览器中打开以下地址下载 CSV，或使用命令下载到 `data/`：

2024 年数据：

```bash
curl -L "https://data.cityofnewyork.us/api/views/wujg-7c2s/rows.csv?accessType=DOWNLOAD" \
  -o data/ridership_2024.csv
```

2025 年数据：

```bash
curl -L "https://data.cityofnewyork.us/api/views/5wq4-mkjj/rows.csv?accessType=DOWNLOAD" \
  -o data/ridership_2025.csv
```

如果下载链接失效，到 NYC Open Data 搜索数据集 ID：

- `wujg-7c2s`
- `5wq4-mkjj`

### 3.2 列名适配

ETL 已兼容常见列名：

- 站点 ID：`station_complex_id` / `station_id`
- 站点名：`station_complex` / `station_name`
- 时间：`transit_timestamp` / `timestamp`
- 客流量：`ridership` / `entries`
- 经纬度：`latitude`、`longitude`

如果真实文件列名不同，程序会报错并打印当前列名。打开 `etl/load_ridership.py`，在 `COLUMN_CANDIDATES` 中加入真实列名即可。

### 3.3 分别导入

```bash
python -m etl.load_ridership --file data/ridership_2024.csv
python -m etl.load_ridership --file data/ridership_2025.csv
```

脚本会先删除当前文件时间范围内的旧数据，再重新写入，因此同一文件可以重复执行，不会产生重复的站点—小时记录。

---

## 4. 切换到 MySQL 8（简历更推荐）

SQLite 可以帮助你快速跑通，但投递后端/数据岗位时，建议使用 MySQL，并在简历中写 MySQL。

### 4.1 启动 MySQL

需要安装 Docker Desktop，然后执行：

```bash
docker compose up -d
```

首次启动会自动执行 `sql/schema_mysql.sql`。

如果 MySQL 数据卷已经存在、建表脚本没有自动执行，可以手动导入：

```bash
docker exec -i metro-mysql mysql -uroot -pmetro123456 < sql/schema_mysql.sql
```

### 4.2 修改 `.env`

```env
DATABASE_URL=mysql+pymysql://root:metro123456@127.0.0.1:3306/metro?charset=utf8mb4
```

重新执行 ETL：

```bash
python -m etl.load_ridership --file data/sample_ridership.csv
```

连接 MySQL 查询：

```bash
docker exec -it metro-mysql mysql -uroot -pmetro123456 metro
```

```sql
SELECT COUNT(*) FROM ridership_hourly;
SELECT station_id, day, total_entries FROM ridership_daily LIMIT 10;
```

---

## 5. 可选：运行异常检测

先导入至少 30 天以上数据，然后执行：

```bash
python -m etl.detect_anomalies
```

接口查询：

```bash
curl "http://127.0.0.1:8000/anomalies?limit=20"
```

面试时可以讲的关键点：

- 使用 168 小时季节性朴素残差；
- 使用 EWMA 平滑残差；
- 用前 70% 数据估计残差标准差；
- 节假日会让“与上周同一小时比较”的基线失效，因此异常结果需要结合节假日特征或模型残差进一步判断。

这比单纯写“使用 EWMA 做异常检测”更真实，也能体现你知道方法的局限。

---

## 6. 做查询性能验证

示例数据只有几千行，查询时间没有参考意义。请在真实 MTA 数据或至少 10 万行以上数据上测试。

执行：

```bash
docker exec -it metro-mysql mysql -uroot -pmetro123456 metro < sql/benchmark.sql
```

重点记录：

1. 查询场景；
2. 数据行数；
3. 是否命中 `idx_station_ts`、`idx_day_station`；
4. 加索引前后的执行计划和耗时；
5. 返回结果是否一致。

不要编造“QPS 提升”“支撑高并发”。实习生项目能真实说明“在 X 万行数据上，某范围聚合查询从 X ms 降到 X ms”即可。

如果要做前后对比，建议在本地建两个结构相同的库：一个保留索引，一个删除测试索引，分别运行相同 SQL。不要在生产库直接删除索引。

---

## 7. 发布到 GitHub

```bash
git init
git add .
git commit -m "Build metro ridership ETL and query API"
```

在 GitHub 新建仓库后关联并推送。仓库名建议：

```text
metro-ridership-data-api
```

README 顶部补充：

- 项目简介；
- 技术栈；
- 数据量；
- 架构图或数据流：CSV → Python ETL → MySQL → FastAPI → Swagger；
- 接口截图；
- 性能测试结果；
- 本地启动命令。

不要提交 `.env`、`metro.db`、真实大数据 CSV 和任何含密码的配置。

---

## 8. 七天执行计划

| 时间 | 任务 | 完成标志 |
|---|---|---|
| 第 1 天 | 跑通虚拟环境、示例数据、SQLite 和 API | `/docs` 能查询数据 |
| 第 2 天 | 理解 ETL，接入一个真实 CSV 或更大样本 | `ridership_hourly` 有真实数据 |
| 第 3 天 | 切换 MySQL，理解表结构、外键、唯一键和索引 | MySQL 中可查询数据 |
| 第 4 天 | 完成 pytest，补充日志和异常处理 | `pytest -q` 全部通过 |
| 第 5 天 | 完成日汇总、高峰排名和异常检测接口 | 能演示 5 个接口 |
| 第 6 天 | 做索引/查询耗时验证，整理 README 和截图 | 有真实 benchmark 数字 |
| 第 7 天 | 上传 GitHub，按简历口径改写项目经历 | 能讲清每个模块和难点 |

每天不需要追求新功能，**能运行、能解释、有提交记录**比功能数量更重要。

---

## 9. 可直接放进简历的版本

只有在你真实完成并能回答面试追问后使用：

> **城市轨道交通客流数据处理与查询服务**｜Python、SQL、MySQL、FastAPI  
>
> - 基于【192 万】条站点小时客流记录实现 ETL 流程，完成字段映射、无效时间处理、支付方式明细聚合、站点维表去重及日级汇总，支持按时间范围幂等重跑。
> - 设计站点、小时客流、日汇总和异常记录数据表，建立 `(station_id, ts)`、`(day, station_id)` 等索引，并通过 `EXPLAIN ANALYZE` 分析范围查询和聚合查询执行计划。
> - 基于 FastAPI 开发小时客流、日级汇总、高峰排名和异常记录查询接口，支持时间范围、站点、分页参数校验及统一错误返回。
> - 使用 pytest 覆盖健康检查、分页查询、日聚合和高峰排序场景，结合 ETL 日志与数据行数校验提升数据处理可追溯性。

如果完成了异常检测，再加一条：

> - 基于季节性朴素残差和 EWMA 实现网络级客流异常检测，并分析节假日基线偏差导致的误报问题。

如果性能测试有真实数字，可将索引那条改为：

> - 在【X】万行客流数据上验证索引效果，将【某查询】中位耗时由【X】ms 降至【X】ms。

---

## 10. 面试必须能回答的问题

1. 为什么原始数据要先按站点和小时聚合？不聚合会对查询结果造成什么影响？
2. 重复执行 ETL 如何保证不产生重复数据？
3. `(station_id, ts)` 索引为什么能加速按站点和时间范围查询？
4. 最左前缀原则是什么？`(day, station_id)` 和 `(station_id, ts)` 分别适合哪些查询？
5. 日汇总表和直接扫描小时表聚合有什么区别？
6. FastAPI 的分页参数为什么要限制最大值？
7. EWMA 异常检测为什么会在节假日后产生大量误报？如何改进？
8. 如果数据量扩大到一亿行，当前 ETL 和查询方案可能出现什么问题？

回答不出来的功能，不要写进简历。

## 查询性能验证（本地 SQLite）

- 数据规模：229,320 条站点—小时客流记录、9,555 条日汇总记录。
- 查询场景：指定站点与 30 天时间范围的客流明细查询。
- 基准方法：同一查询分别在有索引表和无索引临时表上执行，取 20 次中位耗时。
- 测试结果：有索引 0.22 ms，无索引 7.77 ms，耗时下降约 97.2%。
- 执行计划：
  - 有索引：`SEARCH ridership_hourly USING INDEX idx_station_ts (station_id=? AND ts>? AND ts<?)`
  - 无索引：`SCAN bench_no_index；USE TEMP B-TREE FOR ORDER BY`

> 注：该结果为本地生成数据上的查询基准，用于验证索引设计与查询计划，不代表生产环境性能。
