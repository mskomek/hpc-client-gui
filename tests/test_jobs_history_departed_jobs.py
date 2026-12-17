from types import SimpleNamespace

from hpc_gui.wx_shell_jobs_history import _settle_departed_jobs


class FakeSlurm:
    def __init__(self, response):
        self.response = response
        self.queries = []

    def scontrol_show_job_result(self, job_id):
        self.queries.append(job_id)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def _row(job_id="6", state="RUNNING"):
    return {"job_id": job_id, "state": state}


def test_settles_departed_running_row_from_scontrol():
    slurm = FakeSlurm(SimpleNamespace(
        ok=True,
        stdout="JobId=6 JobName=x JobState=COMPLETED Reason=None",
    ))
    row = _row()

    _settle_departed_jobs(slurm, [row], set(), set())

    assert row["state"] == "COMPLETED"
    assert slurm.queries == ["6"]


def test_active_queue_row_is_not_queried():
    slurm = FakeSlurm(SimpleNamespace(ok=True, stdout="JobState=COMPLETED"))
    row = _row()

    _settle_departed_jobs(slurm, [row], {"6"}, set())

    assert row["state"] == "RUNNING"
    assert slurm.queries == []


def test_failed_query_marks_job_unresolved_and_is_not_retried():
    slurm = FakeSlurm(SimpleNamespace(ok=False, stdout=""))
    row = _row()
    unresolved = set()

    _settle_departed_jobs(slurm, [row], set(), unresolved)
    _settle_departed_jobs(slurm, [row], set(), unresolved)

    assert row["state"] == "RUNNING"
    assert unresolved == {"6"}
    assert slurm.queries == ["6"]


def test_terminal_row_is_not_queried():
    slurm = FakeSlurm(SimpleNamespace(ok=True, stdout="JobState=COMPLETED"))
    row = _row(state="COMPLETED")

    _settle_departed_jobs(slurm, [row], set(), set())

    assert row["state"] == "COMPLETED"
    assert slurm.queries == []


def test_queries_at_most_five_departed_active_jobs_per_call():
    slurm = FakeSlurm(SimpleNamespace(ok=True, stdout="JobState=RUNNING"))
    rows = [_row(str(job_id)) for job_id in range(1, 8)]

    _settle_departed_jobs(slurm, rows, set(), set())

    assert slurm.queries == ["1", "2", "3", "4", "5"]


def test_still_active_scontrol_state_is_asked_again_next_refresh():
    slurm = FakeSlurm(SimpleNamespace(ok=True, stdout="JobId=6 JobState=COMPLETING"))
    row = _row()
    unresolved = set()

    _settle_departed_jobs(slurm, [row], set(), unresolved)
    slurm.response = SimpleNamespace(ok=True, stdout="JobId=6 JobState=COMPLETED")
    _settle_departed_jobs(slurm, [row], set(), unresolved)

    assert row["state"] == "COMPLETED"
    assert unresolved == set()
    assert slurm.queries == ["6", "6"]
