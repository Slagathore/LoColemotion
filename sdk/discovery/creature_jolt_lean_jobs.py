"""Parallel reading after the paired Jolt owner exits."""

import creature_stride_transfer_jobs as jobs
from creature_stride_transfer_jobs import require_repetition


def read_partition():
    jobs.read_partition(early=True)


def run(home, packets, profiles, library, record, plan, route):
    return jobs.run(home, packets, profiles, library, record, plan, route, early=True)


def recheck(proof, reader):
    return jobs.recheck(proof, reader, early=True)
