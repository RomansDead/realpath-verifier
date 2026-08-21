"""Internal tracer calibration probe.

Lives in its own module so the profiler does not skip it with the tracer file.
"""


def realpath_trace_sentinel() -> None:
    return None
