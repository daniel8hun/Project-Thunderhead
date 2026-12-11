"""Patch our code inside a PyInstaller one-file EXE without rebuilding it (NDX Map Writer / Project Thunderhead).

The EXE = Windows launcher + an archive (CArchive) holding Python, Tk, the DLLs and our compiled code. This swaps
only our code: the main script (map_writer) and/or modules inside PYZ.pyz. Everything else is copied byte for byte.
Must run on the same Python minor version the EXE was built with (the beta: 3.14).

    python patch_exe.py in.exe out.exe [--script map_writer=path\\map_writer.py] [--module name=path\\name.py ...]
With no --script/--module the output must be byte-identical to the input (self-check of the format).
"""
import importlib.util, marshal, struct, sys, zlib

COOKIE_MAGIC = b"MEI\014\013\012\013\016"
COOKIE_FMT, ENTRY_FMT = "!8sIIII64s", "!IIIIBc"
COOKIE_LEN, ENTRY_LEN = struct.calcsize(COOKIE_FMT), struct.calcsize(ENTRY_FMT)


def read_carchive(exe):
    pos = exe.rfind(COOKIE_MAGIC)
    magic, length, toc_off, toc_len, pyvers, pylib = struct.unpack(COOKIE_FMT, exe[pos:pos + COOKIE_LEN])
    start = pos + COOKIE_LEN - length
    arc = exe[start:pos + COOKIE_LEN]
    entries, p = [], toc_off
    while p < toc_off + toc_len:
        elen, off, clen, ulen, cflag, tc = struct.unpack(ENTRY_FMT, arc[p:p + ENTRY_LEN])
        name = arc[p + ENTRY_LEN:p + elen].rstrip(b"\0").decode("utf-8")
        entries.append([name, tc.decode(), cflag, ulen, arc[off:off + clen]])
        p += elen
    return start, pyvers, pylib, entries, exe[pos + COOKIE_LEN:]


def write_carchive(entries, pyvers, pylib):
    out, toc = bytearray(), bytearray()
    for name, tc, cflag, ulen, blob in entries:
        nm = name.encode("utf-8")
        nlen = len(nm) + 1
        if (ENTRY_LEN + nlen) % 16:
            nlen += 16 - (ENTRY_LEN + nlen) % 16
        toc += struct.pack(ENTRY_FMT + "%ds" % nlen, ENTRY_LEN + nlen, len(out), len(blob), ulen, cflag, tc.encode(), nm)
        out += blob
    toc_off = len(out)
    out += toc
    out += struct.pack(COOKIE_FMT, COOKIE_MAGIC, toc_off + len(toc) + COOKIE_LEN, toc_off, len(toc), pyvers, pylib)
    return bytes(out)


def code_for(name, path, filename):
    with open(path, "rb") as f:
        return marshal.dumps(compile(f.read(), filename, "exec", dont_inherit=True, optimize=0))


def patch_pyz(pyz, modules):
    assert pyz[:4] == b"PYZ\0" and pyz[4:8] == importlib.util.MAGIC_NUMBER, "PYZ was built with another Python version"
    toc_off = struct.unpack("!i", pyz[8:12])[0]
    toc = marshal.loads(pyz[toc_off:])
    out, new_toc, done = bytearray(pyz[:17]), [], set()
    for name, (tc, pos, ln) in toc:
        blob = pyz[pos:pos + ln]
        if name in modules:
            fn = name.replace(".", "\\") + ("\\__init__.py" if tc == 1 else ".py")
            blob = zlib.compress(code_for(name, modules[name], fn), 6)
            done.add(name)
        new_toc.append((name, (tc, len(out), len(blob))))
        out += blob
    missing = set(modules) - done
    assert not missing, "not in PYZ: %s" % ", ".join(sorted(missing))
    toc_off = len(out)
    out += marshal.dumps(new_toc)
    out[8:12] = struct.pack("!i", toc_off)
    return bytes(out)


def main(argv):
    src, dst, scripts, modules, i = argv[0], argv[1], {}, {}, 2
    while i < len(argv):
        k, v = argv[i + 1].split("=", 1)
        (scripts if argv[i] == "--script" else modules)[k] = v
        i += 2
    exe = open(src, "rb").read()
    start, pyvers, pylib, entries, tail = read_carchive(exe)
    assert pyvers == sys.version_info[0] * 100 + sys.version_info[1], "EXE is Python %d, this is %d.%d" % (
        pyvers, *sys.version_info[:2])
    for e in entries:
        name, tc, cflag = e[0], e[1], e[2]
        if tc == "s" and name in scripts:
            data = code_for(name, scripts.pop(name), name + ".py")
        elif tc == "z" and modules:
            data = patch_pyz(zlib.decompress(e[4]) if cflag else e[4], modules)
            modules = {}
        else:
            continue
        e[3], e[4] = len(data), zlib.compress(data, 9) if cflag else data
        print("patched", name)
    assert not scripts, "no such script: %s" % ", ".join(scripts)
    open(dst, "wb").write(exe[:start] + write_carchive(entries, pyvers, pylib) + tail)


if __name__ == "__main__":
    main(sys.argv[1:])
