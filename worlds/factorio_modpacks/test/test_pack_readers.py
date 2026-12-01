import io
import json
import unittest
from types import SimpleNamespace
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
from ..GameItemManager import (
    CategoryNode,
    FactorioRecipeComponent,
    GameItemManager,
    MultiCategoryNode,
    RecipeNode,
    get_recipe_categories,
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

    def test_missing_default_options_returns_empty_defaults(self) -> None:
        pack_reader = create_pack_reader(self.open_file)

        self.assertEqual(pack_reader.read_default_options(), {"default": {}})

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


class TestRecipeCategories(unittest.TestCase):
    def setUp(self) -> None:
        modpack = SimpleNamespace(packName="test")
        self.manager = GameItemManager(modpack)
        self.category_a = self.manager.recipe_engine.add_node(CategoryNode("category_a"))
        self.category_b = self.manager.recipe_engine.add_node(CategoryNode("category_b"))

    def test_recipe_categories_are_sorted_and_deduplicated(self) -> None:
        categories = get_recipe_categories(
            "test-recipe",
            {"categories": ["b", "a", "b"]},
        )

        self.assertEqual(categories, ("a", "b"))

    def test_missing_empty_and_invalid_categories_are_rejected(self) -> None:
        invalid_values = (
            {},
            {"category": "a"},
            {"categories": []},
            {"categories": "a"},
            {"categories": ["a", 1]},
            {"categories": [""]},
        )

        for recipe_data in invalid_values:
            with self.subTest(recipe_data=recipe_data):
                with self.assertRaises(ValueError):
                    get_recipe_categories("test-recipe", recipe_data)

    def test_category_alternative_nodes_are_reused(self) -> None:
        first = self.manager.get_or_create_multi_category_node(("a", "b"))
        second = self.manager.get_or_create_multi_category_node(("b", "a"))

        self.assertIs(first, second)
        self.assertIsInstance(first, MultiCategoryNode)
        self.assertIn(self.category_a, first.required)
        self.assertIn(self.category_b, first.required)

    def test_single_category_uses_existing_category_node(self) -> None:
        node_count = len(self.manager.recipe_engine.nodes)

        category = self.manager.get_or_create_multi_category_node(("a",))

        self.assertIs(category, self.category_a)
        self.assertEqual(len(self.manager.recipe_engine.nodes), node_count)

    def test_recipe_is_valid_when_any_category_is_available(self) -> None:
        alternative = self.manager.get_or_create_multi_category_node(("a", "b"))

        self.assertTrue(alternative.valid_with({self.category_b}))
        self.assertFalse(alternative.valid_with(set()))

    def test_recipe_component_exports_all_categories(self) -> None:
        alternative = self.manager.get_or_create_multi_category_node(("a", "b"))
        recipe = self.manager.recipe_engine.add_node(RecipeNode("recipe_test"))
        recipe.cost = 1
        recipe.add_required(alternative, 0)
        component = recipe.get_component(FactorioRecipeComponent)

        self.assertEqual(component.categories, ("a", "b"))

    def test_recipe_time_adjustability_excludes_special_categories(self) -> None:
        for categories in (("basic-solid",), ("basic-fluid",), ("water",), ("crafting", "water")):
            with self.subTest(categories=categories):
                for category in categories:
                    category_name = f"category_{category}"
                    if category_name not in self.manager.recipe_engine.nodes:
                        self.manager.recipe_engine.add_node(CategoryNode(category_name))
                recipe = self.manager.recipe_engine.add_node(RecipeNode(f"recipe_{'_'.join(categories)}"))
                recipe.add_required(self.manager.get_or_create_multi_category_node(categories), 0)

                self.assertFalse(recipe.get_component(FactorioRecipeComponent).time_adjustable)

        if "category_crafting" not in self.manager.recipe_engine.nodes:
            regular_category = self.manager.recipe_engine.add_node(CategoryNode("category_crafting"))
        else:
            regular_category = self.manager.get_single_category_node("crafting")
        regular_recipe = self.manager.recipe_engine.add_node(RecipeNode("recipe_regular"))
        regular_recipe.add_required(regular_category, 0)
        self.assertTrue(regular_recipe.get_component(FactorioRecipeComponent).time_adjustable)
