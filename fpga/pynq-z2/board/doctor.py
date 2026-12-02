"""Read only the information needed to identify an authorized PYNQ runtime."""

import json
import os
import platform
import shutil
import sys


def available_memory():
    with open("/proc/meminfo", encoding="ascii") as stream:
        for line in stream:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    return None


def main():
    import numpy
    import pynq
    print(json.dumps({"system":platform.system(), "release":platform.release(),
                      "machine":platform.machine(), "python":sys.version.split()[0],
                      "numpy":numpy.__version__, "pynq":pynq.__version__,
                      "allocate_available":callable(getattr(pynq, "allocate", None)),
                      "cpu_count":os.cpu_count(), "memory_available_bytes":available_memory(),
                      "free_disk_bytes":shutil.disk_usage(".").free}))


if __name__ == "__main__":
    main()
