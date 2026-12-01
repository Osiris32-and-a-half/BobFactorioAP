from test.bases import WorldTestBase

from .. import FactorioBobs


class FactorioModpacksTestBase(WorldTestBase):
    game = "Factorio Modpacks"
    world: FactorioBobs
    options = {
        "packname": "vanilla",
        "number_of_science_packs": 8,
        "tech_cost_mix": 100,
        "min_tech_cost": 1,
        "max_tech_cost": 5,
        "goal": "rocket",
        "silo": "vanilla",
        "satellite": "vanilla",
    }
