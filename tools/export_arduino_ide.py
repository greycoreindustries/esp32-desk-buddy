#!/usr/bin/env python3
"""Flatten the PlatformIO project into an Arduino IDE sketch folder.

Writes:
  arduino/DeskBuddy/   - sketch you can open in Arduino IDE 2.x
  /workspace/DeskBuddy-arduino.zip  (optional, --zip)

Never copies secrets.h into the zip (or the sketch folder).
"""
from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
INCLUDE = ROOT / "include"
BUNDLE = ROOT / "data" / "cert" / "x509_crt_bundle.bin"
SKETCH_DIR = ROOT / "arduino" / "DeskBuddy"
DEFAULT_ZIP = Path("/workspace/DeskBuddy-arduino.zip")
DOC_SRC = Path(__file__).resolve().parent / "ARDUINO_IDE.md"

# Files that live in include/ or src/ and should be flattened into the sketch.
COPY_NAMES = [
    "config.h",
    "display.h",
    "secrets.example.h",
    "audio.h",
    "audio.cpp",
    "stream_util.h",
    "anim.h",
    "face.h",
    "face.cpp",
    "net.h",
    "net.cpp",
]


def generate_cert_bundle(dest: Path) -> int:
    data = BUNDLE.read_bytes()
    n = len(data)
    num_certs = int.from_bytes(data[:2], "big")
    (dest / "cert_bundle.h").write_text(
        "// Auto-generated from data/cert/x509_crt_bundle.bin\n"
        "// by tools/export_arduino_ide.py. Do not edit by hand.\n"
        "// ESP-IDF / Arduino-ESP32 2.0.x x509 certificate bundle (Mozilla roots)\n"
        "// covering api2.cursor.sh, ntfy.sh, api.groq.com, api.openai.com, and others.\n"
        "// Used with WiFiClientSecure::setCACertBundle() so HTTPS is verified.\n"
        "#pragma once\n"
        "#include <stdint.h>\n"
        "\n"
        "extern const uint8_t rootca_crt_bundle_start[];\n"
        "extern const unsigned int rootca_crt_bundle_len;\n"
    )
    lines = [
        "// Auto-generated from data/cert/x509_crt_bundle.bin",
        "// by tools/export_arduino_ide.py. Do not edit by hand.",
        f"// {n} bytes, {num_certs} root certificates.",
        '#include "cert_bundle.h"',
        "",
        f"const unsigned int rootca_crt_bundle_len = {n};",
        "",
        "const uint8_t rootca_crt_bundle_start[] = {",
    ]
    for i in range(0, n, 16):
        chunk = data[i : i + 16]
        body = ", ".join(f"0x{b:02x}" for b in chunk)
        if i + 16 < n:
            lines.append(f"  {body},")
        else:
            lines.append(f"  {body}")
    lines.append("};")
    lines.append("")
    (dest / "cert_bundle.cpp").write_text("\n".join(lines) + "\n")
    return n


def patch_config_h(text: str) -> str:
    needle = "#pragma once\n"
    if needle not in text:
        raise SystemExit("config.h missing #pragma once")
    extra = (
        "#pragma once\n"
        "\n"
        "// Set by tools/export_arduino_ide.py so net.cpp uses the generated\n"
        "// cert_bundle C array instead of PlatformIO's embed_files symbol.\n"
        "#ifndef DESKBUDDY_ARDUINO_IDE\n"
        "#define DESKBUDDY_ARDUINO_IDE 1\n"
        "#endif\n"
    )
    return text.replace(needle, extra, 1)


def export_sketch() -> Path:
    if not BUNDLE.is_file():
        raise SystemExit(f"missing cert bundle: {BUNDLE}")
    if SKETCH_DIR.exists():
        # Keep a user's secrets.h if they already filled one in, but never
        # leave stale sources around.
        saved_secrets = SKETCH_DIR / "secrets.h"
        secrets_backup = None
        if saved_secrets.is_file():
            secrets_backup = saved_secrets.read_bytes()
        shutil.rmtree(SKETCH_DIR)
        SKETCH_DIR.mkdir(parents=True)
        if secrets_backup is not None:
            (SKETCH_DIR / "secrets.h").write_bytes(secrets_backup)
    else:
        SKETCH_DIR.mkdir(parents=True)

    # Flatten headers and sources. main.cpp becomes DeskBuddy.ino.
    for name in COPY_NAMES:
        src = INCLUDE / name if (INCLUDE / name).is_file() else SRC / name
        if not src.is_file():
            raise SystemExit(f"missing source: {name}")
        text = src.read_text()
        if name == "config.h":
            text = patch_config_h(text)
        (SKETCH_DIR / name).write_text(text)

    ino = (SRC / "main.cpp").read_text()
    (SKETCH_DIR / "DeskBuddy.ino").write_text(ino)

    n = generate_cert_bundle(SKETCH_DIR)

    if not DOC_SRC.is_file():
        raise SystemExit(f"missing {DOC_SRC}")
    shutil.copyfile(DOC_SRC, SKETCH_DIR / "ARDUINO_IDE.md")

    # Never leave a secrets.h we just created; only a pre-existing user copy.
    print(f"Wrote {SKETCH_DIR} (cert bundle {n} bytes)")
    return SKETCH_DIR


def zip_sketch(dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SKETCH_DIR.rglob("*")):
            if not path.is_file():
                continue
            if path.name == "secrets.h":
                continue
            if path.name.startswith("."):
                continue
            arc = Path("DeskBuddy") / path.relative_to(SKETCH_DIR)
            zf.write(path, arc.as_posix())
    print(f"Wrote {dest} ({dest.stat().st_size} bytes)")
    return dest


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zip", nargs="?", const=str(DEFAULT_ZIP), default=None,
                    help=f"also write a zip (default path {DEFAULT_ZIP})")
    args = ap.parse_args()
    export_sketch()
    if args.zip:
        zip_sketch(Path(args.zip))


if __name__ == "__main__":
    main()
