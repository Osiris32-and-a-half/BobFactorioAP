import unittest

import jinja2

from ..FactorioUtils import lua_string
from ..Mod import sanitize_mod_name_component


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
