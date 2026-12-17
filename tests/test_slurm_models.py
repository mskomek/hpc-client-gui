import pytest

from hpc_gui.services.slurm_models import parse_sacct, parse_scontrol, parse_squeue

pytestmark = pytest.mark.contract


def test_parse_squeue_keeps_raw_rows_and_structured_fields() -> None:
    jobs = parse_squeue(
        "JOBID|PARTITION|NAME|USER|ST|TIME\n"
        "123|short|train|alice|R|00:12\n"
    )
    assert jobs[0].job_id == "123"
    assert jobs[0].partition == "short"
    assert jobs[0].state == "R"
    assert jobs[0].raw == "123|short|train|alice|R|00:12"


def test_parse_sacct_accepts_whitespace_columns_and_empty_output() -> None:
    jobs = parse_sacct(
        "JobID JobName State Elapsed MaxRSS\n"
        "123.batch train COMPLETED 00:10:12 1024M\n"
    )
    assert jobs[0].job_id == "123.batch"
    assert jobs[0].state == "COMPLETED"
    assert jobs[0].max_rss == "1024M"
    assert parse_sacct("") == []


def test_parse_sacct_reads_observed_scheduler_detail_fields() -> None:
    jobs = parse_sacct(
        "JobID|JobName|State|Elapsed|MaxRSS|ExitCode|NodeList|Reason|Command\n"
        "123|train|FAILED|00:01|1M|1:0|node[01-02]|OOM|/home/a/job.slurm\n"
    )
    assert jobs[0].exit_code == "1:0"
    assert jobs[0].nodelist == "node[01-02]"
    assert jobs[0].failure_reason == "OOM"
    assert jobs[0].script_path == "/home/a/job.slurm"

def test_parse_scontrol_extracts_detail_script_path() -> None:
    from hpc_gui.services.slurm_models import parse_scontrol

    job = parse_scontrol(
        "JobId=123 NodeList=node01 Reason=OOM ExitCode=1:0 "
        "WorkDir=/home/a/results StdOut=/home/a/results/out-123.log "
        "StdErr=/home/a/results/err-123.log Command=/home/a/job.slurm",
        "123",
    )
    assert job.nodelist == "node01"
    assert job.failure_reason == "OOM"
    assert job.exit_code == "1:0"
    assert job.script_path == "/home/a/job.slurm"
    assert job.workdir == "/home/a/results"
    assert job.stdout_path == "/home/a/results/out-123.log"
    assert job.stderr_path == "/home/a/results/err-123.log"


def test_parse_scontrol_keeps_spaces_in_scheduler_paths() -> None:
    job = parse_scontrol(
        "JobId=9 WorkDir=/home/a/my results StdOut=/home/a/my results/out 9.log "
        "StdErr=/home/a/my results/err 9.log",
        "9",
    )
    assert job.workdir == "/home/a/my results"
    assert job.stdout_path == "/home/a/my results/out 9.log"
    assert job.stderr_path == "/home/a/my results/err 9.log"


def test_scontrol_empty_nodelist_on_pending_job_stays_empty():
    # TRUBA prints "NodeList=" with nothing after it for a pending job; the
    # next line must not be read as its value.
    raw = (
        "JobId=7000001 JobName=cal3-run\n"
        "   JobState=PENDING Reason=Priority Dependency=(null)\n"
        "   ReqNodeList=(null) ExcNodeList=(null)\n"
        "   NodeList=\n"
        "   NumNodes=1-1 NumCPUs=10 NumTasks=10 CPUs/Task=1\n"
        "   WorkDir=/arf/scratch/user/run\n"
        "   StdOut=/arf/scratch/user/run/logs/cal3-7000001.out\n"
    )
    job = parse_scontrol(raw, "7000001")
    assert job.nodelist == ""
    assert job.nodes == "1-1"
    assert job.cpus == "10"
    assert job.state == "PENDING"
    assert job.reason == "Priority"
    assert job.stdout_path == "/arf/scratch/user/run/logs/cal3-7000001.out"
