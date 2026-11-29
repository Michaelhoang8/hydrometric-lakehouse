"""Executed in separate Spark containers, including three unclean process exits."""

import os
from pathlib import Path
import sys
import uuid
import json

from lakehouse import engine
from lakehouse.source import ROOT, save_json, verify

phase = sys.argv[1]
pointer = ROOT / "runtime/restart-current.json"
if phase == "prepare":
    workspace = ROOT / "runtime" / ("restart-" + uuid.uuid4().hex[:12])
    workspace.mkdir(parents=True)
    save_json(pointer, {"path": str(workspace)})
else:
    workspace = Path(json.loads(pointer.read_text())["path"])
spark = engine.session(workspace / "warehouse")
engine.initialize(spark)
_, rows = verify()
first, second = rows[:1], rows[1:2]

if phase == "prepare":
    try:
        engine.ingest(spark, first, "restart-first", fail_at="after_branch")
    except RuntimeError:
        print("UNCLEAN_EXIT_AFTER_BRANCH", flush=True)
        os._exit(86)
    raise AssertionError("Crash boundary not reached")
elif phase == "recover_stage":
    assert spark.table(engine.TABLE).count() == 0
    try:
        engine.ingest(spark, first, "restart-first", fail_at="after_stage")
    except RuntimeError:
        print("UNCLEAN_EXIT_AFTER_STAGE", flush=True)
        os._exit(86)
    raise AssertionError("Crash boundary not reached")
elif phase == "recover_publish":
    assert spark.table(engine.TABLE).count() == 0
    first_result = engine.ingest(spark, first, "restart-first")
    save_json(workspace / "first.json", first_result)
    try:
        engine.ingest(spark, second, "restart-second", fail_at="after_publish")
    except RuntimeError:
        print("UNCLEAN_EXIT_AFTER_PUBLISH", flush=True)
        os._exit(86)
    raise AssertionError("Crash boundary not reached")
else:
    try:
        before = engine.head(spark)
        result = engine.ingest(spark, second, "restart-second")
        assert result["status"] == "replay" and engine.head(spark) == before
        refs = engine.java_table(spark).refs().keySet().toArray()
        assert not any(str(ref).startswith("stage_") for ref in refs)
        actual = engine.validate_daily(
            spark.table(engine.TABLE), first[0]["NO_DAYS"] + second[0]["NO_DAYS"]
        )
        # A real separate OS process cannot acquire the same local writer lock.
        import subprocess

        with engine.writer_lock(workspace / "writer.lock"):
            lock_probe = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import fcntl,sys; f=open(sys.argv[1],'a+'); fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)",
                    str(workspace / "writer.lock"),
                ],
                capture_output=True,
                text=True,
            )
            assert lock_probe.returncode != 0 and "BlockingIOError" in lock_probe.stderr
        save_json(
            ROOT / "reports/process-recovery.json",
            {
                "passed": True,
                "separate_spark_processes": 4,
                "unclean_python_exit_code": 86,
                "boundaries": [
                    "after branch creation before append",
                    "after staging before publication",
                    "after publication before acknowledgment",
                ],
                "final_daily_rows": actual,
                "final_snapshot_id": str(before),
                "fresh_process_replay_status": result["status"],
                "matching_staging_refs_removed": True,
                "concurrent_local_writer_rejected": True,
                "limit": "Unclean driver-process exit, not host power loss or distributed writer consensus.",
            },
        )
        print("FRESH_PROCESS_RECOVERY_PASSED", actual, flush=True)
    finally:
        spark.stop()
