import io
import json
import unittest
from typing import Any

from ..PackReaders import (
    CurrentExtractorReader,
    CurrentPackReader,
    ExtractorReaderV1,
    PackReaderV2,
    UnsupportedExtractionVersionError,
    UnsupportedPackFormatError,
    create_extractor_reader,
    create_pack_reader,
)


class TestPackReaders(unittest.TestCase):
    def setUp(self) -> None:
        self.files = {
            "header.json": {"formatVersion": "2.0.0"},
            "Extractor/extractorInfo.json": {"extraction_version": 1},
            "sciencePacks.json": ["automation-science-pack"],
            "worldSettings.json": {},
            "Extractor/items.json": {"iron-plate": 100},
            "Extractor/techs.json": {"automation": {"unlocks": ["automation-science-pack"]}},
        }

    def open_file(self, path: str) -> io.StringIO:
        if path not in self.files:
            raise FileNotFoundError(path)
        return io.StringIO(json.dumps(self.files[path]))

    def test_creates_supported_readers(self) -> None:
        pack_reader = create_pack_reader(self.open_file)
        extractor_reader = create_extractor_reader(pack_reader)

        self.assertIsInstance(pack_reader, PackReaderV2)
        self.assertIsInstance(extractor_reader, ExtractorReaderV1)
        self.assertIsInstance(pack_reader, CurrentPackReader)
        self.assertIsInstance(extractor_reader, CurrentExtractorReader)
        self.assertEqual(pack_reader.read_science_packs(), ["automation-science-pack"])
        self.assertEqual(extractor_reader.read_items(), {"iron-plate": 100})
        self.assertEqual(
            extractor_reader.read_techs(),
            {"automation": {"unlocks": ["automation-science-pack"]}},
        )

    def test_older_reader_can_normalize_changed_data_and_inherit_other_reads(self) -> None:
        class LegacyPackReader(CurrentPackReader):
            def read_science_packs(self) -> list[str]:
                return self.read_json("sciencePack.json")

        class LegacyExtractorReader(CurrentExtractorReader):
            def read_techs(self) -> dict[str, Any]:
                legacy_techs = self.read_json("legacyTechs.json")
                return {
                    name: {"unlocks": data["recipes"]}
                    for name, data in legacy_techs.items()
                }

        self.files["Extractor/legacyTechs.json"] = {
            "automation": {"recipes": ["automation-science-pack"]},
        }
        self.files["sciencePack.json"] = ["automation-science-pack"]
        pack_reader = LegacyPackReader(self.open_file)
        reader = LegacyExtractorReader(pack_reader)

        self.assertEqual(pack_reader.read_science_packs(), ["automation-science-pack"])
        self.assertEqual(pack_reader.read_world_settings(), {})
        self.assertEqual(
            reader.read_techs(),
            {"automation": {"unlocks": ["automation-science-pack"]}},
        )
        self.assertEqual(reader.read_items(), {"iron-plate": 100})

    def test_rejects_unsupported_pack_format(self) -> None:
        self.files["header.json"]["formatVersion"] = "1.0.0"

        with self.assertRaises(UnsupportedPackFormatError):
            create_pack_reader(self.open_file)

    def test_rejects_missing_pack_format(self) -> None:
        self.files["header.json"] = {}

        with self.assertRaises(UnsupportedPackFormatError):
            create_pack_reader(self.open_file)

    def test_rejects_unsupported_extraction_version(self) -> None:
        self.files["Extractor/extractorInfo.json"]["extraction_version"] = 2
        pack_reader = create_pack_reader(self.open_file)

        with self.assertRaises(UnsupportedExtractionVersionError):
            create_extractor_reader(pack_reader)

    def test_rejects_missing_extraction_version(self) -> None:
        del self.files["Extractor/extractorInfo.json"]
        pack_reader = create_pack_reader(self.open_file)

        with self.assertRaises(UnsupportedExtractionVersionError):
            create_extractor_reader(pack_reader)
