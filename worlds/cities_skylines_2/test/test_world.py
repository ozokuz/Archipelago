from rule_builder.rules import Has, Rule
from test.bases import WorldTestBase

from ..locations import DEVELOPMENT_LOCATIONS, DEVELOPMENT_POINT_REQUIREMENTS, MILESTONE_LOCATIONS


class TestCitiesSkylines2World(WorldTestBase):
    game = "Cities: Skylines II"

    def test_stable_data_shape(self) -> None:
        self.assertEqual(len(MILESTONE_LOCATIONS), 20)
        self.assertEqual(len(DEVELOPMENT_LOCATIONS), 77)
        self.assertEqual(set(DEVELOPMENT_POINT_REQUIREMENTS), set(DEVELOPMENT_LOCATIONS))
        self.assertEqual(len(self.world.location_name_to_id), 97)
        self.assertEqual(self.world.item_name_to_id, {"Development Point": 2026072001})
        self.assertEqual(len(self.multiworld.itempool), 97)
        self.assertTrue(all(item.name == "Development Point" for item in self.multiworld.itempool))

    def test_uses_rule_builder_rules(self) -> None:
        first_unlock = self.world.get_location("Development: Advanced Road Services").access_rule
        late_unlock = self.world.get_location("Development: Large Hadron Collider").access_rule
        completion = self.multiworld.completion_condition[self.player]

        self.assertIsInstance(first_unlock, Has.Resolved)
        self.assertEqual(first_unlock.count, 1)
        self.assertIsInstance(late_unlock, Has.Resolved)
        self.assertEqual(late_unlock.count, 8)
        self.assertIsInstance(completion, Rule.Resolved)
        self.assertEqual(completion.count, 97)

    def test_milestones_do_not_require_development_points(self) -> None:
        self.assertTrue(self.world.get_location("Milestone: Tiny Village").can_reach(self.multiworld.state))
        self.assertTrue(self.world.get_location("Milestone: Megalopolis").can_reach(self.multiworld.state))
