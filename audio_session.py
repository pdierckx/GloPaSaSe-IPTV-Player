"""This program's volume in the Windows mixer (Volume Mixer → GloPaSaSe), via Core Audio.

Used while sharing: VLC then plays the sound through its stream output (`#duplicate{dst=display,…}`),
and libVLC's own volume calls fail (-1) because the player has no audio output of its own. The
mixer volume of this process still works and only changes what the PC plays, not the stream.

Plain ctypes COM (no extra package): IMMDeviceEnumerator → default render device →
IAudioSessionManager2 → each session of this process → ISimpleAudioVolume.
"""
import ctypes
import os
from ctypes import POINTER, byref, c_float, c_int, c_uint, c_void_p, wintypes

ole32 = ctypes.OleDLL("ole32")


class GUID(ctypes.Structure):
    _fields_ = [("data1", ctypes.c_ulong), ("data2", ctypes.c_ushort), ("data3", ctypes.c_ushort),
                ("data4", ctypes.c_ubyte * 8)]

    def __init__(self, text):
        super().__init__()
        ole32.CLSIDFromString(ctypes.c_wchar_p("{" + text + "}"), byref(self))


CLSID_MMDeviceEnumerator = GUID("BCDE0395-E52F-467C-8E3D-C4579291692E")
IID_IMMDeviceEnumerator = GUID("A95664D2-9614-4F35-A746-DE8DB63617E6")
IID_IAudioSessionManager2 = GUID("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")
IID_IAudioSessionControl2 = GUID("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
IID_ISimpleAudioVolume = GUID("87CE5498-68D6-44E5-9215-6DA47EF883D8")
CLSCTX_ALL = 23
E_RENDER, E_MULTIMEDIA = 0, 1


def _call(obj, index, *args, restype=ctypes.HRESULT):
    """Call method `index` of the COM vtable of `obj` (a c_void_p)."""
    vtable = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
    types = [type(a) if hasattr(type(a), "from_param") else c_void_p for a in args]   # byref(x) → pointer
    function = ctypes.WINFUNCTYPE(restype, c_void_p, *types)(vtable[index])
    return function(obj, *args)


def _release(obj):
    if obj:
        _call(obj, 2, restype=c_uint)


def _sessions(interface=None):
    """ISimpleAudioVolume (or `interface`, a GUID) of each audio session of this process (caller
    releases them)."""
    interface = interface or IID_ISimpleAudioVolume
    try:
        ole32.CoInitializeEx(None, 2)           # apartment threaded, like Tk's thread
    except OSError:
        pass                                     # already initialised (another mode is fine too)
    found, enumerator, device, manager, sessions = [], c_void_p(), c_void_p(), c_void_p(), c_void_p()
    try:
        ole32.CoCreateInstance(byref(CLSID_MMDeviceEnumerator), None, CLSCTX_ALL,
                               byref(IID_IMMDeviceEnumerator), byref(enumerator))
        _call(enumerator, 4, c_int(E_RENDER), c_int(E_MULTIMEDIA), byref(device))     # GetDefaultAudioEndpoint
        _call(device, 3, byref(IID_IAudioSessionManager2), c_uint(CLSCTX_ALL), c_void_p(), byref(manager))  # Activate
        _call(manager, 5, byref(sessions))                                              # GetSessionEnumerator
        count = c_int()
        _call(sessions, 3, byref(count))                                                # GetCount
        pid = os.getpid()
        for i in range(count.value):
            control, control2 = c_void_p(), c_void_p()
            try:
                _call(sessions, 4, c_int(i), byref(control))                            # GetSession
                _call(control, 0, byref(IID_IAudioSessionControl2), byref(control2))   # QueryInterface
                process = wintypes.DWORD()
                try:
                    _call(control2, 14, byref(process))                                 # GetProcessId
                except OSError:
                    continue                     # multi-process session: not ours
                if process.value == pid:
                    volume = c_void_p()
                    _call(control, 0, byref(interface), byref(volume))
                    found.append(volume)
            except OSError:
                continue
            finally:
                _release(control2)
                _release(control)
    except OSError:
        pass                                     # no audio device
    finally:
        for obj in (sessions, manager, device, enumerator):
            _release(obj)
    return found


def set_volume(level):
    """Set this process's mixer volume (0.0–1.0; 0 = silent). Returns how many sessions it
    changed (0 while no sound has started yet)."""
    level = c_float(max(0.0, min(1.0, level)))
    volumes = _sessions()
    try:
        for volume in volumes:
            _call(volume, 3, level, c_void_p())                                         # SetMasterVolume
            _call(volume, 5, wintypes.BOOL(False), c_void_p())                          # SetMute(False)
        return len(volumes)
    finally:
        for volume in volumes:
            _release(volume)


def get_volume():
    """This process's mixer volume (of its first session), or None while it has none."""
    volumes = _sessions()
    try:
        if not volumes:
            return None
        level = c_float()
        _call(volumes[0], 4, byref(level))                                              # GetMasterVolume
        return level.value
    finally:
        for volume in volumes:
            _release(volume)
