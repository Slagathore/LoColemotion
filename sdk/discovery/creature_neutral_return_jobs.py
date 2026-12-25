"""Fixed six-start and 24-start widths for the neutral response readers."""

import creature_stride_transfer_jobs as jobs
from creature_stride_transfer_jobs import require_repetition


def read_partition():
    jobs.read_partition(lean=True, neutral=True)


def run(home, packets, profiles, library, record, plan, route):
    return jobs.run(home, packets, profiles, library, record, plan, route, lean=True, neutral=True)


def recheck(proof, reader):
    return jobs.recheck(proof, reader, lean=True, neutral=True)
