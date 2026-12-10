# 楔格 · 触摸展陈定位垫片查配

可触摸展件和软垫片的槽口与测压数据经在线校验后生成可追溯到料批和量具版的实际试装签单。主要处理材质与口宽不合、留样封存、展件退场时立即找替代样并标记复检。

## 启动和演示

```sh
python3 -m app demo
python3 -m app seed
python3 -m app commands --role operator
python3 -m app call compatible-pads --role viewer --body '{"relief":"relief-B"}'
python3 -m unittest -q
```

Docker 启动使用 `docker compose up -d --build --wait`。Gateway 监听 `http://127.0.0.1:19824`，可用 `GET /health` 探测。`SERVICE_PORT` 可覆盖端口，`SERVICE_DATABASE` 可覆盖本地 SQLite 路径。`./data/service.sqlite3` 为默认本地文件。结束时运行 `docker compose down`；仅需清除本地状态时追加 `-v`。

HTTP 先 `POST /session` 取得短期令牌，然后将 JSON 发送给 `POST /commands/<命令>`。角色和本地演示口令对应 `admin/admin-demo`、`operator/operator-demo`、`viewer/viewer-demo`。详细 HTTP 协议见 [接口说明](docs/http.md)，通用配置见 [.env.example](.env.example)。

## 业务操作

- 三角色均可用 `relief-record`、`case-reliefs`、`throats`、`pad-record`、`lot-pads`、`reachable-by-depth`、`measure-record`、`sample-history`、`low-force-samples`、`fit-record`、`candidate-counts`、`compatible-pads`、`mount-record`、`case-mountings`、`active-mountings`。
- 操作员和管理员可用 `finish-conflicts`、`pressure-windows`、`receive-pads`、`finish-qty`、`squish-ranges`、`read-caliper`、`operator-gauges`、`caliper-bounds`、`prove-fit`、`fit-by-case`、`fit-by-measurement`、`fit-margins`、`inspect-mountings`、`replacement-slots`、`mount-footprint`。
- 管理员专用 `register-relief`、`closed-reliefs`、`retire-relief`、`recall-queue`、`recall-pads`、`discard-list`、`discard-gauge`、`superseded-fits`、`mount-spacer`、`supplier-exposure`、`reinspect-mountings`。

[值班交接](docs/shift.md)列出工作流、业务规则和故障分支。实例数据放在 `fixtures/day.json`，业务处理位于 `domain/`，`runtime/` 提供本地 HTTP、授权、审计与 SQLite WAL，`tests/` 包含回归测试。

## 运行环境

使用 Python 3.11.2 标准库及 SQLite WAL。Compose 启动 API、Gateway、Worker、存储健康检查和审计五个服务，共用名为 `state` 的持久化卷。自带 `unittest` 测试套件，也可用环境已有的 `pytest -q` 执行。许可见 [MIT LICENSE](LICENSE)。
