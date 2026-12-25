"""Runs the real Dag inside Airflow, one day at a time. Skipped when Airflow is not installed."""
import importlib
import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
airflow = pytest.importorskip("airflow")


@pytest.fixture(scope="module")
def home(tmp_path_factory):
    folder = tmp_path_factory.mktemp("airflow")
    env = {"AIRFLOW_HOME": str(folder), "AIRFLOW__CORE__DAGS_FOLDER": str(ROOT / "dags"), "AIRFLOW__CORE__LOAD_EXAMPLES": "False",
           "DEPOSIT_CHECK_DATA": str(folder / "data"), "PATH": os.environ["PATH"], "HOME": os.environ.get("HOME", "/tmp")}
    subprocess.run(["airflow", "db", "migrate"], env=env, check=True, capture_output=True)
    return env, folder


def airflow_command(env, *args):
    return subprocess.run(["airflow", *args], env=env, capture_output=True, text=True, timeout=110)


def test_the_file_has_no_import_errors(home):
    done = airflow_command(home[0], "dags", "list-import-errors", "-o", "json")
    assert done.returncode == 0 and json.loads(done.stdout[done.stdout.index("["):] if "[" in done.stdout else "[]") == [], done.stdout + done.stderr


@pytest.mark.parametrize("day, payouts", [("2026-12-15", 1), ("2026-12-19", 0)])
def test_one_day_runs_to_the_end(home, day, payouts):
    env, folder = home
    done = airflow_command(env, "dags", "test", "deposit_check", f"{day}T14:00:00+00:00")
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    text = done.stdout + done.stderr
    assert text.count("Deposit po_sample_") >= payouts
    assert "state=success" in text or "DagRun Finished" in text


def test_settings_that_matter():
    dag = importlib.import_module("deposit_check_dag").deposit_check()
    assert dag.catchup is True and dag.max_active_runs == 1
    assert dag.get_task("compare_with_bank").trigger_rule == "none_failed"
