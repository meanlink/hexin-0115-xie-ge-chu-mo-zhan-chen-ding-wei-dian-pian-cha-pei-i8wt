# 楔格 · 触摸展陈定位垫片查配值班交接

上游提供可触摸展件和软垫片的槽口与测压数据，下游采用可追溯到料批和量具版的实际试装签单。

材质与口宽不合、留样封存、展件退场时立即找替代样并标记复检。在线计算依据为装配尺寸、留缝和受力三个硬筛，按加权偏差确定候选。

## 模块和业务规则

- 触摸展件接口。按实测槽口和允许装配压力建立展件版；胶面方案与裸木接口区分。
- 垫片料批。垫片记录用途尺寸及库存。料批召回与库存扣减同步参与在线裁配。
- 测压和尺寸留样。检测偏离料批尺寸时须登记差异；采用最近有效实测且可以主动隔离留样。
- 留缝适配检索。将受力、口宽偏差及上下余量聚合成适配度；候选行保留测压版与接口版。
- 试装签单。签单原子扣减垫片并保留抽检批；撤销留样时标记已安装工位避免继续使用该件展品。

## 使用演示记录走完整班次

1. `compatible-pads`（viewer）提交 `{"relief": "relief-B"}`。响应状态 200，核对 `{"count": 1, "reason": "fit"}`。
2. `prove-fit`（operator）提交 `{"pair": "fit-5", "relief": "relief-B", "pad": "pad-4", "measurement": "cal-7", "expected_version": 1}`。响应状态 200，核对 `{"expected_version": 1}`。
3. `mount-spacer`（admin）提交 `{"fixing": "h-7", "pair": "fit-5", "case_room": "west", "pair_generation": 1}`。响应状态 200，核对 `{"pair": "fit-5"}`。
4. `pad-record`（viewer）提交 `{"pad": "pad-4"}`。响应状态 200，核对 `{"remaining": 2}`。
5. `recall-pads`（admin）提交 `{"pad": "pad-4", "revision": 2}`。响应状态 200，核对 `{"state": "recall"}`。
6. `compatible-pads`（viewer）提交 `{"relief": "relief-B"}`。响应状态 200，核对 `{"count": 0, "reason": "need_new_sample"}`。
