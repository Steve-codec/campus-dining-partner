# 校园饭搭子组局与推荐系统

面向校园学生的约饭应用，使用 Vue 3、Flask 和 MySQL 8.0.46。

## 项目构想

面向校园用户，提供饭局发布、查询、报名与退出功能，记录食堂、档口、就餐时间和口味偏好。

## 功能

- 用户注册、登录和退出
- 饭局发布、查询、修改、删除或取消
- 报名、退出、重新报名、发起人名单和个人参与统计
- 口味及时段偏好、档口收藏和饭局评价
- 基于口味、档口和时段的饭局推荐
- 按星期和小时展示平台饭局数量的热力图

## 数据库规划

已确定用户、食堂、档口、饭局、报名记录、口味标签、用户口味偏好、饭局标签、档口收藏和饭局评价十张表的实现规格，包含 39 个字段、12 组外键、13 项 CHECK、9 个普通索引和 1 个发起人自动报名触发器。

## 数据库设计资料

- [数据库设计](./docs/数据库设计.md)：业务规则、图、关系模式、范式分析、字段约束、事务契约和物理设计。
- [数据字典](./docs/数据字典.md)：数据含义、SQL 类型、可空性、默认值、数据流和处理逻辑。
- [数据库实现规格](./docs/数据库实现规格.json)：按表记录字段、键、CHECK、索引和触发器，作为 SQL 的结构依据。
- [数据库执行说明](./database/README.md)：DataGrip 导入顺序、演示数据和自动验证命令。
- [数据库运行验证记录](./docs/数据库运行验证记录.md)：108 项验证结果、实际执行计划和证据文件。
- [图文件说明](./docs/diagrams/README.md)：三张数据流图、五张局部 E-R 图、一张全局 E-R 图及图源。
- [数据库部分实现步骤](./docs/数据库部分实现步骤.md)：分步计划与完成记录。

## 本地启动

安装 Docker 和 Docker Compose 后，在仓库根目录执行以下命令。

```bash
docker compose -p campus-dining-dev up -d --build --wait
```

在运行上述 Docker 命令的同一台电脑上，用浏览器打开 `http://127.0.0.1:8080`。若服务运行在 Codex 云端，此地址只能在云端访问。可以注册新账号，也可以使用演示账号 `alice`、`bob`、`carol` 等，演示口令为 `Dining123!`。

应用和数据库默认只绑定本机端口。MySQL 通过 Compose 内部网络连接，首次启动空开发卷时自动执行建表、种子数据和应用权限脚本。停止服务使用 `docker compose -p campus-dining-dev down`，开发数据保留在卷中。需要一套按当天日期生成的演示数据时，可以用一个新的 Compose 项目名和空闲的 `APP_PORT`、`DB_PORT` 启动独立实例。

可在仓库根目录的本地 `.env` 中设置 `APP_PORT`、`DB_PORT`、`DB_ROOT_PASSWORD`、`DB_APP_PASSWORD` 和 `APP_SECRET_KEY`。数据库密码在首次创建卷时生效。未配置会话密钥时，应用每次启动生成临时随机密钥，重启后需重新登录。

单独开发前端需要 Node.js 24 和 npm。保持 Compose 应用服务运行，在 `frontend` 中执行 `npm ci` 和 `npm run dev`。Vite 从 `http://127.0.0.1:5173` 提供页面，默认将 API 请求转发至本地 8080 端口。若调整了应用端口，可通过 `VITE_API_TARGET` 指定新的 API 代理地址。

如果 Docker 构建网络需要额外信任的 HTTPS 代理证书，可用一份受信的 PEM 证书包构建。证书只在依赖安装时挂载。

```bash
docker compose -p campus-dining-dev build db
docker build --secret id=build_ca,src=/path/to/ca-bundle.pem -t campus-dining-dev-app .
docker compose -p campus-dining-dev up -d --no-build --wait
```

## 验收

### 真实 MySQL API 集成测试

在仓库根目录执行以下命令。测试服务只初始化表结构，业务数据由测试夹具建立和清理。需要 Python 3.12。

```bash
docker compose -p campus-dining-test up -d --build --wait test-db
python3 -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend
RUN_MYSQL_INTEGRATION=1 MYSQL_HOST=127.0.0.1 MYSQL_PORT=33307 \
  MYSQL_DATABASE=campus_dining_partner MYSQL_USER=campus_test \
  MYSQL_PASSWORD=campus-test-app python -m pytest -q
```

[综合验收案例](./docs/superpowers/plans/2026-11-21-full-stack.md#3-综合案例--校园跨食堂约饭)定义了四个学生和六场饭局。用例覆盖最后一席的并发报名、退出重报、硬删除与取消的区别、评价时间边界、推荐分数和热力图计数。测试时钟设置在测试连接上。

### Vue 类型、构建与浏览器回归

使用 Node.js 24。先启动前述 Compose 应用，然后在仓库根目录执行以下命令。

```bash
cd frontend
npm ci
npm run build
npx playwright install chromium
npx playwright test
```

Playwright 默认访问本地 8080 端口，可用 `PLAYWRIGHT_BASE_URL` 指向独立演示实例。浏览器回归会在目标实例中创建测试账号和饭局，建议使用单独的演示卷。
