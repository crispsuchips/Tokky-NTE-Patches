#!/usr/bin/env python3
# CN 1.6.7 runtime patch for Tokky-NTE v0.4.91.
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
EXPECTED_GAME_SIZE = 293757536
EXPECTED_GAME_SHA256 = {
    "053430DE9BB84CBD9356069ACD2C3D0739686DCA90E448A420D673EDAF7EC6D1": "CN 1.6.7",
}

TEXT_RVA = 0x1000
TEXT_SIZE = 0x2F034

GO_OLD = struct.pack("<I", 0x10380F00)
GO_NEW = struct.pack("<I", 0x10DF6D80)
PE_OLD = struct.pack("<I", 0x18D4D20)
PE_NEW = struct.pack("<I", 0x1904590)
FN_OLD = struct.pack("<I", 0x1691540)
FN_NEW = struct.pack("<I", 0x16C0DB0)
GW_OLD = struct.pack("<I", 0xFF1ADB0)
GW_NEW = struct.pack("<I", 0x1096ADB0)
GW_CTX = b"\x48\x8B\x98" + GW_OLD

# CN 1.6.7 KillAura scan repair (in-memory Tokky .text only).
GAME_BASE = 0x140000000
GOBJECTS_RVA = 0x10DF6D80
GNAMES_RVA = 0x10D12C00
KA_PRED_RVA = 0x13500
KA_FILTER_SITE_RVA = 0x13CF2
KA_SKIP_JE_RVA = 0x13CF9
KA_BACK_RVA = 0x13D08
KA_FAIL_RVA = 0x13D9F
KA_OBJECT_RVA = 0x40050

# CN 1.6.7 WalkSpeed repair: pawn speed fields shifted +0x58 (old 0x20D8.. -> new 0x2130..).
# (rva of imm32 displacement, expected old value, new value)
WALKSPEED_SITES = [
    (0xC346, 0x20D8, 0x2130),
    (0xC415, 0x20DC, 0x2134),
    (0xC4CD, 0x20E4, 0x213C),
    (0xC585, 0x20EC, 0x2144),
    (0xC63D, 0x21A4, 0x21FC),
    (0xC6F5, 0x2160, 0x21B8),
    (0xC7AD, 0x2164, 0x21BC),
    (0xC865, 0x2168, 0x21C0),
]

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
k32.VirtualAllocEx.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD, wt.DWORD
]
k32.VirtualAllocEx.restype = ctypes.c_void_p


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


def _resolve_classes(h, names):
    """Find UClass objects by name via the 1.6.7 GObjects/GNames tables."""
    wanted = set(names)
    found = {}
    head = read(h, GAME_BASE + GOBJECTS_RVA, 0x40)
    if not head or len(head) < 0x40:
        return found
    chunk_table, = struct.unpack_from("<Q", head, 0)
    num = struct.unpack_from("<I", head, 0x14)[0]
    num_chunks = struct.unpack_from("<I", head, 0x1C)[0]
    if not chunk_table or not (0 < num < 0x8000000) or not (0 < num_chunks < 64):
        return found
    gn = read(h, GAME_BASE + GNAMES_RVA, 0x10 + 0x1000 * 8)
    if not gn:
        return found

    def fname(idx):
        if not idx:
            return None
        block = (idx >> 16) & 0xFFFF
        off = idx & 0xFFFF
        if block >= 0x1000:
            return None
        bp, = struct.unpack_from("<Q", gn, 0x10 + block * 8)
        if not bp:
            return None
        hdr = read(h, bp + off * 2, 2)
        if not hdr or len(hdr) < 2:
            return None
        hw, = struct.unpack("<H", hdr)
        wide = hw & 1
        ln = hw >> 6
        if ln <= 0 or ln > 200:
            return None
        s = read(h, bp + off * 2 + 2, ln * (2 if wide else 1))
        if not s:
            return None
        return s.decode("utf-16le" if wide else "latin1", "replace")

    def oname(o):
        b = read(h, o + 0x18, 8)
        if not b or len(b) < 8:
            return None
        return fname(struct.unpack_from("<I", b, 0)[0])

    for ci in range(num_chunks):
        cp = read(h, chunk_table + ci * 8, 8)
        if not cp:
            continue
        ptr, = struct.unpack_from("<Q", cp, 0)
        if not ptr:
            continue
        base_p = ptr - 8 if (ptr & 7) == 0 else ptr
        cnt = min(0x10000, num - ci * 0x10000)
        data = read(h, base_p + 8, cnt * 0x18)
        if not data:
            continue
        for i in range(len(data) // 0x18):
            o, = struct.unpack_from("<Q", data, i * 0x18)
            if not o:
                continue
            nm = oname(o)
            if nm in wanted and nm not in found:
                c = read(h, o + 0x10, 8)
                if c:
                    cpv, = struct.unpack_from("<Q", c, 0)
                    if cpv and oname(cpv) == "Class":
                        found[nm] = o
        if len(found) == len(wanted):
            break
    return found


def _build_filter_stub(cls_class, tokky_base):
    """Stub placed at KA_SKIP_JE_RVA: keep only real UClass objects with a valid hierarchy."""
    code = bytearray()
    labels = {}
    fixups = []

    def emit(b):
        code.extend(b)

    def jcc(op, name):
        emit(op)
        fixups.append((len(code), name))
        emit(b"\x00\x00\x00\x00")

    emit(b"\x48\x8B\x43\x10")                    # mov rax, [rbx+0x10]
    emit(b"\x48\x85\xC0")                        # test rax, rax
    jcc(b"\x0F\x84", "fail")
    emit(b"\x48\xBA" + struct.pack("<Q", cls_class))  # mov rdx, <Class class>
    emit(b"\x48\x39\xD0")                        # cmp rax, rdx
    jcc(b"\x0F\x84", "is_class")
    emit(b"\x8B\x4A\x38")                        # mov ecx, [rdx+0x38]
    emit(b"\x3B\x48\x38")                        # cmp ecx, [rax+0x38]
    jcc(b"\x0F\x8F", "fail")
    emit(b"\x4C\x8B\x40\x30")                    # mov r8, [rax+0x30]
    emit(b"\x4D\x85\xC0")                        # test r8, r8
    jcc(b"\x0F\x84", "fail")
    emit(b"\x4C\x8D\x4A\x30")                    # lea r9, [rdx+0x30]
    emit(b"\x4D\x39\x0C\xC8")                    # cmp [r8+rcx*8], r9
    jcc(b"\x0F\x85", "fail")
    labels["is_class"] = len(code)
    emit(b"\x4C\x39\xF3")                        # cmp rbx, r14 (skip GameplayEffect class itself)
    jcc(b"\x0F\x84", "fail")
    emit(b"\x4C\x8B\x43\x30")                    # mov r8, [rbx+0x30]
    emit(b"\x4D\x85\xC0")                        # test r8, r8
    jcc(b"\x0F\x84", "fail")
    emit(b"\x8B\x4B\x38")                        # mov ecx, [rbx+0x38]
    emit(b"\x83\xF9\x40")                        # cmp ecx, 0x40
    jcc(b"\x0F\x87", "fail")
    emit(b"\x48\xB8" + struct.pack("<Q", tokky_base + KA_BACK_RVA))
    emit(b"\xFF\xE0")                            # jmp rax
    labels["fail"] = len(code)
    emit(b"\x48\xB8" + struct.pack("<Q", tokky_base + KA_FAIL_RVA))
    emit(b"\xFF\xE0")                            # jmp rax
    for pos, name in fixups:
        code[pos:pos + 4] = struct.pack("<I", (labels[name] - (pos + 4)) & 0xFFFFFFFF)
    return bytes(code)


def repair_killaura(h, base):
    """Restore KillAura's GObjects damage-GE scan on the 1.6.7 GameplayEffect layout."""
    found = _resolve_classes(h, ("Class", "DamageExecutionCalculation"))
    cls_class = found.get("Class", 0)
    dmg = found.get("DamageExecutionCalculation", 0)
    if not cls_class or not dmg:
        print("KillAura repair skipped: class lookup failed (Class=%s Damage=%s)" %
              (hex(cls_class) if cls_class else "?", hex(dmg) if dmg else "?"))
        return False

    pred_orig = read(h, base + KA_PRED_RVA, 4)
    site_orig = read(h, base + KA_FILTER_SITE_RVA, 8)
    if pred_orig == b"\x48\x8B\x81\x58" and site_orig and site_orig[:7] == b"\x90" * 7:
        print("KillAura repair: already applied.")
        return True
    if not pred_orig or pred_orig[:4] != b"\x48\x89\x5C\x24" or not site_orig or site_orig[:7] != b"\xF6\x80\xD8\x00\x00\x00\x20":
        print("KillAura repair skipped: unexpected Tokky code bytes (version mismatch?)")
        return False

    # Predicate at KA_PRED_RVA: accept a GameplayEffect CDO whose first execution class is DamageExecutionCalculation.
    pred = bytearray()
    pred += bytes.fromhex("488B8158020000")      # mov rax, [rcx+0x258]  (CDO Executions data)
    pred += bytes.fromhex("4885C0")              # test rax, rax
    pred += bytes.fromhex("7426")                # je false
    pred += bytes.fromhex("8B9160020000")        # mov edx, [rcx+0x260]  (Executions num)
    pred += bytes.fromhex("85D2")                # test edx, edx
    pred += bytes.fromhex("7E1C")                # jle false
    pred += bytes.fromhex("488B00")              # mov rax, [rax]        (first execution class)
    pred += bytes.fromhex("4885C0")              # test rax, rax
    pred += bytes.fromhex("7414")                # jz false
    pred += b"\x48\xB9" + struct.pack("<Q", dmg) # mov rcx, <DamageExecutionCalculation>
    pred += bytes.fromhex("4839C8")              # cmp rax, rcx
    pred += bytes.fromhex("0F94C0")              # sete al
    pred += bytes.fromhex("0FB6C0")              # movzx eax, al
    pred += bytes.fromhex("C3")                  # ret
    pred += bytes.fromhex("31C0")                # false: xor eax, eax
    pred += bytes.fromhex("C3")                  # ret
    assert len(pred) == 0x35

    cave = k32.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
    if not cave:
        print("KillAura repair skipped: VirtualAllocEx failed err=%d" % ctypes.get_last_error())
        return False
    stub = _build_filter_stub(cls_class, base)
    site = b"\x48\xB8" + struct.pack("<Q", cave) + b"\xFF\xE0" + b"\x90\x90\x90"

    ok = True
    ok = write(h, base + KA_PRED_RVA, bytes(pred)) and ok
    ok = write(h, cave, stub) and ok
    ok = write(h, base + KA_SKIP_JE_RVA, site) and ok
    ok = write(h, base + KA_FILTER_SITE_RVA, b"\x90" * 7) and ok
    chk_pred = read(h, base + KA_PRED_RVA, len(pred))
    chk_stub = read(h, cave, len(stub))
    chk_site = read(h, base + KA_SKIP_JE_RVA, len(site))
    if not ok or chk_pred != bytes(pred) or chk_stub != stub or chk_site != site:
        print("KillAura repair verification failed.")
        return False

    # Force the next KillAura tick to rescan with the repaired code.
    write(h, base + KA_OBJECT_RVA + 0x98, b"\x00")
    print("KillAura repair: applied (DamageExecutionCalculation GEs accepted; cave=0x%X)" % cave)
    return True


def repair_walkspeed(h, base):
    """Retarget the WalkSpeed feature's pawn-field offsets to the 1.6.7 layout (+0x58 shift)."""
    applied = already = 0
    for rva, old, new in WALKSPEED_SITES:
        cur = read(h, base + rva, 4)
        if not cur or len(cur) < 4:
            print("WalkSpeed repair skipped: read failed at RVA 0x%X" % rva)
            return False
        val = struct.unpack("<I", cur)[0]
        if val == new:
            already += 1
            continue
        if val != old:
            print("WalkSpeed repair skipped: unexpected bytes at RVA 0x%X (%s)" % (rva, cur.hex()))
            return False
        if not write(h, base + rva, struct.pack("<I", new)):
            print("WalkSpeed repair failed: write failed at RVA 0x%X" % rva)
            return False
        applied += 1
    if applied:
        print("WalkSpeed repair: retargeted %d pawn speed fields (+0x58 shift)" % applied)
    elif already:
        print("WalkSpeed repair: already applied.")
    return True


def main():
    ap = argparse.ArgumentParser(
        description="CN 1.6.7 runtime patch for Tokky-NTE v0.4.91")
    ap.add_argument("--tokky", required=True, help="path to Tokky-NTE.dll v0.4.91")
    ap.add_argument("--pid", type=int, default=0)
    ap.add_argument("--game-exe", default="", help="optional HTGame.exe path for version check")
    ap.add_argument("--process-timeout", type=int, default=300)
    ap.add_argument("--stage-timeout", type=int, default=300)
    ap.add_argument("--world-timeout", type=int, default=300)
    ap.add_argument("--no-wait-world", action="store_true")
    ap.add_argument("--no-killaura", action="store_true",
                    help="skip the KillAura GObjects scan repair")
    ap.add_argument("--no-walkspeed", action="store_true",
                    help="skip the WalkSpeed pawn-field retarget")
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
            print("Game exe size mismatch for CN 1.6.7.")
            print("expected:", EXPECTED_GAME_SIZE, "got:", os.path.getsize(args.game_exe))
            return 2
        got_game = sha256_file(args.game_exe)
        if got_game not in EXPECTED_GAME_SHA256:
            print("Game exe SHA-256 mismatch for CN 1.6.7.")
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

        if not args.no_walkspeed:
            try:
                repair_walkspeed(h, base)
            except Exception as exc:
                print("WalkSpeed repair skipped:", exc)

        if args.no_wait_world:
            print("Patch applied. Enter the world to verify the player chain.")
            return 0

        print("Patch applied. Waiting for world context...")
        ctx = wait_context(h, base, args.world_timeout)
        for name, _ in CTX_FIELDS:
            print("%-12s = 0x%X" % (name, ctx.get(name) or 0))
        if ctx.get("world") and ctx.get("level") and ctx.get("pc") and ctx.get("pawn"):
            if not args.no_killaura:
                try:
                    repair_killaura(h, base)
                except Exception as exc:
                    print("KillAura repair skipped:", exc)
            print("OK: player chain is live.")
            return 0
        print("World context did not become ready in time.")
        print("Enter the world and run this script again with --no-wait-world if needed.")
        return 6
    finally:
        k32.CloseHandle(h)


if __name__ == "__main__":
    raise SystemExit(main())

