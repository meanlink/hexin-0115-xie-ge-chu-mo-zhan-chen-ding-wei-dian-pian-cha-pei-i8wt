"""业务命令和角色边界。"""
from domain import relief, pad, measure, fit, mount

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
}

# Business decisions must be recomputed against current revisions and controls.
NO_REPLAY = frozenset(OPERATIONS)


def worker_once(conn):
    mount.expire(conn)
