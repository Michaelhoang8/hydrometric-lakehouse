"""Pinned, resource-bounded Linux Spark runner; host requires Python 3.10+ and Docker."""

import argparse
import subprocess
import urllib.request

from lakehouse.source import ROOT, sha

IMAGE = "apache/spark@sha256:3d864798d744013fe002188f513307dc4ba43896b7983e21ccd4e9ba6f7cf6b9"
JAR = "iceberg-spark-runtime-3.5_2.12-1.10.0.jar"
JAR_SHA = "70f9471870b2d456167d703c829f098a446b86bb1379eee338c0efa03a341026"
JAR_URL = (
    "https://repo.maven.apache.org/maven2/org/apache/iceberg/iceberg-spark-runtime-3.5_2.12/1.10.0/"
    + JAR
)


def dependencies():
    path = ROOT / ".cache" / JAR
    path.parent.mkdir(exist_ok=True)
    if not path.exists() or sha(path) != JAR_SHA:
        temporary = path.with_suffix(".tmp")
        urllib.request.urlretrieve(JAR_URL, temporary)
        if sha(temporary) != JAR_SHA:
            raise ValueError("Iceberg artifact hash mismatch")
        temporary.replace(path)
    subprocess.run(["docker", "pull", IMAGE], check=True)


def container(script, mode, expected_exit=0):
    result = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--name",
            "hydrometric-lakehouse-run",
            "--cpus=2",
            "--memory=4g",
            "--network=none",
            "--hostname=localhost",
            "--user=0:0",
            "--mount",
            f"type=bind,source={ROOT},target=/workspace",
            "--workdir",
            "/workspace",
            "--env",
            "PYTHONPATH=/workspace",
            "--env",
            "SPARK_LOCAL_IP=127.0.0.1",
            IMAGE,
            "/opt/spark/bin/spark-submit",
            "--master",
            "local[2]",
            "--driver-memory",
            "1536m",
            "--jars",
            f"/workspace/.cache/{JAR}",
            script,
            mode,
        ]
    )
    if result.returncode != expected_exit:
        raise RuntimeError(f"Container exited {result.returncode}; expected {expected_exit}")


def run(mode):
    dependencies()
    if mode == "recovery":
        container("scripts/restart.py", "prepare", 86)
        container("scripts/restart.py", "recover_stage", 86)
        container("scripts/restart.py", "recover_publish", 86)
        container("scripts/restart.py", "complete")
    else:
        container("scripts/execute.py", mode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["probe", "full", "verify", "recovery", "dependencies"])
    args = parser.parse_args()
    if args.mode == "dependencies":
        dependencies()
    else:
        run(args.mode)
