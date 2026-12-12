"""Read NVIDIA driver counters via NVML without creating a CUDA context."""

import ctypes as ct


class _Utilization(ct.Structure):
    _fields_ = [("gpu", ct.c_uint), ("memory", ct.c_uint)]


class _Memory(ct.Structure):
    # nvmlMemory_v2_t separates driver reservations from allocated memory.
    _fields_ = [
        ("version", ct.c_uint), ("total", ct.c_ulonglong), ("reserved", ct.c_ulonglong),
        ("free", ct.c_ulonglong), ("used", ct.c_ulonglong),
    ]


def _memory(lib, handle):
    memory = _Memory(version=ct.sizeof(_Memory) | (2 << 24))
    if lib.nvmlDeviceGetMemoryInfo_v2(handle, ct.byref(memory)) == 0 and memory.total:
        return memory
    return None


def _select(lib):
    count = ct.c_uint()
    if lib.nvmlDeviceGetCount_v2(ct.byref(count)) != 0:
        return None
    best, largest = None, -1
    for index in range(count.value):
        handle = ct.c_void_p()
        if lib.nvmlDeviceGetHandleByIndex_v2(index, ct.byref(handle)) != 0:
            continue
        memory = _memory(lib, handle)
        total = memory.total if memory else 0
        if total > largest:
            best, largest = handle, total
    return best


class Monitor:
    """Keep one device selected so utilization and memory never mix adapters."""

    def __init__(self):
        self.lib = None
        self.handle = None
        self.name = "NVIDIA"
        try:
            lib = ct.CDLL("libnvidia-ml.so.1")
            if lib.nvmlInit_v2() != 0:
                return
            self.lib = lib
            self.handle = _select(lib)
            if self.handle is not None:
                name = ct.create_string_buffer(128)
                if lib.nvmlDeviceGetName(self.handle, name, len(name)) == 0:
                    self.name = name.value.decode(errors="replace")
        except (AttributeError, OSError):
            # Missing driver or unsupported NVML ABI.
            self.close()

    def close(self):
        if self.lib is not None:
            self.lib.nvmlShutdown()
            self.lib = self.handle = None

    def _sensor(self, symbol, *args):
        fn = getattr(self.lib, symbol, None)
        value = ct.c_uint()
        if fn and fn(self.handle, *args, ct.byref(value)) == 0:
            return value.value
        return None

    def read(self):
        if self.handle is None:
            return None
        rates = _Utilization()
        busy = None
        if self.lib.nvmlDeviceGetUtilizationRates(self.handle, ct.byref(rates)) == 0:
            busy = rates.gpu
        memory = _memory(self.lib, self.handle)
        power = self._sensor("nvmlDeviceGetPowerUsage")
        return {
            "gpu_name": self.name,
            "gpu": busy,
            "vram": round(100 * memory.used / memory.total) if memory else None,
            "vram_used_mib": memory.used // 2**20 if memory else None,
            "vram_total_mib": memory.total // 2**20 if memory else None,
            "gpu_temperature": self._sensor("nvmlDeviceGetTemperature", 0),
            "gpu_power_w": round(power / 1000, 1) if power is not None else None,
            "gpu_fan": self._sensor("nvmlDeviceGetFanSpeed"),
        }
