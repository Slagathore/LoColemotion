"""Full controller capture with two signed pairs in one four-slot solve."""

import json
import math


STREAMS = ("controller_01", "controller_23")
MAXIMUM_BYTES = 268435456


def ordered(settings, horizon):
    if set(settings) != set(STREAMS) or settings[STREAMS[0]] is settings[STREAMS[1]]:
        raise ValueError("Each pair needs a distinct controller stream")
    if type(horizon) is not int or not 1 <= horizon <= 1440:
        raise ValueError("Invalid controller horizon")
    return [settings[k] for k in STREAMS]


def check_position(row, step, slot):
    if (type(row) is not dict or type(row.get("outer_step")) is not int
            or type(row.get("cell")) is not int or row["outer_step"] != step or row["cell"] != slot):
        raise ValueError("Controller row outside its original position")


def finite_decimal(raw):
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError("Overflowed controller value")
    return value


def invalid_constant(_):
    raise ValueError("Nonfinite controller value")


class PairWriter:
    """Receive the complete validated row. Keep the original cell ID, clock and payload."""

    def __init__(self, outputs, horizon):
        self._files = ordered(outputs, horizon)
        if any(f.tell() or f.seek(0, 2) for f in self._files):
            raise ValueError("Controller streams must start empty")
        self._sizes = [0, 0]
        self._rows = 0
        self._expected = 4 * horizon

    def append(self, row):
        if self._rows >= self._expected:
            raise ValueError("Extra controller row")
        step, slot = divmod(self._rows, 4)
        check_position(row, step, slot)
        text = json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n"
        # Escapes keep every serialized character one byte in UTF-8 on both hosts.
        pair = slot // 2
        n = len(text)
        if self._sizes[pair] + n > MAXIMUM_BYTES:
            raise ValueError("Controller stream exceeds capture budget")
        if self._files[pair].write(text) != n:
            raise ValueError("Partial controller capture")
        self._sizes[pair] += n
        self._rows += 1

    def finish(self):
        if self._rows != self._expected or any(f.tell() != n for f, n in zip(self._files, self._sizes, strict=True)):
            raise ValueError("Incomplete controller capture")
        return tuple(self._sizes)


def controller_rows(inputs, horizon):
    """Yield the original slot order. Exhaust the iterator to check both endings."""
    files = [iter(source) for source in ordered(inputs, horizon)]
    lengths = [0, 0]
    for step in range(horizon):
        for pair, source in enumerate(files):
            for slot in (2 * pair, 2 * pair + 1):
                line = next(source, None)
                if type(line) is bytes:
                    line = line.decode("ascii")
                if type(line) is not str or not line.isascii() or line[-1:] != "\n" or "\n" in line[:-1] or "\r" in line:
                    raise ValueError("Incomplete or noncanonical controller line")
                lengths[pair] += len(line)
                if lengths[pair] > MAXIMUM_BYTES:
                    raise ValueError("Oversized controller stream")
                row = json.loads(line, parse_float=finite_decimal, parse_constant=invalid_constant)
                check_position(row, step, slot)
                yield row
    end = object()
    if any(next(f, end) is not end for f in files):
        raise ValueError("Surplus controller input")


def enabled(c):
    if c.get("study") in ("front_response_v4", "rear_start_v2"):
        from creature_comparison import lane
        if (not lane(c).validates_capture(c) or c["maximum_trace_bytes_per_stream"] != MAXIMUM_BYTES
                or c["batch_partition"] == "single" and len(c["cells"]) != 4):
            raise ValueError("Unbound response partition")
        return True
    if c.get("study") != "pair_clock_v1":
        return False
    width = c["maximum_worlds_per_batch"]
    if (type(width) is not int or width not in (2, 4) or c["capture_mode"] != "full"
            or c["maximum_trace_bytes_per_stream"] != MAXIMUM_BYTES):
        raise ValueError("Wrong controller partition or cap")
    if c["batch_partition"] == "single" and len(c["cells"]) != width:
        raise ValueError("Incomplete timing group")
    return width == 4


def open_pair(stack, folder, horizon):
    files = {k: stack.enter_context((folder / (k + ".jsonl")).open("rb")) for k in STREAMS}
    return controller_rows(files, horizon)


def pilot_rows(folder, c):
    from contextlib import ExitStack
    with ExitStack() as files:
        if enabled(c):
            yield from open_pair(files, folder, c["outer_steps"])
        else:
            yield from map(json.loads, files.enter_context((folder / "controller.jsonl").open("rb")))
