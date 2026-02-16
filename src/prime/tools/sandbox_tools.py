from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from prime.core.logging import get_logger

log = get_logger("sandbox")


@dataclass(frozen=True)
class SandboxResult:
    exit_code: int
    stdout: str
    stderr: str


class SandboxError(RuntimeError):
    pass


def run_python_in_sandbox(
    code: str,
    workdir_host: str | Path = "data/outputs",
    image: str = "prime-sandbox:latest",
    timeout_sec: int = 20,
    network_disabled: bool = True,
) -> SandboxResult:
    """
    Executes a Python snippet inside a docker container.

    - Mounts workdir_host to /work (read-write).
    - Disables network by default.
    - Captures stdout/stderr deterministically.
    """
    workdir_host = Path(workdir_host).resolve()
    workdir_host.mkdir(parents=True, exist_ok=True)

    # Write code to a temp file under outputs so container can read it
    script_path = workdir_host / "_sandbox_run.py"
    script_path.write_text(code, encoding="utf-8")

    cmd = [
        "docker", "run", "--rm",
        "-v", f"{workdir_host}:/work",
        "-w", "/work",
    ]

    if network_disabled:
        cmd += ["--network", "none"]

    # modest resource limits (tunable)
    cmd += [
        "--cpus", os.getenv("PRIME_SANDBOX_CPUS", "1.0"),
        "--memory", os.getenv("PRIME_SANDBOX_MEM", "512m"),
        image,
        "python", "/work/_sandbox_run.py",
    ]

    try:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        return SandboxResult(exit_code=p.returncode, stdout=p.stdout, stderr=p.stderr)
    except subprocess.TimeoutExpired as e:
        log.error("Sandbox timed out after %ds", timeout_sec)
        raise SandboxError(f"Sandbox timed out after {timeout_sec}s") from e
    except FileNotFoundError as e:
        log.error("Docker not found")
        raise SandboxError("Docker not found. Is docker installed and running?") from e
