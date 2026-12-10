# 楔格 · 触摸展陈定位垫片查配值班交接

上游提供可触摸展件和软垫片的槽口与测压数据，下游采用可追溯到料批和量具版的实际试装签单。

材质与口宽不合、留样封存、展件退场时立即找替代样并标记复检。在线计算依据为装配尺寸、留缝和受力三个硬筛，按加权偏差确定候选。

## 模块和业务规则

- 触摸展件接口。按实测槽口和允许装配压力建立展件版；胶面方案与裸木接口区分。
- 垫片料批。垫片记录用途尺寸及库存。料批召回与库存扣减同步参与在线裁配。
- 测压和尺寸留样。检测偏离料批尺寸时须登记差异；采用最近有效实测且可以主动隔离留样。
- 留缝适配检索。将受力、口宽偏差及上下余量聚合成适配度；候选行保留测压版与接口版。
- 试装签单。签单原子扣减垫片并保留抽检批；撤销留样时标记已安装工位避免继续使用该件展品。

## 开班回弹抽检场景（`python3 -m app shift`）

1. 压力 50 以内共四款：甲批 `lot-jia` 仅 `pad-jia` 一款、读数 40、余 900 片待布展；乙批 `lot-yi` 有 `pad-yi-1/2/3` 三款、读数均 45、各余 8 片（合计 24）。甲款照原数反复复测，有效留样合计 32768 份（甲款 32765、乙批三款各 1）。
2. 占比按**款号**（`COUNT(DISTINCT pad)`）核对，不按留样行数：`shift-candidates` 返回甲批 `1/4`（25%）、乙批 `3/4`（75%）；甲款复测再多也不改变分母。朴素的 `low-force-samples` 受 `LIMIT 100` 与排序影响会被甲款前 100 份占满而看不到乙批，台账表 `shift_style_summary` 由迁移 06 的触发器随留样写入维护。
3. 每班检台只抽一批。甲批 900 片即将布展、回弹不合格返工量最大，`proposed_lot` 按“待布展存量/返工风险优先（remaining 降序），款号覆盖次之”确定性定为 `lot-jia`；乙批的覆盖度领先（`coverage_leader=lot-yi`）仍在结果中可核对。
4. 两名检验员并发提交同一班：`shift_inspections.shift_no` 主键 + `INSERT ... ON CONFLICT DO NOTHING` 冲突回读，按班号 `shift-record` 永远只有一个抽验批；开班回执丢失后用同一班号重试（即使体中改报乙批）也返回首次的甲批。
5. 定批即冻结：装配员持仍有效的配合凭证（`fit-jia` 引用首批原留样 `pad-jia-m0000`，`pair_still_valid` 按该份留样直接复核，同值复测不使凭证失效）试装甲批时，`mount-spacer` 与 `issue-pads` 均返回 409 `shift_batch_held`，库存一片不扣；乙批凭证/领用照常，`mount-spacer fit-yi-1` 后 `pad-yi-1` 8→7，凭 `fit-yi-2` 领用 2 片后 `pad-yi-2` 8→6。
6. 延迟契约：32768 行库上同机连查 `shift-candidates` 100 回，至少 95 回在 3 毫秒内返回占比与拟抽批号；高频读走线程内复用的只读连接，回归见 `tests/test_shift_perf.py`（本机实测 p95 约 0.05ms）。

## 使用演示记录走完整班次

1. `compatible-pads`（viewer）提交 `{"relief": "relief-B"}`。响应状态 200，核对 `{"count": 1, "reason": "fit"}`。
2. `prove-fit`（operator）提交 `{"pair": "fit-5", "relief": "relief-B", "pad": "pad-4", "measurement": "cal-7", "expected_version": 1}`。响应状态 200，核对 `{"expected_version": 1}`。
3. `mount-spacer`（admin）提交 `{"fixing": "h-7", "pair": "fit-5", "case_room": "west", "pair_generation": 1}`。响应状态 200，核对 `{"pair": "fit-5"}`。
4. `pad-record`（viewer）提交 `{"pad": "pad-4"}`。响应状态 200，核对 `{"remaining": 2}`。
5. `recall-pads`（admin）提交 `{"pad": "pad-4", "revision": 2}`。响应状态 200，核对 `{"state": "recall"}`。
6. `compatible-pads`（viewer）提交 `{"relief": "relief-B"}`。响应状态 200，核对 `{"count": 0, "reason": "need_new_sample"}`。
