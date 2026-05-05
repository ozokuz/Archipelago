from typing import Optional
from worlds.AutoWorld import World
from ..Helpers import clamp, get_items_with_value
from BaseClasses import MultiWorld, CollectionState
from .Helpers import (
    RACE_TYPE_TO_CATEGORY,
    car_requires_unlock_event,
    get_car_unlock_event_name,
    is_car_item,
    resolve_race_requirement_key,
)
from .World import get_sgto_state

import re

# Sometimes you have a requirement that is just too messy or repetitive to write out with boolean logic.
# Define a function here, and you can use it in a requires string with {function_name()}.
def overfishedAnywhere(world: World, state: CollectionState, player: int):
    """Has the player collected all fish from any fishing log?"""
    for cat, items in world.item_name_groups:
        if cat.endswith("Fishing Log") and state.has_all(items, player):
            return True
    return False

# You can also pass an argument to your function, like {function_name(15)}
# Note that all arguments are strings, so you'll need to convert them to ints if you want to do math.
def anyClassLevel(state: CollectionState, player: int, level: str):
    """Has the player reached the given level in any class?"""
    for item in ["Figher Level", "Black Belt Level", "Thief Level", "Red Mage Level", "White Mage Level", "Black Mage Level"]:
        if state.count(item, player) >= int(level):
            return True
    return False

# You can also return a string from your function, and it will be evaluated as a requires string.
def requiresMelee():
    """Returns a requires string that checks if the player has unlocked the tank."""
    return "|Figher Level:15| or |Black Belt Level:15| or |Thief Level:15|"


def SgtoCanUseSelectedCar(world: World, state: CollectionState, player: int, car_name: str) -> bool:
    """Can the player use the named SGTO car from the seed's selected/obtainable pool?"""
    sgto_state = get_sgto_state(world)
    if car_name not in sgto_state["active_cars"]:
        return False

    item_data = world.item_name_to_item.get(car_name)
    if item_data is None or not is_car_item(item_data):
        return False

    if not state.has(car_name, player):
        return False

    if not car_requires_unlock_event(item_data):
        return True

    return state.has(get_car_unlock_event_name(car_name), player)


def SgtoHasCar(world: World, state: CollectionState, player: int, car_name: str) -> bool:
    """Has the player collected the SGTO car item and its unlock state, if one exists?"""
    return SgtoCanUseSelectedCar(world, state, player, car_name)


def SgtoAnyObtainableCategoryCar(world: World, state: CollectionState, player: int, race_key: str) -> bool:
    """Can the player use any selected/obtainable SGTO car in the requested race category?"""
    race_type = resolve_race_requirement_key(race_key)
    if race_type is None:
        return False

    category_name = RACE_TYPE_TO_CATEGORY.get(race_type)
    if category_name is None:
        return False

    for car_name in get_sgto_state(world)["active_cars"]:
        item_data = world.item_name_to_item.get(car_name)
        if item_data is None or category_name not in item_data.get("category", []):
            continue
        if SgtoCanUseSelectedCar(world, state, player, car_name):
            return True

    return False


def SgtoAnySelectedCar(world: World, state: CollectionState, player: int, race_key: str) -> bool:
    """Backward-compatible alias for the selected-pool category-wide SGTO event race helper."""
    return SgtoAnyObtainableCategoryCar(world, state, player, race_key)
