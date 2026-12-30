"""Bounded, read-only GGUF v3 tensor-directory inspection (no inference dependency)."""
from __future__ import annotations

import struct
from pathlib import Path

MAX_HEADER = 64 * 1024**2
MAX_ENTRIES = 100_000
MAX_STRING = 4 * 1024**2
MAX_ARRAY = 1_000_000
FIXED_SIZES = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
# GGUF stores dimensions in GGML order, the reverse of the PyTorch weights.
VACE_PATCH_SHAPES = {
    "patch_embedding.weight": (2, 2, 1, 16, 1536),
    "vace_patch_embedding.weight": (2, 2, 1, 96, 1536),
}


class GGUFMetadataError(ValueError):
    """An unsupported or incomplete local checkpoint header."""


def tensor_directory(path: Path) -> dict[str, tuple[int, ...]]:
    """Read only metadata and tensor names/dimensions, never tensor data."""
    with path.open("rb") as stream:
        limit = min(path.stat().st_size, MAX_HEADER)

        def read(n: int) -> bytes:
            if n < 0 or stream.tell() + n > limit:
                raise GGUFMetadataError("GGUF header is truncated or exceeds the metadata limit.")
            data = stream.read(n)
            if len(data) != n:
                raise GGUFMetadataError("GGUF header is truncated.")
            return data

        def skip(n: int):
            if n < 0 or stream.tell() + n > limit:
                raise GGUFMetadataError("GGUF metadata extends beyond the header limit.")
            stream.seek(n, 1)

        def u32() -> int:
            return struct.unpack("<I", read(4))[0]

        def u64() -> int:
            return struct.unpack("<Q", read(8))[0]

        def string(decode: bool = False):
            n = u64()
            if n > MAX_STRING:
                raise GGUFMetadataError("GGUF metadata contains an oversized string.")
            if decode:
                try:
                    return read(n).decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise GGUFMetadataError("Invalid GGUF tensor name.") from exc
            skip(n)
            return None

        def skip_value(kind: int):
            if kind in FIXED_SIZES:
                skip(FIXED_SIZES[kind])
            elif kind == 8:  # string
                string()
            elif kind == 9:  # array
                element_type, count = u32(), u64()
                if count > MAX_ARRAY:
                    raise GGUFMetadataError("GGUF metadata array exceeds the inspection limit.")
                if element_type in FIXED_SIZES:
                    skip(count * FIXED_SIZES[element_type])
                elif element_type == 8:
                    for _ in range(count):
                        string()
                else:
                    raise GGUFMetadataError("Unsupported GGUF metadata array type.")
            else:
                raise GGUFMetadataError("Unsupported GGUF metadata value type.")

        if read(4) != b"GGUF" or u32() != 3:
            raise GGUFMetadataError("Expected a little-endian GGUF v3 checkpoint.")
        tensor_count, kv_count = u64(), u64()
        if not 0 < tensor_count <= MAX_ENTRIES or kv_count > MAX_ENTRIES:
            raise GGUFMetadataError("Invalid or oversized GGUF metadata directory.")
        for _ in range(kv_count):
            string()
            skip_value(u32())
        tensors = {}
        for _ in range(tensor_count):
            name = string(decode=True)
            n_dims = u32()
            if not 1 <= n_dims <= 8:
                raise GGUFMetadataError("Invalid GGUF tensor dimensions.")
            dims = tuple(u64() for _ in range(n_dims))
            if any(d <= 0 for d in dims) or not name or name in tensors:
                raise GGUFMetadataError("Invalid or duplicate GGUF tensor metadata.")
            u32()  # quantized data type
            u64()  # offset relative to aligned tensor data
            tensors[name] = dims
        return tensors


def verify_vace_patch_tensors(path: Path) -> None:
    """Reject missing/flattened patch kernels that break sd-cli's VACE loader."""
    tensors = tensor_directory(path)
    for suffix, shape in VACE_PATCH_SHAPES.items():
        # Require the entire final path segments, not a substring match:
        # vace_patch_embedding.weight cannot satisfy patch_embedding.weight.
        matches = [(name, dims) for name, dims in tensors.items() if ".".join(name.split(".")[-2:]) == suffix]
        if len(matches) != 1:
            raise GGUFMetadataError(
                f"VACE checkpoint is missing the unique required {suffix} tensor. "
                "Update AnimeForge and run the CPU neural model installer."
            )
        if matches[0][1] != shape:
            raise GGUFMetadataError(
                f"VACE checkpoint tensor {suffix} has shape {matches[0][1]}, expected {shape}. "
                "Use the compatible checkpoint listed in the setup guide."
            )
