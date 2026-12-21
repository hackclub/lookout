#!/usr/bin/env python3
"""Fails if a Windows .exe still imports the VC++ Redistributable's DLLs.

Run by the "Verify the Windows CRT is static" steps in native-ci.yml and
release.yml. `lookout.exe` is its own installer (clients/native/src/installer/):
one file, nothing beside it, that must start on a Windows install with no
Visual C++ Redistributable. clients/native/.cargo/config.toml links the MSVC
CRT statically (+crt-static) so the binary imports no VCRUNTIME140*.dll —
a Lookout-Setup.exe that did died with "The code execution cannot proceed"
before drawing anything.

The gate catches what would bring the dependency back: a new C dependency
compiled with the default /MD, or the config file losing the flag. Parses the
PE import tables (and the delay-load one) with the stdlib only, because it runs
on the Windows runners, where dumpbin needs a Visual Studio path hunt and
pefile isn't installed.

Usage: verify-windows-exe.py <exe> [<exe> ...]
Exits non-zero on any vcruntime/msvcp/vcomp/vccorlib import.
"""

import re
import struct
import sys

# DLLs that only the Visual C++ Redistributable provides. Statically linking
# the CRT drops them all; the Universal CRT (api-ms-win-crt-*.dll) ships with
# Windows 10+ and stays dynamic.
REDIST_DLL = re.compile(
    r"(?i)^(vcruntime\d+(?:_\d+)?|msvcp\d+|vcomp\d+|vccorlib\d+|vccorsetd\d+|concrt\d+)\.dll$"
)


def u16(buf, off):
    return struct.unpack_from("<H", buf, off)[0]


def u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def cstring(buf, off):
    end = buf.index(b"\0", off)
    return buf[off:end].decode("ascii", "replace")


class Pe:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            self.data = f.read()
        data = self.data
        if data[:2] != b"MZ":
            sys.exit(f"{path}: not a PE file (no MZ header)")
        pe = u32(data, 0x3C)
        if data[pe : pe + 4] != b"PE\0\0":
            sys.exit(f"{path}: not a PE file (no PE signature)")
        self.machine = u16(data, pe + 4)
        num_sections = u16(data, pe + 6)
        size_optional = u16(data, pe + 20)
        opt = pe + 24
        magic = u16(data, opt)
        if magic == 0x10B:  # PE32
            dirs = opt + 96
        elif magic == 0x20B:  # PE32+
            dirs = opt + 112
        else:
            sys.exit(f"{path}: unknown optional header magic {magic:#x}")
        num_dirs = u32(data, dirs - 4)
        self.dirs = (dirs, num_dirs)
        self.sections = [
            (
                u32(data, opt + size_optional + i * 40 + 12),  # VirtualAddress
                u32(data, opt + size_optional + i * 40 + 8),  # VirtualSize
                u32(data, opt + size_optional + i * 40 + 20),  # PointerToRawData
                u32(data, opt + size_optional + i * 40 + 16),  # SizeOfRawData
            )
            for i in range(num_sections)
        ]

    def rva_to_offset(self, rva):
        for va, vsize, raw, rawsize in self.sections:
            if va <= rva < va + max(vsize, 1):
                if rva - va >= rawsize:
                    return None  # in the virtual part only (BSS-style)
                return raw + (rva - va)
        return None

    def dir_rva(self, index):
        dirs, num = self.dirs
        if index >= num:
            return 0
        return u32(self.data, dirs + index * 8)

    def names(self, table_rva, descriptor_size, name_rva_offset):
        """DLL names from a table of descriptors; 0 name RVA ends it."""
        names = []
        rva = table_rva
        while True:
            off = self.rva_to_offset(rva)
            if off is None:
                break
            name_rva = u32(self.data, off + name_rva_offset)
            if name_rva == 0:
                break
            name_off = self.rva_to_offset(name_rva)
            if name_off is None:
                sys.exit(f"{self.path}: import name {name_rva:#x} has no file offset")
            names.append(cstring(self.data, name_off))
            rva += descriptor_size
        return names

    def imports(self):
        imports = self.names(self.dir_rva(1), 20, 12)
        # Delay-loaded, too: a delay import still needs the DLL at first use.
        imports += self.names(self.dir_rva(13), 32, 4)
        return imports


def main(paths):
    failed = False
    for path in paths:
        imports = Pe(path).imports()
        bad = sorted(n for n in imports if REDIST_DLL.match(n))
        print(f"{path}: {len(imports)} imported DLL(s)")
        for name in sorted(imports):
            print(f"  {name}")
        if bad:
            print(
                f"{path}: imports {', '.join(bad)} from the Visual C++ "
                "Redistributable — link the CRT statically "
                "(clients/native/.cargo/config.toml, +crt-static)"
            )
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))