# Object classes from AP core, to represent an entire MultiWorld and this individual World that's part of it
from typing import Any

from worlds.AutoWorld import World
from worlds.generic.Rules import add_rule
from BaseClasses import MultiWorld, CollectionState, Item, ItemClassification

# Object classes from Manual -- extending AP core -- representing items and locations that are used in generation
from ..Items import ManualItem

# These helper methods allow you to determine if an option has been set, or what its value is, for any player in the multiworld
from ..Helpers import format_state_prog_items_key, ProgItemsCat, remove_specific_item
from ..Helpers import is_event_enabled
from .Helpers import (
    TYPED_EVENT_REWARD_LOCATIONS,
    get_car_items,
    get_car_purchase_at,
    get_car_race_types,
    get_car_reward_location,
    get_car_weight,
    get_gathering_location_name,
    get_shop_location_name,
    is_car_item,
    is_starting_car_candidate,
)

# calling logging.info("message") anywhere below in this file will output the message to both console and log file
import logging

########################################################################################
## Order of method calls when the world generates:
##    1. create_regions - Creates regions and locations
##    2. create_items - Creates the item pool
##    3. set_rules - Creates rules for accessing regions and locations
##    4. generate_basic - Runs any post item pool options, like place item/category
##    5. pre_fill - Creates the victory location
##
## The create_item method is used by plando and start_inventory settings to create an item from an item name.
## The fill_slot_data method will be used to send data to the Manual client for later use, like deathlink.
########################################################################################


def _weighted_sample_without_replacement(world: World, candidates: list[str], count: int) -> list[str]:
    pool = list(candidates)
    chosen: list[str] = []

    for _ in range(min(count, len(pool))):
        weights = [get_car_weight(world.item_name_to_item[name]) for name in pool]
        pick = world.random.choices(pool, weights=weights, k=1)[0]
        chosen.append(pick)
        pool.remove(pick)

    return chosen


def _is_safe_for_race_type(world: World, race_type: str, car_name: str, starting_car: str) -> bool:
    if car_name == starting_car:
        return True

    item_data = world.item_name_to_item[car_name]
    reward_location = get_car_reward_location(item_data)
    if not reward_location:
        return True

    own_event_rewards = TYPED_EVENT_REWARD_LOCATIONS.get(race_type, set())
    return reward_location not in own_event_rewards


def _build_sgto_state_from_selection(world: World, car_items: dict[str, dict], starting_car: str,
                                     selected_by_race_type: dict[str, list[str]]) -> dict:
    active_cars = {
        name for cars in selected_by_race_type.values() for name in cars
    }
    active_cars.update(
        name for name, item_data in car_items.items()
        if not get_car_race_types(item_data)
    )

    reward_cars = {
        name: get_car_reward_location(car_items[name])
        for name in active_cars
        if get_car_reward_location(car_items[name])
    }
    shop_cars = {
        name for name in active_cars
        if not get_car_reward_location(car_items[name])
    }
    starter_shop_location_to_remove = (
        get_shop_location_name(starting_car)
        if starting_car in shop_cars
        else None
    )
    shop_locations_to_keep = {
        get_shop_location_name(name)
        for name in shop_cars
        if name != starting_car
    }

    return {
        "active_cars": active_cars,
        "selected_by_race_type": selected_by_race_type,
        "starting_car": starting_car,
        "reward_cars": reward_cars,
        "shop_cars": shop_cars,
        "shop_locations_to_keep": shop_locations_to_keep,
        "starter_shop_location_to_remove": starter_shop_location_to_remove,
    }


def _get_sgto_passthrough(world: World) -> dict | None:
    if not hasattr(world.multiworld, "re_gen_passthrough"):
        return None
    return getattr(world.multiworld, "re_gen_passthrough", {}).get(world.game)


def _build_sgto_state_from_passthrough(world: World, car_items: dict[str, dict], slot_data: dict) -> dict:
    starting_car = slot_data.get("starting_car")
    if starting_car not in car_items:
        raise Exception(f"Sega GT Online UT passthrough has invalid starting car {starting_car!r}.")

    selected_cars = slot_data.get("selected_cars")
    if not isinstance(selected_cars, list) or not selected_cars:
        raise Exception("Sega GT Online UT passthrough is missing non-empty selected_cars.")

    selected_car_set = set()
    for car_name in selected_cars:
        if car_name not in car_items:
            raise Exception(f"Sega GT Online UT passthrough selected unknown car {car_name!r}.")
        selected_car_set.add(car_name)

    if starting_car not in selected_car_set:
        raise Exception(
            f"Sega GT Online UT passthrough starting car {starting_car!r} is not in selected_cars."
        )

    selected_by_race_type_raw = slot_data.get("selected_cars_by_race_type")
    if not isinstance(selected_by_race_type_raw, dict):
        raise Exception("Sega GT Online UT passthrough is missing selected_cars_by_race_type.")

    selected_by_race_type: dict[str, list[str]] = {}
    for race_type, cars in selected_by_race_type_raw.items():
        if race_type not in TYPED_EVENT_REWARD_LOCATIONS and race_type != "Group B":
            raise Exception(f"Sega GT Online UT passthrough has invalid race type {race_type!r}.")
        if not isinstance(cars, list):
            raise Exception(f"Sega GT Online UT passthrough race type {race_type!r} has invalid car list.")
        for car_name in cars:
            if car_name not in car_items:
                raise Exception(
                    f"Sega GT Online UT passthrough race type {race_type!r} references unknown car {car_name!r}."
                )
            if car_name not in selected_car_set:
                raise Exception(
                    f"Sega GT Online UT passthrough race type {race_type!r} references unselected car {car_name!r}."
                )
        selected_by_race_type[race_type] = list(cars)

    return _build_sgto_state_from_selection(world, car_items, starting_car, selected_by_race_type)


def get_sgto_state(world: World) -> dict:
    if hasattr(world, "_sgto_state"):
        return world._sgto_state

    car_items = get_car_items(world)
    if not car_items:
        raise Exception("Sega GT Online has no car items after data load.")

    starter_candidates = [
        name for name, item_data in car_items.items()
        if is_starting_car_candidate(item_data)
    ]
    if not starter_candidates:
        raise Exception("Sega GT Online has no starting-car candidates.")

    passthrough = _get_sgto_passthrough(world)
    if passthrough is not None and all(
        key in passthrough for key in ("starting_car", "selected_cars", "selected_cars_by_race_type")
    ):
        world._sgto_state = _build_sgto_state_from_passthrough(world, car_items, passthrough)
        return world._sgto_state

    starting_car = _weighted_sample_without_replacement(world, starter_candidates, 1)[0]

    race_candidates = {
        race_type: [
            name for name, item_data in car_items.items()
            if race_type in get_car_race_types(item_data)
        ]
        for race_type in TYPED_EVENT_REWARD_LOCATIONS.keys() | {"Group B"}
    }
    race_candidates = {
        race_type: candidates
        for race_type, candidates in race_candidates.items()
        if candidates
    }

    selected_by_race_type = {
        race_type: [] for race_type in sorted(race_candidates.keys())
    }

    for race_type in get_car_race_types(car_items[starting_car]):
        if race_type in selected_by_race_type:
            selected_by_race_type[race_type].append(starting_car)

    selection_order = sorted(
        race_candidates.keys(),
        key=lambda race_type: (len(race_candidates[race_type]), race_type)
    )
    for race_type in selection_order:
        target_count = min(3, len(race_candidates[race_type]))
        needed = target_count - len(selected_by_race_type[race_type])
        if needed <= 0:
            continue

        remaining_candidates = [
            name for name in race_candidates[race_type]
            if name not in selected_by_race_type[race_type]
        ]
        selected_by_race_type[race_type].extend(
            _weighted_sample_without_replacement(world, remaining_candidates, needed)
        )

    for race_type, selected_cars in selected_by_race_type.items():
        if any(
            _is_safe_for_race_type(world, race_type, car_name, starting_car)
            for car_name in selected_cars
        ):
            continue

        replacement_pool = [
            name for name in race_candidates[race_type]
            if name not in selected_cars
            and _is_safe_for_race_type(world, race_type, name, starting_car)
        ]
        if not replacement_pool:
            raise Exception(
                f"Sega GT Online could not find a safe-source car for race type {race_type}."
            )

        replacement = _weighted_sample_without_replacement(world, replacement_pool, 1)[0]
        for index, car_name in enumerate(selected_cars):
            if not _is_safe_for_race_type(world, race_type, car_name, starting_car):
                selected_cars[index] = replacement
                break

    world._sgto_state = _build_sgto_state_from_selection(world, car_items, starting_car, selected_by_race_type)
    return world._sgto_state


# Use this function to change the valid filler items to be created to replace item links or starting items.
# Default value is the `filler_item_name` from game.json
def hook_get_filler_item_name(world: World, multiworld: MultiWorld, player: int) -> str | bool:
    return False


def before_generate_early(world: World, multiworld: MultiWorld, player: int) -> None:
    pass


# Called before regions and locations are created. Not clear why you'd want this, but it's here. Victory location is included, but Victory event is not placed yet.
def before_create_regions(world: World, multiworld: MultiWorld, player: int):
    get_sgto_state(world)


# Called after regions and locations are created, in case you want to see or modify that information. Victory location is included.
def after_create_regions(world: World, multiworld: MultiWorld, player: int):
    sgto_state = get_sgto_state(world)
    shop_locations_to_keep = sgto_state["shop_locations_to_keep"]

    for region in multiworld.regions:
        if region.player != player:
            continue

        for location in list(region.locations):
            location_data = world.location_name_to_location.get(location.name, {})
            if location_data.get("sgto_generated_shop") and location.name not in shop_locations_to_keep:
                region.locations.remove(location)


# This hook allows you to access the item names & counts before the items are created. Use this to increase/decrease the amount of a specific item in the pool
# Valid item_config key/values:
# {"Item Name": 5} <- This will create qty 5 items using all the default settings
# {"Item Name": {"useful": 7}} <- This will create qty 7 items and force them to be classified as useful
# {"Item Name": {"progression": 2, "useful": 1}} <- This will create 3 items, with 2 classified as progression and 1 as useful
# {"Item Name": {0b0110: 5}} <- If you know the special flag for the item classes, you can also define non-standard options. This setup
#       will create 5 items that are the "useful trap" class
# {"Item Name": {ItemClassification.useful: 5}} <- You can also use the classification directly
def before_create_items_all(item_config: dict[str, int | dict], world: World, multiworld: MultiWorld, player: int) -> dict[str, int | dict]:
    return item_config


# The item pool before starting items are processed, in case you want to see the raw item pool at that stage
def before_create_items_starting(item_pool: list, world: World, multiworld: MultiWorld, player: int) -> list:
    return item_pool


# The item pool after starting items are processed but before filler is added, in case you want to see the raw item pool at that stage
def before_create_items_filler(item_pool: list, world: World, multiworld: MultiWorld, player: int) -> list:
    active_cars = get_sgto_state(world)["active_cars"]
    item_pool[:] = [
        item for item in item_pool
        if not is_car_item(world.item_name_to_item.get(item.name, {})) or item.name in active_cars
    ]
    return item_pool


# The complete item pool prior to being set for generation is provided here, in case you want to make changes to it
def after_create_items(item_pool: list, world: World, multiworld: MultiWorld, player: int) -> list:
    sgto_state = get_sgto_state(world)
    enabled_event_count = sum(
        1
        for event in world.event_name_to_event.values()
        if is_event_enabled(multiworld, player, event)
    )

    starter_name = sgto_state["starting_car"]
    starter_item = next((item for item in item_pool if item.name == starter_name), None)
    if starter_item is None:
        raise Exception(f"Sega GT Online could not precollect starting car {starter_name}.")

    multiworld.push_precollected(starter_item)
    remove_specific_item(item_pool, starter_item)
    world.start_inventory[starter_name] = world.start_inventory.get(starter_name, 0) + 1

    remaining_location_count = len(multiworld.get_unfilled_locations(player=player))
    remaining_item_count = len(item_pool)
    if remaining_item_count < remaining_location_count:
        filler_needed = remaining_location_count - remaining_item_count
        for _ in range(filler_needed):
            item_pool.append(world.create_filler())
        remaining_item_count = len(item_pool)

    location_total = len(multiworld.get_locations(player))
    item_total = remaining_item_count + enabled_event_count
    if remaining_item_count != remaining_location_count or location_total != item_total + 1:
        raise Exception(
            f"Sega GT Online balance mismatch: {location_total} locations, "
            f"{item_total} items, {remaining_location_count} remaining locations, "
            f"{remaining_item_count} remaining items."
        )

    sgto_state["precollected_count"] = sum(world.start_inventory.values())
    logging.getLogger("Manual").info("Precollected starting car: %s", starter_name)
    return item_pool


# Called before rules for accessing regions and locations are created. Not clear why you'd want this, but it's here.
def before_set_rules(world: World, multiworld: MultiWorld, player: int):
    pass


# Called after rules for accessing regions and locations are created, in case you want to see or modify that information.
def after_set_rules(world: World, multiworld: MultiWorld, player: int):
    for location in multiworld.get_locations(player):
        location_data = world.location_name_to_location.get(location.name, {})
        if not location_data.get("sgto_generated_shop"):
            continue

        purchase_at = location_data.get("sgto_purchase_at", "")
        gathering_location = get_gathering_location_name(purchase_at)
        if gathering_location is None:
            continue

        add_rule(
            location,
            lambda state, gathering_location=gathering_location: state.can_reach(
                gathering_location, "Location", player
            ),
        )


# The item name to create is provided before the item is created, in case you want to make changes to it
def before_create_item(item_name: str, world: World, multiworld: MultiWorld, player: int) -> str:
    return item_name


# The item that was created is provided after creation, in case you want to modify the item
def after_create_item(item: ManualItem, world: World, multiworld: MultiWorld, player: int) -> ManualItem:
    item_data = world.item_name_to_item.get(item.name, {})
    categories = item_data.get("category", [])
    if (
        item.name in get_sgto_state(world)["active_cars"]
        or "Acceleration Upgrade" in categories
        or "Speed Upgrade" in categories
        or "Handling Upgrade" in categories
    ):
        item.classification |= ItemClassification.progression

    return item


# This method is run towards the end of pre-generation, before the place_item options have been handled and before AP generation occurs
def before_generate_basic(world: World, multiworld: MultiWorld, player: int):
    pass


# This method is run at the very end of pre-generation, once the place_item options have been handled and before AP generation occurs
def after_generate_basic(world: World, multiworld: MultiWorld, player: int):
    pass


# This method is run every time an item is added to the state, can be used to modify the value of an item.
# IMPORTANT! Any changes made in this hook must be cancelled/undone in after_remove_item
def after_collect_item(world: World, state: CollectionState, Changed: bool, item: Item):
    # the following let you add to the Potato Item Value count
    # if item.name == "Cooked Potato":
    #     state.prog_items[item.player][format_state_prog_items_key(ProgItemsCat.VALUE, "Potato")] += 1
    pass


# This method is run every time an item is removed from the state, can be used to modify the value of an item.
# IMPORTANT! Any changes made in this hook must be first done in after_collect_item
def after_remove_item(world: World, state: CollectionState, Changed: bool, item: Item):
    # the following let you undo the addition to the Potato Item Value count
    # if item.name == "Cooked Potato":
    #     state.prog_items[item.player][format_state_prog_items_key(ProgItemsCat.VALUE, "Potato")] -= 1
    pass


# This is called before slot data is set and provides an empty dict ({}), in case you want to modify it before Manual does
def before_fill_slot_data(slot_data: dict, world: World, multiworld: MultiWorld, player: int) -> dict:
    return slot_data


# This is called after slot data is set and provides the slot data at the time, in case you want to check and modify it after Manual is done with it
def after_fill_slot_data(slot_data: dict, world: World, multiworld: MultiWorld, player: int) -> dict:
    sgto_state = get_sgto_state(world)
    slot_data["selected_cars"] = sorted(sgto_state["active_cars"])
    slot_data["selected_cars_by_race_type"] = {
        race_type: list(cars)
        for race_type, cars in sorted(sgto_state["selected_by_race_type"].items())
    }
    slot_data["starting_car"] = sgto_state["starting_car"]
    return slot_data


# This is called right at the end, in case you want to write stuff to the spoiler log
def before_write_spoiler(world: World, multiworld: MultiWorld, spoiler_handle) -> None:
    pass


# This is called when you want to add information to the hint text
def before_extend_hint_information(hint_data: dict[int, dict[int, str]], world: World, multiworld: MultiWorld, player: int) -> None:

    ### Example way to use this hook:
    # if player not in hint_data:
    #     hint_data.update({player: {}})
    # for location in multiworld.get_locations(player):
    #     if not location.address:
    #         continue
    #
    #     use this section to calculate the hint string
    #
    #     hint_data[player][location.address] = hint_string

    pass


def after_extend_hint_information(hint_data: dict[int, dict[int, str]], world: World, multiworld: MultiWorld, player: int) -> None:
    pass


def hook_interpret_slot_data(world: World, player: int, slot_data: dict[str, Any]) -> dict[str, Any]:
    return slot_data
