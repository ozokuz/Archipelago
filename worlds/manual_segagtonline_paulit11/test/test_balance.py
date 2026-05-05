from test.bases import WorldTestBase

from ..Game import game_name


class TestItemLocationBalance(WorldTestBase):
    game = game_name

    def test_unfilled_locations_match_itempool(self) -> None:
        self.assertEqual(
            len(self.multiworld.get_unfilled_locations(self.player)),
            len(self.multiworld.itempool),
        )
