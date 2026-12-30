"""Synthetic GGUF header tests; no weights or inference needed."""
import struct
import tempfile
import unittest
from pathlib import Path

from modules.gguf_metadata import (
    GGUFMetadataError,
    VACE_PATCH_SHAPES,
    tensor_directory,
    verify_vace_patch_tensors,
)


def gguf_string(value):
    data = value.encode("utf-8")
    return struct.pack("<Q", len(data)) + data


def header(tensors):
    data = b"GGUF" + struct.pack("<IQQ", 3, len(tensors), 2)
    data += gguf_string("general.architecture") + struct.pack("<I", 8) + gguf_string("wan")
    data += gguf_string("test.array") + struct.pack("<IIQII", 9, 4, 2, 1, 2)
    for name, dims in tensors:
        data += gguf_string(name) + struct.pack("<I", len(dims))
        data += struct.pack("<" + "Q" * len(dims), *dims) + struct.pack("<IQ", 1, 0)
    return data


class GGUFMetadataTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "test.gguf"
        self.good = [
            ("model.diffusion_model." + name, dims)
            for name, dims in VACE_PATCH_SHAPES.items()
        ]

    def test_restored_tensors(self):
        self.path.write_bytes(header(self.good))
        self.assertEqual(tensor_directory(self.path), dict(self.good))
        verify_vace_patch_tensors(self.path)

    def test_missing_vace(self):
        self.path.write_bytes(header(self.good[:1]))
        with self.assertRaisesRegex(GGUFMetadataError, "vace_patch_embedding.weight"):
            verify_vace_patch_tensors(self.path)

    def test_missing_normal_patch(self):
        self.path.write_bytes(header(self.good[1:]))
        with self.assertRaisesRegex(GGUFMetadataError, "required patch_embedding.weight"):
            verify_vace_patch_tensors(self.path)

    def test_flattened_patch(self):
        self.path.write_bytes(header([self.good[0], (self.good[1][0], (384, 1536))]))
        with self.assertRaisesRegex(GGUFMetadataError, "has shape"):
            verify_vace_patch_tensors(self.path)

    def test_truncated(self):
        self.path.write_bytes(header(self.good)[:-4])
        with self.assertRaises(GGUFMetadataError):
            tensor_directory(self.path)

    def test_duplicate(self):
        self.path.write_bytes(header(self.good + self.good[:1]))
        with self.assertRaisesRegex(GGUFMetadataError, "duplicate"):
            tensor_directory(self.path)


if __name__ == "__main__":
    unittest.main()
