from BaseClasses import Item, Location, Region, Tutorial
from Options import PerGameCommonOptions
from rule_builder.cached_world import CachedRuleBuilderWorld
from rule_builder.rules import CanReachLocation, Has
from worlds.AutoWorld import WebWorld

from .items import ITEM_CLASSIFICATIONS, ITEM_NAME_TO_ID
from .locations import DEVELOPMENT_POINT_REQUIREMENTS, DEVELOPMENT_RULE_DATA, LOCATION_NAME_TO_ID


class CitiesSkylines2WebWorld(WebWorld):
    game = "Cities: Skylines II"
    theme = "ocean"
    tutorials = [Tutorial(
        "Multiworld Setup Guide",
        "A guide to connecting the Cities: Skylines II mod to an Archipelago multiworld.",
        "English",
        "setup_en.md",
        "setup/en",
        ["Ozoku"],
    )]


class CitiesSkylines2Item(Item):
    game = "Cities: Skylines II"


class CitiesSkylines2Location(Location):
    game = "Cities: Skylines II"


class CitiesSkylines2World(CachedRuleBuilderWorld):
    """Grow a city and spend received development points to open progression checks."""

    game = "Cities: Skylines II"
    web = CitiesSkylines2WebWorld()
    options_dataclass = PerGameCommonOptions

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = LOCATION_NAME_TO_ID

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        city = Region("City", self.player, self.multiworld)
        city.add_locations(LOCATION_NAME_TO_ID, CitiesSkylines2Location)
        self.multiworld.regions += [menu, city]
        self.create_entrance(menu, city, name="Start a City")

    def create_items(self) -> None:
        self.multiworld.itempool += [
            self.create_item("Development Point") for _ in LOCATION_NAME_TO_ID
        ]

    def create_item(self, name: str) -> CitiesSkylines2Item:
        return CitiesSkylines2Item(name, ITEM_CLASSIFICATIONS[name], ITEM_NAME_TO_ID[name], self.player)

    def get_filler_item_name(self) -> str:
        return "Development Point"

    def set_rules(self) -> None:
        for location_name, required_points in DEVELOPMENT_POINT_REQUIREMENTS.items():
            rule = Has("Development Point", count=required_points)
            _, milestone_gate, prerequisites = DEVELOPMENT_RULE_DATA[location_name]
            if milestone_gate:
                rule &= CanReachLocation(milestone_gate)
            for prerequisite in prerequisites:
                rule &= CanReachLocation(prerequisite)
            self.set_rule(self.get_location(location_name), rule)

        self.set_completion_rule(Has("Development Point", count=len(LOCATION_NAME_TO_ID)))

    def fill_slot_data(self) -> dict[str, object]:
        return {"data_version": 3}
