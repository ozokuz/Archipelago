from typing import Any, Optional
from BaseClasses import MultiWorld


CLASS_WEIGHTS = {
    "E": 32,
    "D": 16,
    "C": 8,
    "B": 4,
    "A": 1,
}

LICENSE_REGIONS = {"C-License", "B-License", "A-License", "S-License"}

RACE_TYPE_TO_CATEGORY = {
    "American": "American Cars",
    "70's": "70's Cars",
    "80's": "80's Cars",
    "90's": "90's Cars",
    "Hot Hatch": "Hot Hatch Cars",
    "Super Car": "Super Cars",
    "Touring": "Touring Cars",
    "Winding": "Winding Cars",
    "Vintage": "Vintage Cars",
    "Group B": "Group B",
}

TYPED_EVENT_REWARD_LOCATIONS = {
    "American": {"American Muscle Cars Win", "American Muscle Cars Special"},
    "70's": {"Battle of 70's Win", "Battle of 70's Special"},
    "80's": {"Battle of 80's Win", "Battle of 80's Special"},
    "90's": {"Battle of 90's Win", "Battle of 90's Special"},
    "Hot Hatch": {"Hot Hatch Event Win", "Hot Hatch Event Special"},
    "Super Car": {"Super Car Event Win", "Super Car Event Special"},
    "Touring": {"Touring Car Race Win", "Touring Car Race Special"},
    "Winding": {"Winding Road Race Win", "Winding Road Race Special"},
    "Vintage": {"Vintage Battle Win", "Vintage Battle Special"},
}

GATHERING_MODE_NAMES = {
    "GY": "Gymkhana",
    "TS": "Time Survival",
    "TT": "Technical Test",
}

RACE_REQUIREMENT_KEYS = {
    "American": "American",
    "Vintage": "Vintage",
    "70s": "70's",
    "80s": "80's",
    "90s": "90's",
    "HotHatch": "Hot Hatch",
    "SuperCar": "Super Car",
    "Touring": "Touring",
    "Winding": "Winding",
    "GroupB": "Group B",
}


# Use this if you want to override the default behavior of is_option_enabled
# Return True to enable the category, False to disable it, or None to use the default behavior
def before_is_category_enabled(multiworld: MultiWorld, player: int, category_name: str) -> Optional[bool]:
    return None


# Use this if you want to override the default behavior of is_option_enabled
# Return True to enable the item, False to disable it, or None to use the default behavior
def before_is_item_enabled(multiworld: MultiWorld, player: int, item: dict[str, Any]) -> Optional[bool]:
    return None


# Use this if you want to override the default behavior of is_option_enabled
# Return True to enable the location, False to disable it, or None to use the default behavior
def before_is_location_enabled(multiworld: MultiWorld, player: int, location: dict[str, Any]) -> Optional[bool]:
    return None


# Use this if you want to override the default behavior of is_option_enabled
# Return True to enable the event, False to disable it, or None to use the default behavior
def before_is_event_enabled(multiworld: MultiWorld, player: int, event: dict[str, Any]) -> Optional[bool]:
    return None


def is_car_item(item_data: dict) -> bool:
    return "Cars" in item_data.get("category", [])


def get_car_items(world) -> dict[str, dict]:
    return {
        name: item_data
        for name, item_data in world.item_name_to_item.items()
        if is_car_item(item_data)
    }


def get_car_class_letter(item_data: dict) -> str | None:
    for category in item_data.get("category", []):
        if category.startswith("Class "):
            return category.split(" ", 1)[1]
    return None


def get_car_weight(item_data: dict) -> int:
    class_letter = get_car_class_letter(item_data)
    return CLASS_WEIGHTS.get(class_letter or "", 1)


def get_car_race_types(item_data: dict) -> list[str]:
    categories = set(item_data.get("category", []))
    return [
        race_type
        for race_type, category_name in RACE_TYPE_TO_CATEGORY.items()
        if category_name in categories
    ]


def get_car_reward_location(item_data: dict) -> str:
    return item_data.get("sgto_reward_location", "").strip()


def get_car_purchase_at(item_data: dict) -> str:
    return item_data.get("sgto_purchase_at", "").strip()


def has_reward_source(item_data: dict) -> bool:
    return bool(get_car_reward_location(item_data))


def is_license_purchase(item_data: dict) -> bool:
    return get_car_purchase_at(item_data) in LICENSE_REGIONS


def is_gathering_purchase(item_data: dict) -> bool:
    return get_car_purchase_at(item_data).startswith("Gathering ")


def is_starting_car_candidate(item_data: dict) -> bool:
    return bool(item_data.get("sgto_starting_car", False))


def classify_car_source(item_data: dict) -> str:
    if has_reward_source(item_data):
        return "reward"
    if is_license_purchase(item_data):
        return "shop_license"
    if is_gathering_purchase(item_data):
        return "shop_gathering"
    return "shop_default"


def car_requires_unlock_event(item_data: dict) -> bool:
    return has_reward_source(item_data) or is_license_purchase(item_data) or is_gathering_purchase(item_data)


def get_car_unlock_event_name(car_name: str) -> str:
    return f"Unlocked - {car_name}"


def resolve_race_requirement_key(key: str) -> str | None:
    return RACE_REQUIREMENT_KEYS.get(key.strip())


def get_shop_location_name(car_name: str) -> str:
    return f"Shop - {car_name}"


def get_gathering_location_name(purchase_at: str) -> str | None:
    if not purchase_at.startswith("Gathering "):
        return None

    try:
        mode_code, level = purchase_at.split(" ", 1)[1].split("-", 1)
    except ValueError:
        return None

    mode_name = GATHERING_MODE_NAMES.get(mode_code)
    if mode_name is None:
        return None

    return f"Gathering Mode {mode_name} Level {level}"
