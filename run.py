import signal
import subprocess
import sys
import time
from pathlib import Path

SERVICES = ("store_service", "analysis_service", "gateway")


def main() -> None:
    root = Path(__file__).parent
    processes = []
    try:
        for name in SERVICES:
            cmd = [sys.executable, "-m", f"{name}.main"]
            processes.append(subprocess.Popen(cmd, cwd=root))

        while processes:
            time.sleep(0.3)
            processes = [p for p in processes if p.poll() is None]
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            process.terminate()
        for process in processes:
            process.wait()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    main()
