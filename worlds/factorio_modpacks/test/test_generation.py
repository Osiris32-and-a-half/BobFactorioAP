import tempfile
import unittest
import zipfile
from pathlib import Path

from .bases import FactorioModpacksTestBase


class TestVanillaGeneration(FactorioModpacksTestBase):
    def test_generated_world_has_consistent_counts(self) -> None:
        self.assertEqual(self.world.modpack.packName, "vanilla")
        self.assertEqual(self.world.location_count, self.world.item_count)
        self.assertGreater(len(self.multiworld.get_locations()), 1)
        self.assertGreater(len(self.multiworld.itempool), 0)

    def test_victory_is_reachable_in_all_state(self) -> None:
        state = self.multiworld.get_all_state()

        self.assertTrue(state.can_reach_location("Rocket Launch", self.player))

    def test_generated_mod_zip_contains_expected_files(self) -> None:
        with tempfile.TemporaryDirectory() as output_directory:
            self.world.generate_output(output_directory)
            mod_paths = list(Path(output_directory).glob("*.zip"))

            self.assertEqual(len(mod_paths), 1)
            with zipfile.ZipFile(mod_paths[0]) as mod_zip:
                names = mod_zip.namelist()
                required_suffixes = (
                    "/info.json",
                    "/Archipelago/settings-final-fixes.lua",
                    "/Archipelago/general.lua",
                    "/Archipelago/locations.lua",
                    "/Archipelago/custom_recipes.lua",
                    "/data.lua",
                    "/control.lua",
                )
                for suffix in required_suffixes:
                    self.assertTrue(
                        any(name.endswith(suffix) for name in names),
                        f"Missing {suffix} in generated mod",
                    )

                info_name = next(name for name in names if name.endswith("/info.json"))
                info = mod_zip.read(info_name).decode("utf-8")
                self.assertIn('"factorio_version": "2.1"', info)
                self.assertIn("base >= 2.1.26", info)


class TestBobsGeneration(FactorioModpacksTestBase):
    options = {
        **FactorioModpacksTestBase.options,
        "packname": "bob's",
    }

    def test_bobs_pack_loads_and_generates_valid_counts(self) -> None:
        self.assertEqual(self.world.modpack.packName, "bob's")
        self.assertEqual(self.world.location_count, self.world.item_count)
        self.assertGreater(len(self.world.modpack.ordered_science_packs), 1)


class TestSpawnSiloGeneration(FactorioModpacksTestBase):
    options = {
        **FactorioModpacksTestBase.options,
        "silo": "spawn",
    }

    def test_spawn_silo_generation_is_reachable(self) -> None:
        self.assertEqual(self.world.options.silo.value, 2)
        state = self.multiworld.get_all_state()

        self.assertTrue(state.can_reach_location("Rocket Launch", self.player))
