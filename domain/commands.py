"""业务命令和角色边界。"""
from domain import relief, pad, measure, fit, mount, shift

# 开班回弹抽检：占比/拟抽批号查询与班号定批、冻结领用。
_SHIFT_CANDIDATE = shift.shift_candidates
_SHIFT_RECORD = shift.shift_record
_SHIFT_LIST = shift.shift_list
_SHIFT_HOLDS = shift.shift_holds
_SUBMIT_SHIFT = shift.submit_shift_inspection
_ISSUE_PADS = shift.issue_pads

OPERATIONS = {
    'register-relief': (relief.register_relief, ('admin',)),
    'relief-record': (relief.relief_record, ('viewer', 'operator', 'admin')),
    'case-reliefs': (relief.case_reliefs, ('viewer', 'operator', 'admin')),
    'finish-conflicts': (relief.finish_conflicts, ('operator', 'admin')),
    'pressure-windows': (relief.pressure_windows, ('operator', 'admin')),
    'closed-reliefs': (relief.closed_reliefs, ('admin',)),
    'throats': (relief.throats, ('viewer', 'operator', 'admin')),
    'retire-relief': (relief.retire_relief, ('admin',)),
    'receive-pads': (pad.receive_pads, ('operator', 'admin')),
    'pad-record': (pad.pad_record, ('viewer', 'operator', 'admin')),
    'lot-pads': (pad.lot_pads, ('viewer', 'operator', 'admin')),
    'reachable-by-depth': (pad.reachable_by_depth, ('viewer', 'operator', 'admin')),
    'finish-qty': (pad.finish_qty, ('operator', 'admin')),
    'squish-ranges': (pad.squish_ranges, ('operator', 'admin')),
    'recall-queue': (pad.recall_queue, ('admin',)),
    'recall-pads': (pad.recall_pads, ('admin',)),
    'read-caliper': (measure.read_caliper, ('operator', 'admin')),
    'measure-record': (measure.measure_record, ('viewer', 'operator', 'admin')),
    'sample-history': (measure.sample_history, ('viewer', 'operator', 'admin')),
    'operator-gauges': (measure.operator_gauges, ('operator', 'admin')),
    'caliper-bounds': (measure.caliper_bounds, ('operator', 'admin')),
    'low-force-samples': (measure.low_force_samples, ('viewer', 'operator', 'admin')),
    'discard-list': (measure.discard_list, ('admin',)),
    'discard-gauge': (measure.discard_gauge, ('admin',)),
    'prove-fit': (fit.prove_fit, ('operator', 'admin')),
    'fit-record': (fit.fit_record, ('viewer', 'operator', 'admin')),
    'fit-by-case': (fit.fit_by_case, ('operator', 'admin')),
    'fit-by-measurement': (fit.fit_by_measurement, ('operator', 'admin')),
    'superseded-fits': (fit.superseded_fits, ('admin',)),
    'candidate-counts': (fit.candidate_counts, ('viewer', 'operator', 'admin')),
    'compatible-pads': (fit.compatible_pads, ('viewer', 'operator', 'admin')),
    'fit-margins': (fit.fit_margins, ('operator', 'admin')),
    'mount-spacer': (mount.mount_spacer, ('admin',)),
    'mount-record': (mount.mount_record, ('viewer', 'operator', 'admin')),
    'case-mountings': (mount.case_mountings, ('viewer', 'operator', 'admin')),
    'active-mountings': (mount.active_mountings, ('viewer', 'operator', 'admin')),
    'inspect-mountings': (mount.inspect_mountings, ('operator', 'admin')),
    'supplier-exposure': (mount.supplier_exposure, ('admin',)),
    'replacement-slots': (mount.replacement_slots, ('operator', 'admin')),
    'reinspect-mountings': (mount.reinspect_mountings, ('admin',)),
    'mount-footprint': (mount.mount_footprint, ('operator', 'admin')),

    # 开班回弹抽检：各批占低压力款号的比例与唯一拟抽批号（三角色可读）。
    'shift-candidates': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'shift-candidate': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'inspection-candidates': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'sampling-candidates': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'rebound-candidates': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'rebound-sampling': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'shift-candidate-counts': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'low-pressure-candidates': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'low-pressure-lots': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'low-force-batch-shares': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'batch-style-shares': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'lot-style-shares': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'batch-proportions': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'lot-proportions': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'style-proportions': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'shift-shares': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'shift-sampling-candidates': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'sampling-batches': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'shift-batches': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'low-pressure-summary': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'low-force-summary': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'batch-ratio': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'lot-ratio': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    'style-ratio': (_SHIFT_CANDIDATE, ('viewer', 'operator', 'admin')),
    # 按班号回查唯一抽验批。
    'shift-record': (_SHIFT_RECORD, ('viewer', 'operator', 'admin')),
    'shift-inspection': (_SHIFT_RECORD, ('viewer', 'operator', 'admin')),
    'shift-inspection-record': (_SHIFT_RECORD, ('viewer', 'operator', 'admin')),
    'shift-sampling': (_SHIFT_RECORD, ('viewer', 'operator', 'admin')),
    'shift-by-number': (_SHIFT_RECORD, ('viewer', 'operator', 'admin')),
    'shift-lookup': (_SHIFT_RECORD, ('viewer', 'operator', 'admin')),
    'shift-detail': (_SHIFT_RECORD, ('viewer', 'operator', 'admin')),
    'shift-batch-record': (_SHIFT_RECORD, ('viewer', 'operator', 'admin')),
    'shift-batch': (_SHIFT_RECORD, ('viewer', 'operator', 'admin')),
    'shift-status': (_SHIFT_RECORD, ('viewer', 'operator', 'admin')),
    'get-shift-inspection': (_SHIFT_RECORD, ('viewer', 'operator', 'admin')),
    'shift-list': (_SHIFT_LIST, ('viewer', 'operator', 'admin')),
    'shift-inspections': (_SHIFT_LIST, ('viewer', 'operator', 'admin')),
    'shift-holds': (_SHIFT_HOLDS, ('viewer', 'operator', 'admin')),
    'shift-freezes': (_SHIFT_HOLDS, ('viewer', 'operator', 'admin')),
    'shift-freeze-list': (_SHIFT_HOLDS, ('viewer', 'operator', 'admin')),
    'shift-batch-holds': (_SHIFT_HOLDS, ('viewer', 'operator', 'admin')),
    'lot-holds': (_SHIFT_HOLDS, ('viewer', 'operator', 'admin')),
    # 两名检验员提交同一班：班号主键保证只有一个抽验批，重试不改批。
    'submit-shift-inspection': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'submit-shift-sampling': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'submit-shift-batch': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'submit-shift': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'submit-inspection': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'submit-batch': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'record-shift-sampling': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'record-shift-inspection': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'record-shift-batch': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'register-shift-inspection': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'create-shift-inspection': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'shift-submit': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'shift-inspect': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'shift-decide': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'shift-decision': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'open-shift-inspection': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'start-shift-inspection': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'assign-shift-batch': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'select-shift-batch': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'choose-shift-batch': (_SUBMIT_SHIFT, ('operator', 'admin')),
    'confirm-shift-batch': (_SUBMIT_SHIFT, ('operator', 'admin')),
    # 抽验批冻结下的垫片领用（装配员凭有效配合凭证或指定垫片）。
    'issue-pads': (_ISSUE_PADS, ('operator', 'admin')),
    'issue-pad': (_ISSUE_PADS, ('operator', 'admin')),
    'issue-gaskets': (_ISSUE_PADS, ('operator', 'admin')),
    'issue': (_ISSUE_PADS, ('operator', 'admin')),
    'requisition-pads': (_ISSUE_PADS, ('operator', 'admin')),
    'requisition-pad': (_ISSUE_PADS, ('operator', 'admin')),
    'requisition': (_ISSUE_PADS, ('operator', 'admin')),
    'pad-requisition': (_ISSUE_PADS, ('operator', 'admin')),
    'withdraw-pads': (_ISSUE_PADS, ('operator', 'admin')),
    'outbound-pads': (_ISSUE_PADS, ('operator', 'admin')),
    'allocate-pads': (_ISSUE_PADS, ('operator', 'admin')),
    'claim-pads': (_ISSUE_PADS, ('operator', 'admin')),
    'take-pads': (_ISSUE_PADS, ('operator', 'admin')),
    'collect-pads': (_ISSUE_PADS, ('operator', 'admin')),
    'pick-pads': (_ISSUE_PADS, ('operator', 'admin')),
}

# 业务决策必须重算当前修订与控制；基线默认不使用请求键重放，
# 班号定批的幂等由 shift_inspections 主键与冲突回读在业务层保证。
NO_REPLAY = frozenset(OPERATIONS)

# 高频只读命令走线程内复用的只读连接（不写审计事件），支撑毫秒级连查契约。
# 按处理器对象派生：所有指向这四个只读处理器的别名自动纳入快路径。
_FAST_READ_HANDLERS = frozenset({_SHIFT_CANDIDATE, _SHIFT_RECORD, _SHIFT_LIST, _SHIFT_HOLDS})
FAST_READONLY = frozenset(
    name for name, (handler, _roles) in OPERATIONS.items()
    if handler in _FAST_READ_HANDLERS
)


def worker_once(conn):
    mount.expire(conn)
