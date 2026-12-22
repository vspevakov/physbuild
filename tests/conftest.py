import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest


class Cluster:
    def __init__(self, directory: Path):
        self.directory = directory
        self.processes = {}
        self.urls = {}
        for name in ("store_service", "analysis_service", "gateway"):
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                self.urls[name] = f"http://127.0.0.1:{sock.getsockname()[1]}"

    def start(self, name):
        url = self.urls[name]
        env = dict(
            os.environ,
            STORE_DIR=str(self.directory / "store"),
            ANALYSIS_DIR=str(self.directory / "analysis"),
            STORE_URL=self.urls["store_service"],
            ANALYSIS_URL=self.urls["analysis_service"],
            HTTP_TIMEOUT="5",
        )
        cmd = [
            sys.executable, "-m", "uvicorn", f"{name}.main:app",
            "--host", "127.0.0.1", "--port", url.split(":")[-1],
            "--log-level", "warning",
        ]
        process = subprocess.Popen(cmd, cwd=Path(__file__).resolve().parents[1], env=env)
        self.processes[name] = process
        with httpx.Client(timeout=1, trust_env=False) as client:
            for _ in range(150):
                if process.poll() is not None:
                    break
                try:
                    if client.get(url + "/health").status_code == 200:
                        return
                except httpx.RequestError:
                    pass
                time.sleep(0.1)
        pytest.fail(f"{name} не запустился")

    def stop(self, name):
        process = self.processes.pop(name)
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    @contextmanager
    def offline(self, name):
        self.stop(name)
        try:
            yield
        finally:
            self.start(name)


@pytest.fixture(scope="session")
def cluster(tmp_path_factory):
    cluster = Cluster(tmp_path_factory.mktemp("physbuild"))
    try:
        for name in cluster.urls:
            cluster.start(name)
        yield cluster
    finally:
        for name in list(cluster.processes):
            cluster.stop(name)


@pytest.fixture
def api(cluster):
    with httpx.Client(base_url=cluster.urls["gateway"], timeout=15, trust_env=False) as client:
        yield client
