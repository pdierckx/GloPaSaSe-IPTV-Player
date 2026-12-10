"""The IPTV provider login, kept in Windows Credential Manager.

One generic credential, TARGET ("GloPaSaSe IPTV-Player/Provider"), holds the login as JSON:
{"name", "host", "username", "password", "m3u_link"}. Windows encrypts it with the user's
account (DPAPI); it shows in Control Panel → Credential Manager → Windows Credentials.

migrate() (called once at start-up) moves an old plain-text Provider.conf in there and sends
the file to the Recycle Bin. Until then, load() still reads Provider.conf, so the command-line
tools keep working.
"""
import ctypes
import json
import os
from ctypes import wintypes

TARGET = "GloPaSaSe IPTV-Player/Provider"
PROVIDER_CONF = "Provider.conf"

CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2            # this user on this PC (not roamed to other PCs)
ERROR_NOT_FOUND = 1168
MAX_BLOB = 5 * 512                         # CRED_MAX_CREDENTIAL_BLOB_SIZE


class _CREDENTIAL(ctypes.Structure):
    _fields_ = [("Flags", wintypes.DWORD),
                ("Type", wintypes.DWORD),
                ("TargetName", wintypes.LPWSTR),
                ("Comment", wintypes.LPWSTR),
                ("LastWritten", wintypes.FILETIME),
                ("CredentialBlobSize", wintypes.DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                ("Persist", wintypes.DWORD),
                ("AttributeCount", wintypes.DWORD),
                ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPWSTR),
                ("UserName", wintypes.LPWSTR)]


_advapi = ctypes.WinDLL("advapi32", use_last_error=True)
_advapi.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                              ctypes.POINTER(ctypes.POINTER(_CREDENTIAL))]
_advapi.CredReadW.restype = wintypes.BOOL
_advapi.CredWriteW.argtypes = [ctypes.POINTER(_CREDENTIAL), wintypes.DWORD]
_advapi.CredWriteW.restype = wintypes.BOOL
_advapi.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
_advapi.CredDeleteW.restype = wintypes.BOOL
_advapi.CredFree.argtypes = [ctypes.c_void_p]
_advapi.CredFree.restype = None

FIELDS = ("name", "host", "username", "password", "m3u_link")


# ---------------------------------------------------------------- Credential Manager
def read_stored():
    """The stored login dict, or None when there is none."""
    pointer = ctypes.POINTER(_CREDENTIAL)()
    if not _advapi.CredReadW(TARGET, CRED_TYPE_GENERIC, 0, ctypes.byref(pointer)):
        error = ctypes.get_last_error()
        if error == ERROR_NOT_FOUND:
            return None
        raise ctypes.WinError(error)
    try:
        cred = pointer.contents
        blob = ctypes.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
    finally:
        _advapi.CredFree(pointer)
    try:
        data = json.loads(blob.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    return {key: str(data.get(key) or "") for key in FIELDS}


def store(login):
    """Save a login dict (FIELDS) in Credential Manager, replacing the previous one."""
    data = {key: str(login.get(key) or "").strip() for key in FIELDS}
    blob = json.dumps(data).encode("utf-8")
    if len(blob) > MAX_BLOB:
        raise ValueError("Provider login too long for Windows Credential Manager")
    buffer = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
    cred = _CREDENTIAL()
    cred.Type = CRED_TYPE_GENERIC
    cred.TargetName = TARGET
    cred.Comment = "IPTV provider login (GloPaSaSe IPTV-Player)"
    cred.CredentialBlobSize = len(blob)
    cred.CredentialBlob = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte))
    cred.Persist = CRED_PERSIST_LOCAL_MACHINE
    cred.UserName = data["username"] or None
    if not _advapi.CredWriteW(ctypes.byref(cred), 0):
        raise ctypes.WinError(ctypes.get_last_error())
    _forget_log_secrets()


def delete():
    """Remove the stored login (True when there was one)."""
    if _advapi.CredDeleteW(TARGET, CRED_TYPE_GENERIC, 0):
        _forget_log_secrets()
        return True
    if ctypes.get_last_error() == ERROR_NOT_FOUND:
        return False
    raise ctypes.WinError(ctypes.get_last_error())


def _forget_log_secrets():
    """The error log masks the login; let it pick up the new one."""
    try:
        import error_log
        error_log.forget_secrets()
    except Exception:
        pass


# ---------------------------------------------------------------- Provider.conf (old)
def read_conf(path=PROVIDER_CONF):
    """Login dict from a plain-text Provider.conf ('Key: value' lines), or None."""
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    conf = {}
    for line in lines:
        if ":" in line:
            key, value = line.split(":", 1)
            conf[key.strip().lower()] = value.strip()
    login = {"name": conf.get("name", ""), "host": conf.get("url/dns", ""),
             "username": conf.get("username", ""), "password": conf.get("password", ""),
             "m3u_link": conf.get("m3u link", "")}
    return login if any(login.values()) else None


def load():
    """The login (dict of FIELDS): Credential Manager, else Provider.conf, else None."""
    try:
        stored = read_stored()
    except OSError:
        stored = None
    return stored or read_conf()


def where():
    """'credential manager', 'file' (Provider.conf not migrated yet) or None."""
    try:
        if read_stored():
            return "credential manager"
    except OSError:
        pass
    return "file" if read_conf() else None


def migrate(path=PROVIDER_CONF):
    """Move a Provider.conf into Credential Manager, check it reads back the same, then send
    the file to the Recycle Bin (so it can still be restored). Returns True when it moved."""
    conf = read_conf(path)
    if not conf:
        return False
    try:
        stored = read_stored()
        if stored != conf:
            if stored and any(stored.values()):
                return False               # a login is already stored: never overwrite it with the file
            store(conf)
            if read_stored() != conf:
                return False
        return remove_conf(path)
    except Exception as e:
        import error_log
        error_log.error("Could not move Provider.conf into Windows Credential Manager", e)
        return False


def remove_conf(path=PROVIDER_CONF):
    """Send the old plain-text file to the Recycle Bin (once the login is stored)."""
    if not os.path.exists(path):
        return True
    try:
        from recordings_view import move_to_recycle_bin
        move_to_recycle_bin(os.path.abspath(path))
    except Exception as e:
        import error_log
        error_log.error("Could not move Provider.conf to the Recycle Bin", e)
    return not os.path.exists(path)
