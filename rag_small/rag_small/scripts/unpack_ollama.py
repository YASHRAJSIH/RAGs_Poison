#!/usr/bin/env python3
"""Read Ollama's .tar.zst release from stdin, keep only the CPU parts.

  curl -L https://ollama.com/download/ollama-linux-amd64.tar.zst | python scripts/unpack_ollama.py tools/ollama
"""
import sys
import tarfile

import zstandard

SKIP = ("cuda", "rocm", "vulkan", "jetpack", "mlx")   # GPU libraries, not needed here

dest = sys.argv[1]
stream = zstandard.ZstdDecompressor().stream_reader(sys.stdin.buffer)
with tarfile.open(fileobj=stream, mode="r|") as tar:
    for member in tar:
        if not any(s in member.name for s in SKIP):
            tar.extract(member, dest, filter="data")
print(f"Ollama unpacked to {dest}")
