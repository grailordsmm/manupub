"""Launch each production conversion in a bubblewrap sandbox without a network.

The systemd worker service limits memory and processes. One worker converts one
file at a time, so its limits apply to that conversion.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
MAX_WORK_BYTES = 512 * 1024**2


def command(work, module, *args):
    work = Path(work).resolve()
    jar = Path(os.environ["EPUBCHECK_JAR"]).resolve()
    # Only code and tools. Settings, secrets and other jobs stay outside.
    readable = [
        "/usr",
        "/etc/alternatives",
        "/etc/fonts",
        *(str(p) for p in Path("/etc").glob("java*")),
        sys.prefix,
        sys.base_prefix,
        str(APP / "backend"),
        str(APP / "tools"),
        str(APP / ".tools"),
        str(jar.parent),
        str(work.parent),
    ]
    mounts = []
    for name in ("bin", "sbin", "lib", "lib64"):
        mounts += ["--symlink", "usr/" + name, "/" + name]
    # /tmp comes first, so a job folder under it is not hidden afterwards.
    mounts += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
    for path in readable:
        mounts += ["--ro-bind-try", path, path]
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(work),
        "TMPDIR": str(work),
        "PYTHONUTF8": "1",
        "EPUBCHECK_JAR": str(jar),
        "JAVA_TOOL_OPTIONS": "-Xmx512m -XX:ActiveProcessorCount=2 -XX:-UsePerfData",
    }
    return [
        "bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        *mounts,
        "--bind",
        str(work),
        str(work),
        *(part for name, value in env.items() for part in ("--setenv", name, value)),
        "--chdir",
        str(APP),
        sys.executable,
        "-B",
        "-m",
        module,
        str(work),
        *args,
    ]


def limits():
    import resource

    seconds = int(os.getenv("MANUPUB_CPU_SECONDS", "280"))
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_WORK_BYTES, MAX_WORK_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def size(folder):
    total = 0
    for path in folder.rglob("*"):
        try:
            if not path.is_symlink() and path.is_file():
                total += path.stat().st_size
        except FileNotFoundError:
            pass
    return total


def run(work, module="backend.workers.engine", *args):
    work = Path(work).resolve()
    proc = subprocess.Popen(command(work, module, *args), preexec_fn=limits)
    try:
        while proc.poll() is None:
            if size(work) > MAX_WORK_BYTES:
                return 12
            time.sleep(0.1)
        return proc.returncode if 0 <= proc.returncode <= 255 else 12
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


if __name__ == "__main__":
    sys.exit(run(sys.argv[1]))
