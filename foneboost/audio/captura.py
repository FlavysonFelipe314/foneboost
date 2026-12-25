"""Captura o som dos programas direto do Windows (process loopback)."""
import ctypes as C
import os
import threading
from ctypes import wintypes as W

import comtypes
import numpy as np
from comtypes import COMMETHOD, GUID, HRESULT, COMObject, IUnknown

EXCLUDE, INCLUDE = 1, 0


class WaveFormat(C.Structure):
    _pack_ = 1
    _layout_ = "ms"
    _fields_ = [("tag", W.WORD), ("channels", W.WORD), ("rate", W.DWORD), ("bytes_sec", W.DWORD),
                ("align", W.WORD), ("bits", W.WORD), ("extra", W.WORD)]


class Params(C.Structure):
    _fields_ = [("type", C.c_int), ("pid", W.DWORD), ("mode", C.c_int)]


class PropVariant(C.Structure):  # só o formato VT_BLOB
    _fields_ = [("vt", W.WORD), ("r1", W.WORD), ("r2", W.WORD), ("r3", W.WORD),
                ("size", W.ULONG), ("data", C.c_void_p)]


class IAgileObject(IUnknown):
    _iid_ = GUID("{94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90}")
    _methods_ = []


class IOperation(IUnknown):
    _iid_ = GUID("{72A22D78-CDE4-431D-B8CC-843A71199B6D}")
    _methods_ = [COMMETHOD([], HRESULT, "GetActivateResult",
                           (["in"], C.POINTER(C.c_long), "result"),
                           (["in"], C.POINTER(C.POINTER(IUnknown)), "obj"))]


class IHandler(IUnknown):
    _iid_ = GUID("{41D949AB-9862-444A-80F6-C261334DA5EB}")
    _methods_ = [COMMETHOD([], HRESULT, "ActivateCompleted", (["in"], C.POINTER(IOperation), "op"))]


class IAudioClient(IUnknown):
    _iid_ = GUID("{1CB9AD4C-DBFA-4C32-B178-C2F568A703B2}")
    _methods_ = [
        COMMETHOD([], HRESULT, "Initialize", (["in"], C.c_int, "share"), (["in"], W.DWORD, "flags"),
                  (["in"], C.c_longlong, "buffer"), (["in"], C.c_longlong, "period"),
                  (["in"], C.POINTER(WaveFormat), "fmt"), (["in"], C.c_void_p, "session")),
        COMMETHOD([], HRESULT, "GetBufferSize", (["in"], C.POINTER(C.c_uint32), "n")),
        COMMETHOD([], HRESULT, "GetStreamLatency", (["in"], C.POINTER(C.c_longlong), "n")),
        COMMETHOD([], HRESULT, "GetCurrentPadding", (["in"], C.POINTER(C.c_uint32), "n")),
        COMMETHOD([], HRESULT, "IsFormatSupported", (["in"], C.c_int, "share"),
                  (["in"], C.c_void_p, "fmt"), (["in"], C.c_void_p, "closest")),
        COMMETHOD([], HRESULT, "GetMixFormat", (["in"], C.c_void_p, "fmt")),
        COMMETHOD([], HRESULT, "GetDevicePeriod", (["in"], C.c_void_p, "a"), (["in"], C.c_void_p, "b")),
        COMMETHOD([], HRESULT, "Start"),
        COMMETHOD([], HRESULT, "Stop"),
        COMMETHOD([], HRESULT, "Reset"),
        COMMETHOD([], HRESULT, "SetEventHandle", (["in"], W.HANDLE, "event")),
        COMMETHOD([], HRESULT, "GetService", (["in"], C.POINTER(GUID), "iid"),
                  (["in"], C.POINTER(C.c_void_p), "obj")),
    ]


class ICaptureClient(IUnknown):
    _iid_ = GUID("{C8ADBD64-E71E-48A0-A4DE-185C395CD317}")
    _methods_ = [
        COMMETHOD([], HRESULT, "GetBuffer", (["in"], C.POINTER(C.c_void_p), "data"),
                  (["in"], C.POINTER(C.c_uint32), "frames"), (["in"], C.POINTER(W.DWORD), "flags"),
                  (["in"], C.c_void_p, "pos"), (["in"], C.c_void_p, "qpc")),
        COMMETHOD([], HRESULT, "ReleaseBuffer", (["in"], C.c_uint32, "frames")),
        COMMETHOD([], HRESULT, "GetNextPacketSize", (["in"], C.POINTER(C.c_uint32), "frames")),
    ]


class _Handler(COMObject):
    _com_interfaces_ = [IHandler, IAgileObject]

    def __init__(self):
        super().__init__()
        self.done = threading.Event()

    def ActivateCompleted(self, this, op):
        self.done.set()
        return 0


kernel = C.WinDLL("kernel32", use_last_error=True)
kernel.CreateEventW.restype = W.HANDLE
kernel.CreateEventW.argtypes = [C.c_void_p, W.BOOL, W.BOOL, W.LPCWSTR]
kernel.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
kernel.CloseHandle.argtypes = [W.HANDLE]


class Capture:
    """Entrega blocos float32 (n, 2) a `on_audio`, numa thread própria."""

    def __init__(self, rate, on_audio, pid=None, mode=EXCLUDE):
        self.rate, self.on_audio = rate, on_audio
        self.pid, self.mode = pid or os.getpid(), mode
        self.error, self.ready, self._stop = None, threading.Event(), threading.Event()
        self.thread = threading.Thread(target=self._main, daemon=True)

    def start(self):
        self.thread.start()
        if not self.ready.wait(6):
            self._stop.set()
            raise OSError("a captura de som do Windows não respondeu")
        if self.error:
            raise OSError(f"a captura de som falhou: {self.error}")

    def stop(self):
        self._stop.set()
        self.thread.join(2)

    def _main(self):
        comtypes.CoInitializeEx(0)
        task = W.DWORD()  # prioridade de áudio profissional do Windows
        C.WinDLL("avrt").AvSetMmThreadCharacteristicsW("Pro Audio", C.byref(task))
        try:
            self._run()
        except Exception as error:  # a interface mostra o erro
            self.error = error
        finally:
            self.ready.set()
            comtypes.CoUninitialize()

    def _activate(self):
        params = Params(1, self.pid, self.mode)
        prop = PropVariant(65, 0, 0, 0, C.sizeof(params), C.addressof(params))
        handler, op = _Handler(), C.POINTER(IOperation)()
        fn = C.WinDLL("mmdevapi").ActivateAudioInterfaceAsync
        fn.restype = HRESULT
        fn.argtypes = [W.LPCWSTR, C.POINTER(GUID), C.c_void_p, C.POINTER(IHandler),
                       C.POINTER(C.POINTER(IOperation))]
        fn("VAD\\Process_Loopback", C.byref(IAudioClient._iid_), C.byref(prop),
           handler.QueryInterface(IHandler), C.byref(op))
        if not handler.done.wait(5):
            raise OSError("tempo esgotado")
        code, obj = C.c_long(), C.POINTER(IUnknown)()
        op.GetActivateResult(C.byref(code), C.byref(obj))
        if code.value < 0:
            raise OSError(f"0x{code.value & 0xFFFFFFFF:08X}")
        return obj.QueryInterface(IAudioClient)

    def _run(self):
        client = self._activate()
        fmt = WaveFormat(3, 2, self.rate, self.rate * 8, 8, 32, 0)
        # LOOPBACK | EVENTCALLBACK | AUTOCONVERTPCM | SRC_DEFAULT_QUALITY
        client.Initialize(0, 0x00020000 | 0x00040000 | 0x80000000 | 0x08000000,
                          200000, 0, C.byref(fmt), None)
        event = kernel.CreateEventW(None, False, False, None)
        try:
            client.SetEventHandle(event)
            raw = C.c_void_p()
            client.GetService(C.byref(ICaptureClient._iid_), C.byref(raw))
            capture = C.cast(raw, C.POINTER(ICaptureClient))
            client.Start()
            self.ready.set()
            data, frames, flags = C.c_void_p(), C.c_uint32(), W.DWORD()
            while not self._stop.is_set():
                kernel.WaitForSingleObject(event, 100)
                capture.GetNextPacketSize(C.byref(frames))
                while frames.value:
                    capture.GetBuffer(C.byref(data), C.byref(frames), C.byref(flags), None, None)
                    n = frames.value
                    if flags.value & 2 or not data.value:
                        block = np.zeros((n, 2), "f4")
                    else:
                        block = np.frombuffer(C.string_at(data.value, n * 8), "f4").reshape(-1, 2)
                    capture.ReleaseBuffer(n)
                    self.on_audio(block)
                    capture.GetNextPacketSize(C.byref(frames))
            client.Stop()
        finally:
            kernel.CloseHandle(event)
