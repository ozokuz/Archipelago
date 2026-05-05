from test.bases import WorldTestBase
from BaseClasses import CollectionState
from unittest.mock import Mock

import pytest
from Options import PerGameCommonOptions
from worlds.AutoWorld import AutoWorldRegister
try:
    from worlds.tracker.TrackerCore import TrackerCore
except ModuleNotFoundError:
    pytest.skip("worlds.tracker is not available in this checkout", allow_module_level=True)

from ..Game import game_name
from ..hooks.Helpers import (
    GATHERING_MODE_NAMES,
    RACE_TYPE_TO_CATEGORY,
    TYPED_EVENT_REWARD_LOCATIONS,
    get_car_purchase_at,
    get_car_reward_location,
    get_shop_location_name,
    get_car_unlock_event_name,
    get_gathering_location_name,
    get_car_race_types,
    has_reward_source,
    is_car_item,
    is_gathering_purchase,
    is_license_purchase,
)
from ..hooks.Rules import SgtoHasCar
from ..hooks.World import get_sgto_state


class ManualTest(WorldTestBase):
    game = game_name

    @staticmethod
    def _is_purchase_only_car(item_data: dict) -> bool:
        return is_car_item(item_data) and not (
            is_gathering_purchase(item_data) or is_license_purchase(item_data) or has_reward_source(item_data)
        )

    def _events_by_name(self) -> dict[str, dict]:
        return {event["name"]: event for event in self.world.event_name_to_event.values()}

    def _isolated_state(self) -> CollectionState:
        state = CollectionState(self.multiworld)
        for item in self.multiworld.precollected_items[self.player]:
            state.remove(item)
        return state

    def _collect_named_items(self, state: CollectionState, item_name: str, count: int = 1) -> None:
        items = self.get_items_by_name(item_name)
        self.assertGreaterEqual(len(items), count, f"Not enough copies of {item_name} to collect {count}.")
        for item in items[:count]:
            state.collect(item)

    def _collect_category_items(self, state: CollectionState, category_name: str, count: int) -> None:
        matching_items = [
            item for item in self.multiworld.get_items()
            if category_name in self.world.item_name_to_item.get(item.name, {}).get("category", [])
        ]
        self.assertGreaterEqual(
            len(matching_items),
            count,
            f"Not enough items in category {category_name} to collect {count}.",
        )
        for item in matching_items[:count]:
            state.collect(item)

    def _collect_gathering_unlock(self, state: CollectionState, purchase_at: str) -> None:
        mode_code, level = purchase_at.split(" ", 1)[1].split("-", 1)
        self._collect_named_items(state, f"Gathering Mode - {GATHERING_MODE_NAMES[mode_code]}")
        self._collect_named_items(state, f"Gathering Mode - Level {level}")

    def _collect_license_unlock(self, state: CollectionState, purchase_at: str) -> None:
        license_requirements = {
            "C-License": (1, 1, 0),
            "B-License": (2, 2, 2),
            "A-License": (3, 3, 3),
            "S-License": (4, 4, 4),
        }
        license_count, acceleration_count, speed_count = license_requirements[purchase_at]
        self._collect_named_items(state, "Progressive License", license_count)
        self._collect_category_items(state, "Acceleration Upgrade", acceleration_count)
        if speed_count:
            self._collect_category_items(state, "Speed Upgrade", speed_count)

    def _typed_event_location_name(self, race_type: str) -> str:
        locations = sorted(TYPED_EVENT_REWARD_LOCATIONS[race_type])
        for location_name in locations:
            if "Win" in location_name:
                return location_name
        return locations[0]

    def _rebuild_until(self, description: str, finder, max_seed: int = 200):
        seeds = [self.multiworld.seed] + list(range(1, max_seed + 1))
        seen = set()
        for seed in seeds:
            if seed in seen:
                continue
            seen.add(seed)
            self.world_setup(seed)
            result = finder()
            if result is not None:
                return result
        self.fail(description)

    def _find_selected_source_car(self, source_predicate):
        def finder():
            sgto_state = get_sgto_state(self.world)
            available_item_names = {item.name for item in self.multiworld.get_items()}
            for race_type, car_names in sgto_state["selected_by_race_type"].items():
                if race_type not in TYPED_EVENT_REWARD_LOCATIONS:
                    continue
                for car_name in car_names:
                    if car_name not in available_item_names:
                        continue
                    item_data = self.world.item_name_to_item[car_name]
                    if source_predicate(item_data):
                        return race_type, car_name
            return None

        return self._rebuild_until("Could not find a selected SGTO car matching the requested source.", finder)

    def _find_active_source_car(self, source_predicate):
        def finder():
            sgto_state = get_sgto_state(self.world)
            available_item_names = {item.name for item in self.multiworld.get_items()}
            for car_name in sorted(sgto_state["active_cars"]):
                if car_name not in available_item_names:
                    continue
                item_data = self.world.item_name_to_item[car_name]
                if source_predicate(item_data):
                    return car_name
            return None

        return self._rebuild_until("Could not find an active SGTO car matching the requested source.", finder)

    def _find_active_car_by_name(self, car_name: str):
        def finder():
            sgto_state = get_sgto_state(self.world)
            available_item_names = {item.name for item in self.multiworld.get_items()}
            if car_name in sgto_state["active_cars"] and car_name in available_item_names:
                return car_name
            return None

        return self._rebuild_until(f"Could not find active obtainable SGTO car {car_name}.", finder)

    def _find_inactive_category_car(self, race_type: str):
        def finder():
            sgto_state = get_sgto_state(self.world)
            category_name = RACE_TYPE_TO_CATEGORY[race_type]
            for car_name, item_data in sorted(self.world.item_name_to_item.items()):
                if not is_car_item(item_data):
                    continue
                if category_name not in item_data.get("category", []):
                    continue
                if car_name not in sgto_state["active_cars"]:
                    return car_name
            return None

        return self._rebuild_until(
            f"Could not find inactive SGTO car in category {race_type}.",
            finder,
        )

    def _find_reward_typed_event_car(self):
        return self._find_selected_source_car(has_reward_source)

    def _build_ut_regenerated_world(self, slot_data: dict):
        tracker_core = TrackerCore(Mock(), False, False)
        tracker_core.re_gen_passthrough = {self.game: self.world.interpret_slot_data(slot_data)}

        args = Mock()
        args.outputpath = None
        args.outputname = None
        args.multi = 1
        args.race = None
        args.plando_options = self.multiworld.plando_options
        args.game = self.multiworld.game
        args.name = self.multiworld.player_name
        args.sprite = {}
        args.sprite_pool = {}
        args.skip_output = True

        for option_name, option in AutoWorldRegister.world_types[self.game].options_dataclass.type_hints.items():
            setattr(args, option_name, {
                self.player: option.from_any(self.options.get(option_name, option.default))
            })
        for option_name, option in PerGameCommonOptions.type_hints.items():
            setattr(args, option_name, {
                self.player: getattr(self.multiworld.worlds[self.player].options, option_name)
            })

        generated_multiworld = tracker_core.TMain(args, self.multiworld.seed)
        return generated_multiworld, generated_multiworld.worlds[self.player]

    def test_generated_unlock_events_cover_non_default_car_sources(self):
        event_by_name = self._events_by_name()

        for item_data in self.world.item_name_to_item.values():
            if not is_car_item(item_data):
                continue

            event_name = get_car_unlock_event_name(item_data["name"])

            if is_gathering_purchase(item_data):
                self.assertIn(event_name, event_by_name)
                event = event_by_name[event_name]
                self.assertFalse(event["visible"])
                self.assertEqual(event["copy_location"], get_gathering_location_name(get_car_purchase_at(item_data)))
            elif is_license_purchase(item_data):
                self.assertIn(event_name, event_by_name)
                event = event_by_name[event_name]
                self.assertFalse(event["visible"])
                self.assertEqual(event["region"], get_car_purchase_at(item_data))
                self.assertNotIn("copy_location", event)
            elif has_reward_source(item_data):
                self.assertIn(event_name, event_by_name)
                event = event_by_name[event_name]
                self.assertFalse(event["visible"])
                self.assertEqual(event["copy_location"], get_car_reward_location(item_data))
            else:
                self.assertNotIn(event_name, event_by_name)

    def test_selected_gathering_car_requires_item_and_unlock(self):
        race_type, car_name = self._find_selected_source_car(is_gathering_purchase)
        item_data = self.world.item_name_to_item[car_name]
        location_name = self._typed_event_location_name(race_type)
        unlock_event_name = get_car_unlock_event_name(car_name)

        state = self._isolated_state()
        self.assertFalse(self.multiworld.get_location(location_name, self.player).can_reach(state))

        state = self._isolated_state()
        state.collect(self.get_item_by_name(car_name))
        self.assertFalse(state.has(unlock_event_name, self.player))
        self.assertFalse(self.multiworld.get_location(location_name, self.player).can_reach(state))

        state = self._isolated_state()
        self._collect_gathering_unlock(state, get_car_purchase_at(item_data))
        self.assertTrue(state.has(unlock_event_name, self.player))
        self.assertFalse(self.multiworld.get_location(location_name, self.player).can_reach(state))

        state = self._isolated_state()
        self._collect_gathering_unlock(state, get_car_purchase_at(item_data))
        state.collect(self.get_item_by_name(car_name))
        self.assertTrue(state.has(unlock_event_name, self.player))
        self.assertTrue(self.multiworld.get_location(location_name, self.player).can_reach(state))

    def test_toyota_celica_2000gt_satisfies_battle_of_the_80s_when_active(self):
        car_name = self._find_active_car_by_name("Toyota Celica 2000GT")
        state = self._isolated_state()
        self.assertFalse(self.multiworld.get_location("Battle of 80's Win", self.player).can_reach(state))

        state.collect(self.get_item_by_name(car_name))
        self.assertTrue(self.multiworld.get_location("Battle of 80's Win", self.player).can_reach(state))

    def test_active_purchase_only_car_satisfies_typed_event_race(self):
        race_type, car_name = self._find_selected_source_car(self._is_purchase_only_car)
        location_name = self._typed_event_location_name(race_type)

        state = self._isolated_state()
        self.assertFalse(self.multiworld.get_location(location_name, self.player).can_reach(state))

        state.collect(self.get_item_by_name(car_name))
        self.assertTrue(self.multiworld.get_location(location_name, self.player).can_reach(state))

    def test_inactive_matching_car_does_not_satisfy_typed_event_race(self):
        race_type = "80's"
        car_name = self._find_inactive_category_car(race_type)
        location_name = self._typed_event_location_name(race_type)

        state = self._isolated_state()
        self.assertFalse(self.multiworld.get_location(location_name, self.player).can_reach(state))

        state.add_item(car_name, self.player)
        self.assertFalse(self.multiworld.get_location(location_name, self.player).can_reach(state))

    def test_selected_license_car_requires_item_and_unlock(self):
        race_type, car_name = self._find_selected_source_car(is_license_purchase)
        item_data = self.world.item_name_to_item[car_name]
        location_name = self._typed_event_location_name(race_type)
        unlock_event_name = get_car_unlock_event_name(car_name)

        state = self._isolated_state()
        self.assertFalse(SgtoHasCar(self.world, state, self.player, car_name))

        state = self._isolated_state()
        state.collect(self.get_item_by_name(car_name))
        self.assertFalse(state.has(unlock_event_name, self.player))
        self.assertFalse(SgtoHasCar(self.world, state, self.player, car_name))

        state = self._isolated_state()
        state.add_item(unlock_event_name, self.player)
        self.assertTrue(state.has(unlock_event_name, self.player))
        self.assertFalse(SgtoHasCar(self.world, state, self.player, car_name))

        state = self._isolated_state()
        self._collect_license_unlock(state, get_car_purchase_at(item_data))
        state.collect(self.get_item_by_name(car_name))
        self.assertTrue(state.has(unlock_event_name, self.player))
        self.assertTrue(SgtoHasCar(self.world, state, self.player, car_name))
        self.assertTrue(self.multiworld.get_location(location_name, self.player).can_reach(state))

    def test_reward_car_helper_requires_item_and_unlock(self):
        car_name = self._find_active_source_car(has_reward_source)
        unlock_event_name = get_car_unlock_event_name(car_name)

        state = self._isolated_state()
        self.assertFalse(SgtoHasCar(self.world, state, self.player, car_name))

        state = self._isolated_state()
        state.collect(self.get_item_by_name(car_name))
        self.assertFalse(state.has(unlock_event_name, self.player))
        self.assertFalse(SgtoHasCar(self.world, state, self.player, car_name))

        state = self._isolated_state()
        state.add_item(unlock_event_name, self.player)
        self.assertTrue(state.has(unlock_event_name, self.player))
        self.assertFalse(SgtoHasCar(self.world, state, self.player, car_name))

        state.collect(self.get_item_by_name(car_name))
        self.assertTrue(SgtoHasCar(self.world, state, self.player, car_name))

    def test_reward_car_item_is_in_pool_and_not_locked_to_reward_location(self):
        car_name = self._find_active_source_car(has_reward_source)
        reward_location_name = get_car_reward_location(self.world.item_name_to_item[car_name])
        reward_location = self.multiworld.get_location(reward_location_name, self.player)

        self.assertIn(car_name, {item.name for item in self.multiworld.itempool})
        self.assertFalse(reward_location.locked)

    def test_reward_typed_event_car_requires_item_and_unlock(self):
        race_type, car_name = self._find_reward_typed_event_car()
        location_name = self._typed_event_location_name(race_type)
        unlock_event_name = get_car_unlock_event_name(car_name)

        state = self._isolated_state()
        self.assertFalse(self.multiworld.get_location(location_name, self.player).can_reach(state))

        state = self._isolated_state()
        state.collect(self.get_item_by_name(car_name))
        self.assertFalse(state.has(unlock_event_name, self.player))
        self.assertFalse(self.multiworld.get_location(location_name, self.player).can_reach(state))

        state = self._isolated_state()
        state.add_item(unlock_event_name, self.player)
        self.assertTrue(state.has(unlock_event_name, self.player))
        self.assertFalse(self.multiworld.get_location(location_name, self.player).can_reach(state))

        state.collect(self.get_item_by_name(car_name))
        self.assertTrue(self.multiworld.get_location(location_name, self.player).can_reach(state))

    def test_no_inactive_car_items_are_obtainable_in_generated_world(self):
        sgto_state = get_sgto_state(self.world)
        active_cars = sgto_state["active_cars"]
        obtainable_car_items = {
            item.name for item in self.multiworld.get_items()
            if is_car_item(self.world.item_name_to_item.get(item.name, {}))
        }

        self.assertTrue(obtainable_car_items)
        self.assertTrue(obtainable_car_items.issubset(active_cars))

        inactive_cars = {
            car_name for car_name, item_data in self.world.item_name_to_item.items()
            if is_car_item(item_data) and car_name not in active_cars
        }
        self.assertTrue(obtainable_car_items.isdisjoint(inactive_cars))

    def test_shop_locations_match_active_non_reward_cars_minus_starting_car(self):
        sgto_state = get_sgto_state(self.world)
        expected_shop_locations = {
            get_shop_location_name(car_name)
            for car_name in sgto_state["active_cars"]
            if not has_reward_source(self.world.item_name_to_item[car_name]) and car_name != sgto_state["starting_car"]
        }
        actual_shop_locations = {
            location.name
            for location in self.multiworld.get_locations(self.player)
            if self.world.location_name_to_location.get(location.name, {}).get("sgto_generated_shop")
        }

        self.assertEqual(expected_shop_locations, actual_shop_locations)

    def test_active_reward_cars_do_not_have_shop_locations(self):
        sgto_state = get_sgto_state(self.world)
        actual_location_names = {location.name for location in self.multiworld.get_locations(self.player)}

        for car_name, reward_location in sgto_state["reward_cars"].items():
            self.assertTrue(reward_location)
            self.assertNotIn(get_shop_location_name(car_name), actual_location_names)

    def test_starting_car_shop_location_is_removed(self):
        sgto_state = get_sgto_state(self.world)
        starting_car = sgto_state["starting_car"]
        actual_location_names = {location.name for location in self.multiworld.get_locations(self.player)}

        if has_reward_source(self.world.item_name_to_item[starting_car]):
            self.assertNotIn(get_shop_location_name(starting_car), actual_location_names)
        else:
            self.assertNotIn(get_shop_location_name(starting_car), actual_location_names)

    def test_default_shop_car_helper_only_requires_item(self):
        default_car_name = self._find_active_source_car(
            self._is_purchase_only_car
        )
        non_default_car_name = self._find_active_source_car(
            lambda item_data: is_gathering_purchase(item_data) or is_license_purchase(item_data) or has_reward_source(item_data)
        )

        state = self._isolated_state()
        self.assertFalse(SgtoHasCar(self.world, state, self.player, default_car_name))
        state.collect(self.get_item_by_name(default_car_name))
        self.assertTrue(SgtoHasCar(self.world, state, self.player, default_car_name))

        state = self._isolated_state()
        state.collect(self.get_item_by_name(non_default_car_name))
        self.assertFalse(SgtoHasCar(self.world, state, self.player, non_default_car_name))

    def test_ut_regen_preserves_skyline_starter_and_battle_of_70s_reachability(self):
        self._rebuild_until(
            "Could not find seed with Nissan Skyline GT-R KPGC10 as the starting car.",
            lambda: get_sgto_state(self.world)["starting_car"] == "Nissan Skyline GT-R KPGC10" or None,
            max_seed=800,
        )

        real_sgto_state = get_sgto_state(self.world)
        slot_data = self.world.fill_slot_data()
        ut_multiworld, ut_world = self._build_ut_regenerated_world(slot_data)
        ut_sgto_state = get_sgto_state(ut_world)

        self.assertEqual("Nissan Skyline GT-R KPGC10", ut_sgto_state["starting_car"])
        self.assertEqual(real_sgto_state["active_cars"], ut_sgto_state["active_cars"])
        self.assertEqual(real_sgto_state["selected_by_race_type"], ut_sgto_state["selected_by_race_type"])

        self.assertTrue(self.multiworld.get_location("Battle of 70's Win", self.player).can_reach(self.multiworld.state))
        self.assertTrue(ut_multiworld.get_location("Battle of 70's Win", self.player).can_reach(ut_multiworld.state))

    def test_ut_regen_preserves_sgto_state_from_slot_data(self):
        real_sgto_state = get_sgto_state(self.world)
        slot_data = self.world.fill_slot_data()
        _, ut_world = self._build_ut_regenerated_world(slot_data)
        ut_sgto_state = get_sgto_state(ut_world)

        self.assertEqual(real_sgto_state["starting_car"], ut_sgto_state["starting_car"])
        self.assertEqual(real_sgto_state["active_cars"], ut_sgto_state["active_cars"])
        self.assertEqual(real_sgto_state["selected_by_race_type"], ut_sgto_state["selected_by_race_type"])
        self.assertEqual(real_sgto_state["shop_cars"], ut_sgto_state["shop_cars"])
        self.assertEqual(real_sgto_state["reward_cars"], ut_sgto_state["reward_cars"])
        self.assertEqual(real_sgto_state["shop_locations_to_keep"], ut_sgto_state["shop_locations_to_keep"])

    def test_ut_regen_matches_initial_typed_event_reachability_for_starting_car(self):
        real_sgto_state = get_sgto_state(self.world)
        slot_data = self.world.fill_slot_data()
        ut_multiworld, ut_world = self._build_ut_regenerated_world(slot_data)
        ut_sgto_state = get_sgto_state(ut_world)
        self.assertEqual(real_sgto_state["starting_car"], ut_sgto_state["starting_car"])

        starting_car_data = self.world.item_name_to_item[real_sgto_state["starting_car"]]
        for race_type in get_car_race_types(starting_car_data):
            if race_type not in TYPED_EVENT_REWARD_LOCATIONS:
                continue
            location_name = self._typed_event_location_name(race_type)
            self.assertEqual(
                self.multiworld.get_location(location_name, self.player).can_reach(self.multiworld.state),
                ut_multiworld.get_location(location_name, self.player).can_reach(ut_multiworld.state),
            )
