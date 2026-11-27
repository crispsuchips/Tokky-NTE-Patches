#!/usr/bin/env python3
# CN 1.5.8 / CN 1.5.13 runtime patch for Tokky-NTE v0.4.91.
# This script patches the manually-mapped Tokky image in HTGame.exe.
import argparse
import ctypes
import ctypes.wintypes as wt
import hashlib
import os
import re
import struct
import sys
import time

EXPECTED_TOKKY_SHA256 = "01154B3E31E2BA5798725396E648B66AF7EFBE8C3B9D11E607738097D2EE0E15"
EXPECTED_TOKKY_SIZE = 14045696
EXPECTED_GAME_SIZE = 282326624
EXPECTED_GAME_SHA256 = {
    "1DB8EAA498979350127FB051D7DB7F8C1D379A207474FD648E610A3F7BA156BF": "CN 1.5.8",
    "C3D9EECFB1854CB22E83C05AC592786123A06A573E3B73EEA6F3A4DBC7BD0FF3": "CN 1.5.13",
}

TEXT_RVA = 0x1000
TEXT_SIZE = 0x2F034

GO_OLD = struct.pack("<I", 0x10380F00)
GO_NEW = struct.pack("<I", 0x1038EF80)
PE_OLD = struct.pack("<I", 0x18D4D20)
PE_NEW = struct.pack("<I", 0x18D4F80)
FN_OLD = struct.pack("<I", 0x1691540)
FN_NEW = struct.pack("<I", 0x16917A0)
GW_OLD = struct.pack("<I", 0xFF1ADB0)
GW_NEW = struct.pack("<I", 0xFF28DB0)
GW_CTX = b"\x48\x8B\x98" + GW_OLD

CTX_FIELDS = [
    ("level", 0x41110),
    ("pc", 0x41118),
    ("world", 0x41120),
    ("pawn", 0x41128),
    ("localplayer", 0x41130),
    ("gameinstance", 0x41138),
]

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.ReadProcessMemory.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_size_t)
]
k32.WriteProcessMemory.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_size_t)
]
k32.VirtualProtectEx.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD,
    ctypes.POINTER(wt.DWORD)
]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("cntUsage", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", ctypes.c_void_p),
        ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD),
        ("th32ParentProcessID", wt.DWORD),
        ("pcPriClassBase", wt.LONG),
        ("dwFlags", wt.DWORD),
        ("szExeFile", wt.WCHAR * 260),
    ]


def find_pid(name="HTGame.exe"):
    k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    k32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    if snap in (0, ctypes.c_void_p(-1).value):
        return 0
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(entry)
    pid = 0
    try:
        if k32.Process32FirstW(snap, ctypes.byref(entry)):
            while True:
                if entry.szExeFile.lower() == name.lower():
                    pid = entry.th32ProcessID
                    break
                if not k32.Process32NextW(snap, ctypes.byref(entry)):
                    break
    finally:
        k32.CloseHandle(snap)
    return pid


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def read_log_tail(max_bytes=16 * 1024 * 1024):
    path = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Tokky-NTE", "lifetime.log")
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - max_bytes))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def wait_stage_base(pid, timeout):
    pattern = re.compile(
        r"pid=(\d+)\] bootstrap stage=1 dllmain_entry base=([0-9A-Fa-f]+)"
    )
    end = time.time() + timeout
    while True:
        text = read_log_tail()
        matches = []
        for m in pattern.finditer(text):
            if int(m.group(1)) == pid:
                matches.append(m)
        if matches:
            return int(matches[-1].group(2), 16)
        if time.time() >= end:
            return 0
        time.sleep(0.5)


def read(h, addr, n):
    buf = ctypes.create_string_buffer(n)
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(
        h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)
    ):
        return None
    return buf.raw[:got.value]


def write(h, addr, data):
    old = wt.DWORD()
    if not k32.VirtualProtectEx(
        h, ctypes.c_void_p(addr), len(data), 0x40, ctypes.byref(old)
    ):
        return False
    buf = ctypes.create_string_buffer(data)
    got = ctypes.c_size_t()
    ok = k32.WriteProcessMemory(
        h, ctypes.c_void_p(addr), buf, len(data), ctypes.byref(got)
    )
    k32.VirtualProtectEx(
        h, ctypes.c_void_p(addr), len(data), old.value, ctypes.byref(old)
    )
    return bool(ok)


def qword(h, addr):
    b = read(h, addr, 8)
    return struct.unpack("<Q", b)[0] if b and len(b) == 8 else None


def scan_sites(text):
    go_sites, pe_sites, fn_sites, gw_sites = [], [], [], []
    for i in [m for m in range(len(text)) if text.startswith(GO_OLD, m)]:
        pre = text[max(0, i - 4):i]
        if pre[-2:] == b"\x48\x05" \
           or (len(pre) >= 3 and pre[-3:-1] == b"\x48\x8d") \
           or (len(pre) >= 4 and pre[-4:-1] == b"\xc7\x44\x24"):
            go_sites.append(i)
    for i in [m for m in range(len(text)) if text.startswith(PE_OLD, m)]:
        pre = text[max(0, i - 4):i]
        if (len(pre) >= 3 and pre[-3:-1] == b"\x48\x8d") \
           or (len(pre) >= 4 and pre[-4:-1] == b"\xc7\x44\x24"):
            pe_sites.append(i)
    for i in [m for m in range(len(text)) if text.startswith(FN_OLD, m)]:
        if text[max(0, i - 2):i] == b"\x48\x05":
            fn_sites.append(i)
    for i in [m for m in range(len(text)) if text.startswith(GW_CTX, m)]:
        gw_sites.append(i)
    return go_sites, pe_sites, fn_sites, gw_sites


def counts(h, base):
    text = read(h, base + TEXT_RVA, TEXT_SIZE) or b""
    return (
        sum(1 for i in range(len(text)) if text.startswith(GO_NEW, i)),
        sum(1 for i in range(len(text)) if text.startswith(PE_NEW, i)),
        sum(1 for i in range(len(text)) if text.startswith(FN_NEW, i)),
        sum(1 for i in range(len(text)) if text.startswith(b"\x48\x8B\x98" + GW_NEW, i)),
    )


def wait_context(h, base, timeout):
    end = time.time() + timeout
    values = {}
    while True:
        values = {name: qword(h, base + rva) for name, rva in CTX_FIELDS}
        if values.get("world") and values.get("level") and values.get("pc") and values.get("pawn"):
            return values
        if time.time() >= end:
            return values
        time.sleep(0.5)


def main():
    ap = argparse.ArgumentParser(
        description="CN 1.5.8 / CN 1.5.13 runtime patch for Tokky-NTE v0.4.91")
    ap.add_argument("--tokky", required=True, help="path to Tokky-NTE.dll v0.4.91")
    ap.add_argument("--pid", type=int, default=0)
    ap.add_argument("--game-exe", default="", help="optional HTGame.exe path for version check")
    ap.add_argument("--process-timeout", type=int, default=300)
    ap.add_argument("--stage-timeout", type=int, default=300)
    ap.add_argument("--world-timeout", type=int, default=300)
    ap.add_argument("--no-wait-world", action="store_true")
    args = ap.parse_args()

    if not os.path.isfile(args.tokky):
        print("Tokky-NTE.dll not found:", args.tokky)
        print("Place Tokky-NTE.dll v0.4.91 here or pass --tokky <path>.")
        return 2
    if os.path.getsize(args.tokky) != EXPECTED_TOKKY_SIZE:
        print("Tokky size mismatch: expected %d, got %d" %
              (EXPECTED_TOKKY_SIZE, os.path.getsize(args.tokky)))
        return 2
    got = sha256_file(args.tokky)
    if got != EXPECTED_TOKKY_SHA256:
        print("Tokky SHA-256 mismatch: expected", EXPECTED_TOKKY_SHA256)
        print("got:", got)
        return 2

    if args.game_exe:
        if not os.path.isfile(args.game_exe):
            print("Game exe not found:", args.game_exe)
            return 2
        if os.path.getsize(args.game_exe) != EXPECTED_GAME_SIZE:
            print("Game exe size mismatch for CN 1.5.8 / CN 1.5.13.")
            print("expected:", EXPECTED_GAME_SIZE, "got:", os.path.getsize(args.game_exe))
            return 2
        got_game = sha256_file(args.game_exe)
        if got_game not in EXPECTED_GAME_SHA256:
            print("Game exe SHA-256 mismatch for CN 1.5.8 / CN 1.5.13.")
            print("supported builds:")
            for digest, label in EXPECTED_GAME_SHA256.items():
                print(" ", label, digest)
            print("got     :", got_game)
            return 2
        print("Game build:", EXPECTED_GAME_SHA256[got_game])

    pid = args.pid
    if not pid:
        print("Waiting for HTGame.exe...")
        end = time.time() + args.process_timeout
        while not pid and time.time() < end:
            pid = find_pid()
            if not pid:
                time.sleep(0.5)
    if not pid:
        print("HTGame.exe is not running.")
        print("Start the game and inject Tokky-NTE.dll v0.4.91 first.")
        return 2

    base = wait_stage_base(pid, args.stage_timeout)
    if not base:
        print("Tokky stage=1 not found for pid", pid)
        print("Make sure the injector has connected and lifetime.log is writable.")
        return 3

    h = k32.OpenProcess(0x0438, False, pid)
    if not h:
        print("OpenProcess failed:", ctypes.get_last_error())
        print("Run this script as administrator.")
        return 4

    try:
        text = read(h, base + TEXT_RVA, TEXT_SIZE)
        if not text:
            print("Tokky .text read failed.")
            return 4
        go, pe, fn, gw = scan_sites(text)
        if (len(go), len(pe), len(fn), len(gw)) != (15, 2, 1, 1):
            print("Unexpected patch-site counts: GObjects=%d ProcessEvent=%d FName=%d GWorld=%d" %
                  (len(go), len(pe), len(fn), len(gw)))
            print("Expected 15/2/1/1. The game/Tokky version may be different, or the image is already patched.")
            return 4

        ok = True
        for i in go:
            ok = write(h, base + TEXT_RVA + i, GO_NEW) and ok
        for i in pe:
            ok = write(h, base + TEXT_RVA + i, PE_NEW) and ok
        for i in fn:
            ok = write(h, base + TEXT_RVA + i, FN_NEW) and ok
        for i in gw:
            ok = write(h, base + TEXT_RVA + i + 3, GW_NEW) and ok

        check = counts(h, base)
        print("patched GObjects=%d ProcessEvent=%d FNameToString=%d GWorld=%d" %
              (len(go), len(pe), len(fn), len(gw)))
        print("verify newGO=%d newPE=%d newFN=%d newGW=%d" % check)
        if not ok or check != (15, 2, 1, 1):
            print("Patch verification failed.")
            return 5

        if args.no_wait_world:
            print("Patch applied. Enter the world to verify the player chain.")
            return 0

        print("Patch applied. Waiting for world context...")
        ctx = wait_context(h, base, args.world_timeout)
        for name, _ in CTX_FIELDS:
            print("%-12s = 0x%X" % (name, ctx.get(name) or 0))
        if ctx.get("world") and ctx.get("level") and ctx.get("pc") and ctx.get("pawn"):
            print("OK: player chain is live.")
            return 0
        print("World context did not become ready in time.")
        print("Enter the world and run this script again with --no-wait-world if needed.")
        return 6
    finally:
        k32.CloseHandle(h)


if __name__ == "__main__":
    raise SystemExit(main())
