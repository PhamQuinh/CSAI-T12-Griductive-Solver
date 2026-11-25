"""Public-only presentation checks, independent of any hidden solution."""

from dataclasses import replace
import unittest
from unittest.mock import patch

from griductive.core.models import Character, Clue, ClueType, PublicState, Region, RegionType, Verdict
from griductive.gui.presentation import board_cards, clue_cells, format_clue, revealed_card_clues


def public_board(size=3):
    characters = tuple(Character(f"{chr(65 + col)}{row}", f"Person {row}-{col}", "Teacher")
                       for row in range(1, size + 1) for col in range(size))
    return PublicState(size, characters, (), (("B2", Verdict.INNOCENT),))


class PresentationTests(unittest.TestCase):
    def test_revealed_clue_owner_uses_public_order_not_clue_id(self):
        clue = Clue("unrelated_id", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL)
        state = replace(public_board(), revealed_clues=(clue,))
        self.assertEqual(revealed_card_clues(state), {"B2": clue})
        self.assertEqual(revealed_card_clues(replace(state, revealed_clues=())), {})

    def test_board_uses_public_verdicts_only_and_orders_metadata(self):
        for size in (3, 4):
            with self.subTest(size=size):
                state = public_board(size)
                fact = Clue("unrelated_id", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL)
                state = replace(state, characters=tuple(reversed(state.characters)), revealed_clues=(fact,))
                cards = board_cards(state)
                self.assertEqual(len(cards), size * size)
                self.assertEqual(cards[0].cell, "A1")
                self.assertEqual(cards[0].verdict, Verdict.UNKNOWN)
                self.assertIn("Face down", cards[0].text)
                self.assertNotIn("Criminal", cards[0].text)
                known = next(card for card in cards if card.cell == "B2")
                self.assertEqual(known.verdict, Verdict.INNOCENT)
                self.assertIn("Revealed", known.text)
                self.assertNotIn(fact.id, " ".join(card.text for card in cards))

    def test_fact_and_relation_sentences_use_public_names(self):
        state = public_board()
        fact = Clue("f", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL)
        self.assertEqual(format_clue(fact, state), "Person 1-0 at A1 is Criminal.")
        self.assertEqual(clue_cells(fact, 3), ("A1",))
        for kind, words in ((ClueType.SAME, "the same"), (ClueType.DIFFERENT, "different")):
            clue = Clue("r", kind, people=("A1", "B2"))
            self.assertEqual(format_clue(clue, state),
                             f"Person 1-0 at A1 and Person 2-1 at B2 have {words} verdicts.")
            self.assertEqual(clue_cells(clue, 3), ("A1", "B2"))

    def test_all_counting_kinds_and_both_parities(self):
        region = Region(RegionType.ROW, row=2)
        state = public_board()
        for kind, prefix in ((ClueType.EXACTLY, "Exactly"), (ClueType.AT_LEAST, "At least"),
                             (ClueType.AT_MOST, "At most")):
            clue = Clue("c", kind, region=region, k=1)
            self.assertEqual(format_clue(clue, state), f"{prefix} 1 Criminal in row 2.")
            self.assertEqual(clue_cells(clue, 3), ("A2", "B2", "C2"))
        for odd, word in ((True, "odd"), (False, "even")):
            clue = Clue("p", ClueType.PARITY, region=region, odd=odd)
            self.assertEqual(format_clue(clue, state), f"The number of Criminals in row 2 is {word}.")
            self.assertEqual(clue_cells(clue, 3), ("A2", "B2", "C2"))

    def test_region_selection_corner_center_explicit_and_intersection(self):
        cases = (
            (Region(RegionType.ROW, row=3), ("A3", "B3", "C3")),
            (Region(RegionType.COLUMN, column="B"), ("B1", "B2", "B3")),
            (Region(RegionType.NEIGHBORS, cells=("A1",)), ("B1", "A2", "B2")),
            (Region(RegionType.NEIGHBORS, cells=("B2",)),
             ("A1", "B1", "C1", "A2", "C2", "A3", "B3", "C3")),
            (Region(RegionType.EXPLICIT, cells=("C3", "A1")), ("A1", "C3")),
            (Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "C1")), ("B1", "B2")),
            (Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "C3")), ("B2",)),
        )
        for region, expected in cases:
            with self.subTest(region=region):
                clue = Clue("p", ClueType.PARITY, region=region, odd=False)
                self.assertEqual(clue_cells(clue, 3), expected)
                text = format_clue(clue, public_board())
                self.assertNotIn("Region(", text)
                if region.kind is RegionType.COMMON_NEIGHBORS:
                    self.assertIn("common neighbors of " + region.cells[0] + " and " + region.cells[1], text)

    def test_counted_cells_are_delegated_to_shared_resolver(self):
        region = Region(RegionType.COLUMN, column="D")
        clue = Clue("p", ClueType.PARITY, region=region, odd=True)
        with patch("griductive.gui.presentation.resolve_region", return_value=("D4",)) as resolver:
            self.assertEqual(clue_cells(clue, 4), ("D4",))
        resolver.assert_called_once_with(region, 4)


if __name__ == "__main__":
    unittest.main()
