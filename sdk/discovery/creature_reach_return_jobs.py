"""Fixed eight-start and 32-start widths for the contained reach readers."""

import creature_stride_transfer_jobs as jobs
from creature_stride_transfer_jobs import require_repetition


def read_partition():
    jobs.read_partition(lean=True, plant=True, reach=True)


def run(home, packets, profiles, library, record, plan, route):
    return jobs.run(home, packets, profiles, library, record, plan, route, lean=True, plant=True, reach=True)


def recheck(proof, reader):
    return jobs.recheck(proof, reader, lean=True, plant=True, reach=True)
