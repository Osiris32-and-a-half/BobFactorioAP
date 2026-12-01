import unittest
from pathlib import Path

import jinja2

from ..FactorioUtils import lua_string
from ..Mod import base_info, sanitize_mod_name_component


class TestLuaStringSanitization(unittest.TestCase):
    def test_lua_string_escapes_special_characters(self) -> None:
        value = 'quote " slash \\ newline\nreturn\r tab\t nul\0'

        self.assertEqual(
            lua_string(value),
            '"quote \\" slash \\\\ newline\\nreturn\\r tab\\t nul\\000"',
        )

    def test_lua_string_is_available_to_template_macros(self) -> None:
        environment = jinja2.Environment(
            loader=jinja2.PackageLoader("worlds.factorio_modpacks", "data/mod_template"),
        )
        environment.filters["lua_string"] = lua_string
        environment.globals["lua_string"] = lua_string
        template = environment.from_string(
            '{% import "macros.lua.jinja2" as macros %}'
            "{{ macros.variable_to_lua(value) }}"
        )

        rendered = template.render(value={"a\"b": "c\\d\n"})

        self.assertIn('["a\\"b"]', rendered)
        self.assertIn('"c\\\\d\\n"', rendered)


class TestModPathSanitization(unittest.TestCase):
    def test_mod_name_component_removes_unsafe_characters(self) -> None:
        value = 'Bad<>:"/\\|?* Name.'

        sanitized = sanitize_mod_name_component(value)

        self.assertNotIn("<", sanitized)
        self.assertNotIn(">", sanitized)
        self.assertNotIn(":", sanitized)
        self.assertNotIn("/", sanitized)
        self.assertNotIn("\\", sanitized)
        self.assertNotIn("|", sanitized)
        self.assertNotIn("?", sanitized)
        self.assertNotIn("*", sanitized)
        self.assertFalse(sanitized.startswith("."))
        self.assertFalse(sanitized.endswith("."))

    def test_mod_name_component_has_fallback(self) -> None:
        self.assertEqual(sanitize_mod_name_component("", "seed"), "seed")


class TestFactorio21Compatibility(unittest.TestCase):
    def test_mod_metadata_requires_factorio_21(self) -> None:
        self.assertEqual(base_info["factorio_version"], "2.1")
        self.assertIn("base >= 2.1.26", base_info["dependencies"])
        self.assertIn("? quality >= 2.1.26", base_info["dependencies"])

    def test_custom_recipe_template_uses_factorio_categories(self) -> None:
        environment = jinja2.Environment(
            loader=jinja2.PackageLoader("worlds.factorio_modpacks", "data/mod_template"),
        )
        environment.filters["lua_string"] = lua_string
        environment.globals["lua_string"] = lua_string
        template = environment.get_template("Archipelago/custom_recipes.lua.jinja2")

        rendered = template.render(custom_recipes={
            "test-recipe": {
                "categories": ["a", "b"],
                "energy": 1,
                "ingredients_export": '{{"iron-plate", 1}}',
                "products_export": '{{"test-item", 1}}',
                "productivity": True,
            },
        })

        self.assertIn('recipe.categories =', rendered)
        self.assertIn('"a"', rendered)
        self.assertIn('"b"', rendered)

    def test_runtime_entity_mining_uses_minable_flag(self) -> None:
        mod_directory = Path(__file__).parents[1] / "data" / "mod"
        miscellaneous_lua = (mod_directory / "scripts" / "miscellaneous.lua").read_text()

        self.assertIn("new_entity.minable_flag = false", miscellaneous_lua)
        self.assertNotIn("new_entity.minable = false", miscellaneous_lua)

    def test_rocket_silo_uses_current_fluid_box_fields(self) -> None:
        mod_directory = Path(__file__).parents[1] / "data" / "mod"
        final_fixes_lua = (mod_directory / "data-final-fixes.lua").read_text()

        self.assertNotIn("assembler2pipepictures()", final_fixes_lua)
        self.assertNotIn("pipecoverspictures()", final_fixes_lua)
        self.assertNotIn("base_area =", final_fixes_lua)
        self.assertNotIn("base_level =", final_fixes_lua)
