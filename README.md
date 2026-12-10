# 楔格 · 触摸展陈定位垫片查配

可触摸展件和软垫片的槽口与测压数据经在线校验后生成可追溯到料批和量具版的实际试装签单。主要处理材质与口宽不合、留样封存、展件退场时立即找替代样并标记复检。

## 启动和演示

```sh
python3 -m app demo
python3 -m app shift
python3 -m app seed
python3 -m app commands --role operator
python3 -m app call compatible-pads --role viewer --body '{"relief":"relief-B"}'
python3 -m unittest -q
```

`python3 -m app shift` 在一次性数据库里复演开班回弹抽检：压力 50 以内共四款，甲批一款读数 40、余 900 片待布展，乙批三款读数均 45、合计余 24 片；甲款照原数复测把有效留样累积到 32768 份，但占比按**款号**核对，乙批恒为 3/4。候选查询 `shift-candidates` 连查 100 回并统计 3 毫秒达标次数（回归见 `tests/test_shift_perf.py`）；`submit-shift-inspection` 以班号为主键，两名检验员并发提交或回执丢失后重试都只落一个抽验批（本班按返工风险定为甲批）；抽验批经 `mount-spacer`/`issue-pads` 领用一律返回 `shift_batch_held`，另批照常领用扣减。

Docker 启动使用 `docker compose up -d --build --wait`。Gateway 监听 `http://127.0.0.1:19824`，可用 `GET /health` 探测。`SERVICE_PORT` 可覆盖端口，`SERVICE_DATABASE` 可覆盖本地 SQLite 路径。`./data/service.sqlite3` 为默认本地文件。结束时运行 `docker compose down`；仅需清除本地状态时追加 `-v`。

HTTP 先 `POST /session` 取得短期令牌，然后将 JSON 发送给 `POST /commands/<命令>`。角色和本地演示口令对应 `admin/admin-demo`、`operator/operator-demo`、`viewer/viewer-demo`。详细 HTTP 协议见 [接口说明](docs/http.md)，通用配置见 [.env.example](.env.example)。

## 业务操作

- 三角色均可用 `relief-record`、`case-reliefs`、`throats`、`pad-record`、`lot-pads`、`reachable-by-depth`、`measure-record`、`sample-history`、`low-force-samples`、`shift-candidates`、`shift-record`、`shift-list`、`shift-holds`、`fit-record`、`candidate-counts`、`compatible-pads`、`mount-record`、`case-mountings`、`active-mountings`。
- 操作员和管理员可用 `finish-conflicts`、`pressure-windows`、`receive-pads`、`finish-qty`、`squish-ranges`、`read-caliper`、`operator-gauges`、`caliper-bounds`、`prove-fit`、`fit-by-case`、`fit-by-measurement`、`fit-margins`、`inspect-mountings`、`replacement-slots`、`mount-footprint`、`submit-shift-inspection`、`issue-pads`。
- 管理员专用 `register-relief`、`closed-reliefs`、`retire-relief`、`recall-queue`、`recall-pads`、`discard-list`、`discard-gauge`、`superseded-fits`、`mount-spacer`、`supplier-exposure`、`reinspect-mountings`。

`shift-candidates` 以 `DISTINCT pad`（款号）为分母汇总压力不超过 `cap`（默认 50）的有效留样，返回各批款号数、占比（如乙批 `3/4`）、留样/复测份数、库存与确定性的 `proposed_lot`；同名能力另注册了 `inspection-candidates`、`rebound-candidates`、`batch-style-shares`、`lot-proportions` 等别名。`submit-shift-inspection` 的业务幂等键是班号（`shift_no`/`shift` 等字段名均可）：同班车并发或重试只回读首次定批，显式改报他批也不会换批。定批后该批在 `shift_inspections` 中为 `active`，`mount-spacer` 与 `issue-pads`（含凭有效 `pair` 配合凭证领用）对该批垫片一律 409 `shift_batch_held`，其余批次正常扣减。

[值班交接](docs/shift.md)列出工作流、业务规则和故障分支。实例数据放在 `fixtures/day.json`，业务处理位于 `domain/`，`runtime/` 提供本地 HTTP、授权、审计与 SQLite WAL，`tests/` 包含回归测试。

## 运行环境

使用 Python 3.11.2 标准库及 SQLite WAL。Compose 启动 API、Gateway、Worker、存储健康检查和审计五个服务，共用名为 `state` 的持久化卷。自带 `unittest` 测试套件，也可用环境已有的 `pytest -q` 执行。许可见 [MIT LICENSE](LICENSE)。
