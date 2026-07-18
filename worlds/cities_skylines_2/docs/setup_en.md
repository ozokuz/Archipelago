# Cities: Skylines II Archipelago Setup Guide

## Requirements

- Cities: Skylines II with code mods enabled.
- The CS2Archipelago mod built from the companion mod repository.
- An Archipelago room generated with the **Cities: Skylines II** world.

## Connect

1. Start or load a city.
2. In the Archipelago panel, enter the server host, port, slot name, and optional password.
3. Select **Connect**.
4. All 20 milestones and all 60 paid base-game development-tree unlocks are detected automatically. Use **Send next check (debug)** only when testing the client bridge.

Every received **Development Point** is added directly to the active city's development-tree point balance. If an item arrives before a city is active, the mod queues its effect until a city is available.

Development checks use their vanilla 1/2/4/8-point costs, milestone tree gates, and branch prerequisites. Archipelago logic counts the total points needed along the selected prerequisite branch; zero-cost base tree nodes are not locations.

The mod stores the last connection settings and local progress. Received items are applied by their Archipelago item index, so reconnecting or resyncing does not repeat their effects.
