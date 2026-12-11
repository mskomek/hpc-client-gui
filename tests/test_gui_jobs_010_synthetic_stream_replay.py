"""Synthetic replay coverage for provider-owned scheduler output streams.

This fixture is authored test data. It is not a recording from TRUBA or any
production HPC service.
"""

from __future__ import annotations

import pytest

from hpc_gui.services.output_channel_resolver import OutputResolver, definitions_from_provider
from hpc_gui.services.output_follower import OutputFollower, OutputFollowerState


pytestmark = pytest.mark.unit

SYNTHETIC_PROVIDER = {
    "streams": [
        {
            "id": "stdout",
            "role": "stdout",
            "labels": {"en": "Standard Output", "tr": "Standart Çıktı"},
            "resolver": "slurm.stdout",
            "order": 10,
        },
        {
            "id": "stderr",
            "role": "stderr",
            "labels": {"en": "Standard Error", "tr": "Standart Hata"},
            "resolver": "slurm.stderr",
            "order": 20,
        },
    ]
}


def _followers(job_id: str, generation: int, workdir: str):
    definitions = definitions_from_provider(SYNTHETIC_PROVIDER)
    channels = OutputResolver().resolve(
        definitions or [],
        job_id=job_id,
        workdir=workdir,
        scontrol_stdout=f"{workdir}/stdout.log",
        scontrol_stderr=f"{workdir}/stderr.log",
        language="tr",
    )
    return {
        channel.id: OutputFollower(OutputFollowerState(
            tracking_id=f"synthetic:{job_id}:{channel.id}",
            channel_id=channel.id,
            job_id=job_id,
            generation=generation,
            label=channel.label,
            path=channel.path,
            origin="automatic",
            roles=channel.roles,
        ))
        for channel in channels
    }


def test_synthetic_provider_streams_follow_partial_malformed_and_completed_logs():
    files = {}
    followers = _followers("7001", 1, "/synthetic/7001")
    stdout = followers["stdout"]
    stderr = followers["stderr"]

    def read(path):
        try:
            return files[path]
        except KeyError as error:
            raise FileNotFoundError(path) from error

    _, _, waiting = stdout.poll(read, force=True)
    assert waiting is True

    files[stdout.state.path] = "step 1 started"
    _, partial, waiting = stdout.poll(read, force=True)
    assert waiting is False
    assert partial == "step 1 started\n"

    files[stdout.state.path] += "\nstep 2 complete\n"
    chunk, followed, _ = stdout.poll(read, force=True)
    assert chunk == "\nstep 2 complete\n"
    assert "step 2 complete" in followed

    files[stderr.state.path] = "{partial-json\x00"
    _, malformed, _ = stderr.poll(read, force=True)
    assert malformed == "{partial-json\x00\n"
    assert stderr.state.label == "Standart Hata"

    # Final scheduler output remains readable until the follow is cancelled.
    files[stdout.state.path] += "\nfinal result: 0\n"
    _, completed, _ = stdout.poll(read, force=True)
    assert "final result: 0" in completed
    stdout.close()
    assert stdout.poll(lambda _path: pytest.fail("closed follower polled"), force=True)[1] == completed


def test_synthetic_multiple_job_replay_isolated_out_of_order_and_reconnect_safe():
    files = {
        "/synthetic/7001/stdout.log": "job-7001\n",
        "/synthetic/7002/stdout.log": "job-7002\n",
    }
    job_one = _followers("7001", 4, "/synthetic/7001")["stdout"]
    job_two = _followers("7002", 4, "/synthetic/7002")["stdout"]
    inode = {"value": 1}

    def stat_path(_path):
        return {"inode": inode["value"]}

    # The second job's response arrives first. Each follower owns its own path.
    _, second, _ = job_two.poll(lambda path: files[path], force=True)
    _, first, _ = job_one.poll(lambda path: files[path], stat_path=stat_path, force=True)
    assert second == "job-7002\n"
    assert first == "job-7001\n"

    files[job_one.state.path] = "truncated replacement\n"
    inode["value"] = 2
    _, replacement, _ = job_one.poll(
        lambda path: files[path], stat_path=stat_path, force=True
    )
    assert replacement == "truncated replacement\n"

    files["/synthetic/reconnected/stdout.log"] = "new session output\n"
    job_one.assign(
        channel_id="stdout",
        job_id="7001",
        generation=5,
        label="Standard Output",
        path="/synthetic/reconnected/stdout.log",
        origin="automatic",
        roles=("stdout",),
    )
    _, reconnected, waiting = job_one.poll(lambda path: files[path], force=True)
    assert waiting is False
    assert reconnected == "new session output\n"
    assert job_one.state.generation == 5
    assert job_two.text == "job-7002\n"


def test_malformed_provider_stream_declarations_are_rejected():
    malformed = {"streams": [
        {"id": "../stderr", "role": "stderr", "labels": {"en": "Error"},
         "resolver": "slurm.stderr", "order": 0},
        {"id": "stdout", "role": "stdout", "labels": {"en": "Output"},
         "resolver": "shell.command", "order": 1},
    ]}

    assert definitions_from_provider(malformed) == []
