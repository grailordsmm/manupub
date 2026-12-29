"""Copy EPUBCheck so that it can read images inside a Windows AppContainer.

EPUBCheck copies each image to a temporary file. Java's File.createTempFile first
queries the root of the drive, which an AppContainer may not open, and EPUBCheck
then reports every image as corrupted (PKG-021). The copy creates that file with
java.nio instead, which skips the query. No check changes.
"""

import shutil
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

CHECKER = "com/adobe/epubcheck/bitmap/BitmapChecker.class"
HELPER = "bookhiiv/TempFile"
SOURCE = """package bookhiiv;

public final class TempFile {
    public static java.io.File createTempFile(String prefix, String suffix)
            throws java.io.IOException {
        return java.nio.file.Files.createTempFile(prefix, suffix).toFile();
    }
}
"""
# Bytes after the tag of each constant, from the class file format. Text varies.
SIZES = {3: 4, 4: 4, 5: 8, 6: 8, 7: 2, 8: 2, 9: 4, 10: 4, 11: 4, 12: 4}
SIZES |= {15: 3, 16: 2, 17: 4, 18: 4, 19: 2, 20: 2}


def redirect(data):
    """Point the call to File.createTempFile at the helper of the same shape."""
    count = struct.unpack_from(">H", data, 8)[0]
    pool = {}
    at, index = 10, 1
    while index < count:
        tag = data[at]
        size = 2 + struct.unpack_from(">H", data, at + 1)[0] if tag == 1 else SIZES[tag]
        pool[index] = tag, at + 1, data[at + 1 : at + 1 + size]
        at += 1 + size
        # Long and double constants take two places.
        index += 2 if tag in (5, 6) else 1

    def text(i):
        return pool[i][2][2:].decode()

    def pair(i):
        return struct.unpack(">HH", pool[i][2])

    calls = []
    for tag, place, raw in pool.values():
        if tag == 10:
            owner, signature = struct.unpack(">HH", raw)
            if (
                text(struct.unpack(">H", pool[owner][2])[0]),
                *map(text, pair(signature)),
            ) == (
                "java/io/File",
                "createTempFile",
                "(Ljava/lang/String;Ljava/lang/String;)Ljava/io/File;",
            ):
                calls.append(place)
    if len(calls) != 1:
        raise ValueError("Unexpected EPUBCheck image checker")
    name = HELPER.encode()
    added = struct.pack(">BH", 1, len(name)) + name + struct.pack(">BH", 7, count)
    out = bytearray(data[:at] + added + data[at:])
    struct.pack_into(">H", out, 8, count + 2)
    struct.pack_into(">H", out, calls[0], count + 1)
    return bytes(out)


def copy(jar, target):
    javac = shutil.which("javac")
    if not javac:
        raise FileNotFoundError("Put a JDK with javac on PATH")
    with TemporaryDirectory() as folder:
        source = Path(folder) / "TempFile.java"
        source.write_text(SOURCE, encoding="utf8")
        subprocess.run(
            [javac, "--release", "11", "-d", folder, str(source)], check=True
        )
        helper = (Path(folder) / (HELPER + ".class")).read_bytes()
    with ZipFile(jar) as old, ZipFile(target, "x", compression=ZIP_DEFLATED) as new:
        for item in old.infolist():
            data = old.read(item)
            new.writestr(item, redirect(data) if item.filename == CHECKER else data)
        new.writestr(HELPER + ".class", helper)
