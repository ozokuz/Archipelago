from .Helpers import (
    LICENSE_REGIONS,
    get_car_purchase_at,
    get_car_unlock_event_name,
    get_car_reward_location,
    get_gathering_location_name,
    get_shop_location_name,
    has_reward_source,
    is_gathering_purchase,
    is_car_item,
    is_license_purchase,
)


# called after the game.json file has been loaded
def after_load_game_file(game_table: dict) -> dict:
    return game_table


# called after the items.json file has been loaded, before any item loading or processing has occurred
# if you need access to the items after processing to add ids, etc., you should use the hooks in World.py
def after_load_item_file(item_table: list) -> list:
    return item_table


# NOTE: Progressive items are not currently supported in Manual. Once they are,
#       this hook will provide the ability to meaningfully change those.
def after_load_progressive_item_file(progressive_item_table: list) -> list:
    return progressive_item_table


# called after the locations.json file has been loaded, before any location loading or processing has occurred
# if you need access to the locations after processing to add ids, etc., you should use the hooks in World.py
def after_load_location_file(location_table: list) -> list:
    from ..Data import item_table

    existing_location_names = {location["name"] for location in location_table}
    generated_locations = []

    for item in item_table:
        if not is_car_item(item):
            continue
        if get_car_reward_location(item):
            continue

        location_name = get_shop_location_name(item["name"])
        if location_name in existing_location_names:
            continue

        purchase_at = get_car_purchase_at(item)
        region_name = purchase_at if purchase_at in LICENSE_REGIONS else "No License"

        generated_locations.append({
            "name": location_name,
            "region": region_name,
            "category": ["Car Shop"],
            "requires": "",
            "sgto_generated_shop": True,
            "sgto_car_name": item["name"],
            "sgto_purchase_at": purchase_at,
        })
        existing_location_names.add(location_name)

    location_table.extend(generated_locations)
    return location_table


# called after the events.json file has been loaded, before any processing has occurred
# If you need access to the events after processing, you should use the hooks in World.py
def after_load_event_file(event_table: list) -> list:
    from ..Data import item_table, location_table

    existing_event_names = {event["name"] for event in event_table}
    location_names = {location["name"] for location in location_table}

    for item in item_table:
        if not is_car_item(item):
            continue

        event_name = get_car_unlock_event_name(item["name"])
        if event_name in existing_event_names:
            continue

        generated_event = {
            "name": event_name,
            "visible": False,
        }

        if has_reward_source(item):
            reward_location = get_car_reward_location(item)
            if reward_location not in location_names:
                raise Exception(
                    f"Sega GT Online reward car {item['name']} references unknown location {reward_location}."
                )
            generated_event["copy_location"] = reward_location
        elif is_license_purchase(item):
            purchase_at = get_car_purchase_at(item)
            if purchase_at not in LICENSE_REGIONS:
                raise Exception(
                    f"Sega GT Online license car {item['name']} has invalid purchase region {purchase_at}."
                )
            generated_event["region"] = purchase_at
        elif is_gathering_purchase(item):
            purchase_at = get_car_purchase_at(item)
            gathering_location = get_gathering_location_name(purchase_at)
            if gathering_location is None or gathering_location not in location_names:
                raise Exception(
                    f"Sega GT Online gathering car {item['name']} could not resolve unlock location for {purchase_at}."
                )
            generated_event["copy_location"] = gathering_location
        else:
            continue

        event_table.append(generated_event)
        existing_event_names.add(event_name)

    return event_table


# called after the locations.json file has been loaded, before any location loading or processing has occurred
# if you need access to the locations after processing to add ids, etc., you should use the hooks in World.py
def after_load_region_file(region_table: dict) -> dict:
    return region_table


# called after the categories.json file has been loaded
def after_load_category_file(category_table: dict) -> dict:
    return category_table


# called after the categories.json file has been loaded
def after_load_option_file(option_table: dict) -> dict:
    # option_table["core"] is the dictionary of modification of existing options
    # option_table["user"] is the dictionary of custom options
    return option_table


# called after the meta.json file has been loaded and just before the properties of the apworld are defined. You can use this hook to change what is displayed on the webhost
# for more info check https://github.com/ArchipelagoMW/Archipelago/blob/main/docs/world%20api.md#webworld-class
def after_load_meta_file(meta_table: dict) -> dict:
    return meta_table
