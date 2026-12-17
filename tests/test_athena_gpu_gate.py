from datetime import datetime, timezone
from tools.athena_gpu_gate import check

NOW = datetime(2026, 1, 1, 10, 1, tzinfo=timezone.utc)
POD = dict(status="EXITED", gpu=dict(id="NVIDIA A40", count=1),
           restarts=dict(policy="NEVER", terminateOnExit=False))


def test_card_name_alone_is_not_allocation():
    for count in (0, None, True, 2, "1"):
        pod = dict(POD, gpu=dict(id="NVIDIA A40", count=count))
        assert check(pod, "before", NOW) == "require_one_gpu"
        assert check(dict(pod, status="RUNNING"), "live", NOW) == "require_one_gpu"


def test_single_session():
    assert check(POD, "before", NOW) == "eligible"
    assert check(dict(POD, restarts={}), "before", NOW) != "eligible"
    assert check(dict(POD, status="RUNNING"), "before", NOW) != "eligible"


def test_deadline_relative_to_start():
    pod = dict(POD, status="RUNNING", startedAt="2026-01-01T10:00:00Z")
    for stop in (None, "invalid", "2026-01-01T10:00:59Z", "2026-01-01T10:30:01Z"):
        assert check(dict(pod, stopAt=stop), "live", NOW) == "unsafe_deadline"
    assert check(dict(pod, stopAt="2026-01-01T10:30:00Z"), "live", NOW) == "eligible"
