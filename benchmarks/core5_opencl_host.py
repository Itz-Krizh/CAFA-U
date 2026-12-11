"""Minimal OpenCL host interface for the relation-recovery benchmark."""

import ctypes as c
import ctypes.util
from contextlib import AbstractContextManager

ptr, uint, size, ulong, integer = c.c_void_p, c.c_uint32, c.c_size_t, c.c_uint64, c.c_int
pp, pu, psz, pi = c.POINTER(ptr), c.POINTER(uint), c.POINTER(size), c.POINTER(integer)

API = {
    "GetPlatformIDs": (integer, uint, pp, pu),
    "GetDeviceIDs": (integer, ptr, ulong, uint, pp, pu),
    "GetDeviceInfo": (integer, ptr, uint, size, ptr, psz),
    "CreateContext": (ptr, ptr, uint, pp, ptr, ptr, pi),
    "CreateCommandQueue": (ptr, ptr, ptr, ulong, pi),
    "CreateProgramWithSource": (ptr, ptr, uint, c.POINTER(c.c_char_p), psz, pi),
    "BuildProgram": (integer, ptr, uint, pp, c.c_char_p, ptr, ptr),
    "GetProgramBuildInfo": (integer, ptr, ptr, uint, size, ptr, psz),
    "CreateBuffer": (ptr, ptr, ulong, size, ptr, pi),
    "CreateKernel": (ptr, ptr, c.c_char_p, pi),
    "SetKernelArg": (integer, ptr, uint, size, ptr),
    "EnqueueNDRangeKernel": (integer, ptr, ptr, uint, psz, psz, psz, uint, pp, pp),
    "EnqueueReadBuffer": (integer, ptr, ptr, uint, size, size, ptr, uint, pp, pp),
    "EnqueueWriteBuffer": (integer, ptr, ptr, uint, size, size, ptr, uint, pp, pp),
    "EnqueueFillBuffer": (integer, ptr, ptr, ptr, size, size, size, uint, pp, pp),
    "WaitForEvents": (integer, uint, pp),
    "GetEventProfilingInfo": (integer, ptr, uint, size, ptr, psz),
}


def check(status, action):
    if status:
        raise RuntimeError(f"{action}: OpenCL status {status}")


class OpenCL(AbstractContextManager):
    def __init__(self, source, kind):
        if hasattr(c, "WinDLL"):
            lib = c.WinDLL("OpenCL.dll")
        else:
            loader = ctypes.util.find_library("OpenCL")
            if not loader:
                raise RuntimeError("OpenCL loader is unavailable")
            lib = c.CDLL(loader)
        self.resources = []
        self.calls = {}
        for key, (result, *args) in API.items():
            function = getattr(lib, "cl" + key)
            function.argtypes, function.restype = args, result
            self.calls[key] = function
        for key in ("MemObject", "Kernel", "Event", "Program", "CommandQueue", "Context"):
            function = getattr(lib, "clRelease" + key)
            function.argtypes, function.restype = (ptr,), integer
            self.calls["Release" + key] = function

        try:
            platforms = uint()
            self.call("GetPlatformIDs", 0, None, c.byref(platforms))
            found = (ptr * platforms.value)()
            self.call("GetPlatformIDs", len(found), found, None)
            device = ptr()
            for platform in found:
                if self.calls["GetDeviceIDs"](platform, 4 if kind == "gpu" else 2,
                                             1, c.byref(device), None) == 0:
                    break
            if not device.value:
                raise RuntimeError(f"no OpenCL {kind} found")
            name = c.create_string_buffer(256)
            self.call("GetDeviceInfo", device, 0x102B, len(name), name, None)
            self.device = name.value.decode()
            self.context = self.create("Context", None, 1, c.byref(device), None, None)
            self.queue = self.create("CommandQueue", self.context, device, 2)
            encoded = c.c_char_p(source.encode())
            self.program = self.create("ProgramWithSource", self.context, 1, c.byref(encoded), None,
                                       resource="Program")
            if self.calls["BuildProgram"](self.program, 1, c.byref(device), b"-cl-std=CL1.2",
                                          None, None):
                log = c.create_string_buffer(32768)
                self.call("GetProgramBuildInfo", self.program, device, 0x1183, len(log), log, None)
                raise RuntimeError(log.value.decode(errors="replace"))
        except Exception:
            self.close()
            raise

    def call(self, name, *args):
        check(self.calls[name](*args), name)

    def create(self, name, *args, resource=None):
        status = integer()
        obj = ptr(self.calls["Create" + name](*args, c.byref(status)))
        check(status.value, "Create" + name)
        self.resources.append((resource or name, obj))
        return obj

    def buffer(self, length):
        return self.create("Buffer", self.context, 1, length * 4, None, resource="MemObject")

    def kernel(self, name, *args):
        kernel = self.create("Kernel", self.program, name.encode())
        self.arguments(kernel, *args)
        return kernel

    def arguments(self, kernel, *args):
        for index, value in enumerate(args):
            self.call("SetKernelArg", kernel, index, c.sizeof(value), c.byref(value))

    def launch(self, kernel, items, group):
        event = ptr()
        g, l = size(items), size(group)
        self.call("EnqueueNDRangeKernel", self.queue, kernel, 1, None, c.byref(g), c.byref(l),
                  0, None, c.byref(event))
        return event

    def seconds(self, event):
        first, last = ulong(), ulong()
        try:
            self.call("WaitForEvents", 1, c.byref(event))
            self.call("GetEventProfilingInfo", event, 0x1282, 8, c.byref(first), None)
            self.call("GetEventProfilingInfo", event, 0x1283, 8, c.byref(last), None)
            return (last.value - first.value) / 1e9
        finally:
            self.call("ReleaseEvent", event)

    def write(self, buffer, values):
        data = (uint * len(values)).from_buffer(values)
        self.call("EnqueueWriteBuffer", self.queue, buffer, 1, 0, len(values) * 4, data, 0, None, None)

    def read(self, buffer, values):
        if len(values):
            data = (uint * len(values)).from_buffer(values)
            self.call("EnqueueReadBuffer", self.queue, buffer, 1, 0, len(values) * 4, data, 0, None, None)
        return values

    def clear(self, buffer, count):
        zero = uint()
        self.call("EnqueueFillBuffer", self.queue, buffer, c.byref(zero), 4, 0, count * 4,
                  0, None, None)

    def close(self):
        for name, resource in reversed(self.resources):
            self.call("Release" + name, resource)
        self.resources.clear()

    def __exit__(self, *args):
        self.close()
