import json
from abc import ABC
from typing import Any, Callable, TextIO


OpenFile = Callable[[str], TextIO]
JsonObject = dict[str, Any]


def _read_json(open_file: OpenFile, relative_path: str) -> Any:
    with open_file(relative_path) as file:
        return json.load(file)


class UnsupportedPackFormatError(ValueError):
    pass


class UnsupportedExtractionVersionError(ValueError):
    pass


class PackReader(ABC):
    def __init__(self, open_file: OpenFile):
        self._open_file = open_file

    def read_json(self, relative_path: str) -> Any:
        return _read_json(self._open_file, relative_path)


class CurrentPackReader(PackReader):
    """Reads FacPack data into the current canonical structures."""

    def read_world_settings(self) -> JsonObject:
        return self.read_json("worldSettings.json")

    def read_starting_items(self) -> JsonObject:
        try:
            return self.read_json("startingItems.json")
        except FileNotFoundError:
            return {}

    def read_science_packs(self) -> list[str]:
        return self.read_json("sciencePacks.json")

    def read_progressive(self) -> JsonObject:
        try:
            return self.read_json("progressive.json")
        except FileNotFoundError:
            return {}

    def read_techs_override(self) -> JsonObject:
        try:
            return self.read_json("techsOverride.json")
        except FileNotFoundError:
            return {}

    def read_default_options(self) -> JsonObject:
        try:
            return self.read_json("defaultOptions.json")
        except FileNotFoundError:
            return {"additional_logic": {}}

    def read_custom_recipes(self) -> JsonObject:
        return self.read_json("customRecipes.json")

    def read_recipe_engine_settings(self) -> JsonObject:
        return self.read_json("recipeEngineSettings.json")


class PackReaderV2(CurrentPackReader):
    format_version = "2.0.0"


def create_pack_reader(open_file: OpenFile) -> CurrentPackReader:
    header = _read_json(open_file, "header.json")
    if not isinstance(header, dict):
        raise UnsupportedPackFormatError("FacPack header must be a JSON object")

    format_version = header.get("formatVersion")
    supported_readers: dict[str, type[CurrentPackReader]] = {
        PackReaderV2.format_version: PackReaderV2,
    }

    if type(format_version) is not str:
        raise UnsupportedPackFormatError(
            f"Unsupported FacPack formatVersion type {type(format_version)}; "
            f"FacPack formatVersion repr {format_version!r}; "
            f"supported versions: {', '.join(supported_readers)}"
        )
    format_version: str

    reader_type = supported_readers.get(format_version)
    if reader_type is not None:
        return reader_type(open_file)
    raise UnsupportedPackFormatError(
        f"Unsupported FacPack formatVersion {format_version!r}; "
        f"supported versions: {', '.join(supported_readers)}"
    )


class ExtractorReader(ABC):
    directory = "Extractor"

    def __init__(self, pack_reader: PackReader):
        self._pack_reader = pack_reader

    def read_json(self, relative_path: str) -> Any:
        return self._pack_reader.read_json(f"{self.directory}/{relative_path}")


class CurrentExtractorReader(ExtractorReader):
    """Reads extracted data into the current canonical structures."""

    def read_techs(self) -> JsonObject:
        return self.read_json("techs.json")

    def read_fluids(self) -> list[str]:
        return self.read_json("fluids.json")

    def read_items(self) -> dict[str, int]:
        return self.read_json("items.json")

    def read_machines(self) -> JsonObject:
        return self.read_json("machines.json")

    def read_resources(self) -> JsonObject:
        return self.read_json("resources.json")

    def read_recipes(self) -> JsonObject:
        return self.read_json("recipes.json")

    def read_generators(self) -> JsonObject:
        return self.read_json("generators.json")

    def read_special_tiles(self) -> JsonObject:
        return self.read_json("specialTiles.json")

    def read_mod_settings(self) -> JsonObject:
        return self.read_json("modSettings.json")

    def read_entity_to_item(self) -> dict[str, str]:
        return self.read_json("entityToItem.json")

    def read_autoplace(self) -> JsonObject:
        return self.read_json("autoplace.json")


class ExtractorReaderV1(CurrentExtractorReader):
    extraction_version = 1


def create_extractor_reader(pack_reader: PackReader) -> CurrentExtractorReader:
    try:
        metadata = pack_reader.read_json("Extractor/extractorInfo.json")
    except FileNotFoundError as e:
        raise UnsupportedExtractionVersionError(
            "Missing Extractor/extractorInfo.json; extraction_version is required"
        ) from e

    if not isinstance(metadata, dict):
        raise UnsupportedExtractionVersionError("Extractor metadata must be a JSON object")

    extraction_version = metadata.get("extraction_version")
    supported_readers: dict[int, type[CurrentExtractorReader]] = {
        ExtractorReaderV1.extraction_version: ExtractorReaderV1,
    }
    if type(extraction_version) is not int:
        raise UnsupportedExtractionVersionError(
            f"Unsupported extraction_version type {type(extraction_version)}; "
            f"Unsupported extraction_version {extraction_version!r}; "
            f"supported versions: {', '.join(map(str, supported_readers))}"
        )
    extraction_version: int

    reader_type = supported_readers.get(extraction_version)
    if reader_type is not None:
        return reader_type(pack_reader)
    raise UnsupportedExtractionVersionError(
        f"Unsupported extraction_version {extraction_version!r}; "
        f"supported versions: {', '.join(map(str, supported_readers))}"
    )
