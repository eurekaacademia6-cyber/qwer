from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import ctypes


class WindowsJob:
    def __init__(self):
        self.handle = None

        if os.name != "nt":
            return

        try:
            kernel32 = ctypes.windll.kernel32

            self.handle = kernel32.CreateJobObjectW(
                None,
                None,
            )

            if not self.handle:
                return

            JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = (
                0x00002000
            )

            # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
            # structure is 144 bytes on current Windows.
            class IO_COUNTERS(
                ctypes.Structure
            ):
                _fields_ = [
                    (
                        "ReadOperationCount",
                        ctypes.c_ulonglong,
                    ),
                    (
                        "WriteOperationCount",
                        ctypes.c_ulonglong,
                    ),
                    (
                        "OtherOperationCount",
                        ctypes.c_ulonglong,
                    ),
                    (
                        "ReadTransferCount",
                        ctypes.c_ulonglong,
                    ),
                    (
                        "WriteTransferCount",
                        ctypes.c_ulonglong,
                    ),
                    (
                        "OtherTransferCount",
                        ctypes.c_ulonglong,
                    ),
                ]

            class JOBOBJECT_BASIC_LIMIT_INFORMATION(
                ctypes.Structure
            ):
                _fields_ = [
                    (
                        "PerProcessUserTimeLimit",
                        ctypes.c_longlong,
                    ),
                    (
                        "PerJobUserTimeLimit",
                        ctypes.c_longlong,
                    ),
                    (
                        "LimitFlags",
                        ctypes.c_uint32,
                    ),
                    (
                        "MinimumWorkingSetSize",
                        ctypes.c_size_t,
                    ),
                    (
                        "MaximumWorkingSetSize",
                        ctypes.c_size_t,
                    ),
                    (
                        "ActiveProcessLimit",
                        ctypes.c_uint32,
                    ),
                    (
                        "Affinity",
                        ctypes.c_size_t,
                    ),
                    (
                        "PriorityClass",
                        ctypes.c_uint32,
                    ),
                    (
                        "SchedulingClass",
                        ctypes.c_uint32,
                    ),
                ]

            class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(
                ctypes.Structure
            ):
                _fields_ = [
                    (
                        "BasicLimitInformation",
                        JOBOBJECT_BASIC_LIMIT_INFORMATION,
                    ),
                    (
                        "IoInfo",
                        IO_COUNTERS,
                    ),
                    (
                        "ProcessMemoryLimit",
                        ctypes.c_size_t,
                    ),
                    (
                        "JobMemoryLimit",
                        ctypes.c_size_t,
                    ),
                    (
                        "PeakProcessMemoryUsed",
                        ctypes.c_size_t,
                    ),
                    (
                        "PeakJobMemoryUsed",
                        ctypes.c_size_t,
                    ),
                ]

            info = (
                JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
            )

            info.BasicLimitInformation.LimitFlags = (
                JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            )

            ok = kernel32.SetInformationJobObject(
                self.handle,
                9,
                ctypes.byref(info),
                ctypes.sizeof(info),
            )

            if not ok:
                kernel32.CloseHandle(
                    self.handle
                )
                self.handle = None

        except Exception:
            self.handle = None

    def assign(
        self,
        process_handle,
    ):
        if (
            os.name != "nt"
            or not self.handle
        ):
            return

        try:
            ctypes.windll.kernel32.AssignProcessToJobObject(
                self.handle,
                process_handle,
            )
        except Exception:
            pass

    def close(self):
        if self.handle:
            try:
                ctypes.windll.kernel32.CloseHandle(
                    self.handle
                )
            except Exception:
                pass

            self.handle = None


def log(message):
    try:
        folder = (
            Path.home()
            / "AppData"
            / "Local"
            / "QuotexVisionAI"
            / "logs"
        )

        folder.mkdir(
            parents=True,
            exist_ok=True,
        )

        path = (
            folder
            / "guardian.log"
        )

        with path.open(
            "a",
            encoding="utf-8",
        ) as f:
            f.write(
                time.strftime(
                    "%Y-%m-%d %H:%M:%S "
                )
                + message
                + "\n"
            )
    except Exception:
        pass


def child_command(
    host,
    port,
):
    if getattr(
        sys,
        "frozen",
        False,
    ):
        worker = (
            Path(sys.executable)
            .resolve()
            .parent
            / "worker"
            / "QuotexVisionAI-Worker.exe"
        )

        return [
            str(worker),
            "--host",
            str(host),
            "--port",
            str(port),
        ]

    worker = (
        Path(__file__)
        .resolve()
        .parent
        / "worker_entry.py"
    )

    return [
        sys.executable,
        str(worker),
        "--host",
        str(host),
        "--port",
        str(port),
    ]


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--host",
        default="127.0.0.1",
    )
    parser.add_argument(
        "--port",
        required=True,
        type=int,
    )

    args = parser.parse_args()

    backoff = 0.5
    job = WindowsJob()

    while True:
        child = None

        try:
            command = child_command(
                args.host,
                args.port,
            )

            log(
                "STARTING WORKER CHILD: "
                + " ".join(
                    command
                )
            )

            child = subprocess.Popen(
                command,
                cwd=str(
                    Path(
                        command[0]
                    ).resolve().parent
                ),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=(
                    getattr(
                        subprocess,
                        "CREATE_NO_WINDOW",
                        0,
                    )
                ),
            )

            job.assign(
                child._handle
            )

            exit_code = child.wait()

            log(
                f"WORKER CHILD EXITED: {exit_code}"
            )

        except KeyboardInterrupt:
            break

        except Exception:
            log(
                "GUARDIAN EXCEPTION:\n"
                + traceback.format_exc()
            )

        finally:
            child = None

        # The guardian intentionally stays alive.
        # A worker failure is treated as recoverable.
        time.sleep(
            backoff
        )

        backoff = min(
            8.0,
            backoff * 1.7,
        )

        # Successful long-running worker starts reset backoff.
        if backoff > 2.0:
            backoff = 1.0

    job.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
