"""GUI rendering, gameplay, trace/export and entry-point acceptance tests."""

from contextlib import redirect_stdout
from dataclasses import replace
import gc
from io import StringIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from threading import Event, get_ident
from time import monotonic, sleep
import tkinter as tk
from tkinter import font as tkfont
import unittest
from unittest.mock import patch
from weakref import ref

from griductive.agent.solver import LogicAgent, MoveStatus
from griductive.agent.trace import QueryCaller, QueryOutcome, RunOutcome, SatQuery
from griductive.application.controller import GameController
from griductive.core.errors import InvalidActionError, PuzzleValidationError, SolverTimeoutError
from griductive.core.models import Clue, ClueType, RegionType, Verdict
from griductive.core.regions import resolve_region
from griductive.gui.app import DATA_DIR, GriductiveApp, load_error_reason
from griductive.gui.board_view import BoardView
from griductive.gui.presentation import format_clue
from griductive.gui.session import create_session
from griductive.gui.theme import DARK, LIGHT
from griductive.game.models import SubmissionStatus
from griductive.sat.dpll import SolverStats


MAIN = Path(__file__).resolve().parents[1] / "Source" / "main.py"


class PublicFixtureGame:
    """A public-only port for STUCK/INCONSISTENT tests, with real Agent/CNF/DPLL."""

    def __init__(self, state):
        self.state = state

    def public_state(self):
        return self.state

    def submit(self, *_args):
        raise AssertionError("Terminal fixture must never submit")

    def restart(self):
        pass


class GuiAppTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = GriductiveApp(self.root)
        self.addCleanup(gc.collect)
        self.addCleanup(self.app.close)
        self.assertTrue(self.app.load("demo_3x3_chain.json"))
        # Finish initial ttk theme/geometry events while this root is alive.
        # Otherwise a later test's update() can deliver them to a destroyed Tk.
        self.root.update_idletasks()

    def test_initial_view_contains_only_public_cards_and_clues(self):
        app = self.app
        self.assertEqual(len(app.card_buttons), 9)
        self.assertEqual(tuple(clue.id for clue in app.state.revealed_clues), ("clue_A1",))
        self.assertIn("UNKNOWN", app.card_buttons["B1"].cget("text"))
        self.assertIn("INNOCENT", app.card_buttons["A1"].cget("text"))
        self.assertEqual([button.cget("text") for button in app.manual_buttons], ["Criminal", "Innocent"])
        for button in app.manual_buttons:
            self.assertTrue(button.instate(["disabled"]))
        for button in app.solver_buttons:
            self.assertFalse(button.instate(["disabled"]))
        before = app.session.engine.public_state()
        for button in app.manual_buttons:
            button.invoke()
        self.assertEqual(app.session.engine.public_state(), before)
        self.assertEqual(app.session.controller.trace.steps, [])

    def test_dark_mode_recolors_live_board_trace_and_clue_without_game_changes(self):
        app = self.app
        app.select_clue("clue_A1")
        before = (app.session.engine.public_state(),
                  app.session.controller.trace.to_dict(),
                  app.selected_cell, app.selected_clue, app.flipped_cell)
        app.theme_button.invoke()
        self.assertTrue(app.dark_mode.get())
        self.assertEqual(app.root.cget("bg"), DARK.app_bg)
        self.assertEqual(app.card_buttons["B1"].cget("bg"), DARK.card_reference)
        self.assertEqual(app.card_frames["A1"].cget("highlightbackground"),
                         DARK.selected_outline)
        self.assertEqual(app.card_buttons["C3"].cget("bg"), DARK.card_unknown)
        self.assertEqual(app.card_buttons["A1"].clue_sentence.cget("fg"), DARK.text)
        self.assertEqual(app.trace_text.cget("bg"), DARK.log_bg)
        app.read_full_clue("clue_A1")
        self.assertEqual(app._clue_detail.cget("bg"), DARK.log_bg)
        app.theme_button.invoke()
        self.assertFalse(app.dark_mode.get())
        self.assertEqual(app.card_buttons["B1"].cget("bg"), LIGHT.card_reference)
        self.assertEqual(app.trace_text.cget("bg"), LIGHT.log_bg)
        self.assertEqual(app._clue_detail.cget("bg"), LIGHT.log_bg)
        self.assertEqual((app.session.engine.public_state(),
                          app.session.controller.trace.to_dict(),
                          app.selected_cell, app.selected_clue, app.flipped_cell), before)

    def test_dark_mode_survives_new_puzzle_and_colors_verdict_popup(self):
        app = self.app
        app.theme_button.invoke()
        self.assertTrue(app.load("puzzle_4x4_basic.json"))
        self.assertEqual(len(app.card_buttons), 16)
        self.assertEqual(app.card_buttons["D4"].cget("bg"), DARK.card_unknown)
        app._show_verdict_popup(SubmissionStatus.NOT_PROVABLE, "B1",
                                Verdict.CRIMINAL, app.state)
        self.assertEqual(app._verdict_popup.cget("bg"), DARK.app_bg)
        panel = app._verdict_popup.winfo_children()[0]
        self.assertEqual(panel.cget("bg"), DARK.panel_bg)
        self.assertEqual(next(child for child in panel.winfo_children()
                              if isinstance(child, tk.Label)).cget("fg"), DARK.warning)

    def test_revealed_card_flips_and_full_clue_is_public_only(self):
        app = self.app
        app.card_buttons["B1"].invoke()
        self.assertIsNone(app.flipped_cell)
        self.assertNotIn("clue_B1", app.card_buttons["B1"].cget("text"))
        app.card_buttons["A1"].invoke()
        self.root.deiconify()
        self.root.update()
        self.assertEqual(app.flipped_cell, "A1")
        self.assertEqual(app.selected_clue, "clue_A1")
        self.assertIn("clue_A1", app.card_buttons["A1"].cget("text"))
        self.assertIn(format_clue(app.state.revealed_clues[0], app.state),
                      app.card_buttons["A1"].cget("text"))
        self.assertTrue(app.board.card_read_buttons["A1"].winfo_manager())
        before = app.session.engine.public_state(), app.session.controller.trace.to_dict()
        app.board.card_read_buttons["A1"].invoke()
        self.assertIsNotNone(app._clue_popup)
        text = next(widget for widget in app._clue_popup.winfo_children()[0].winfo_children()
                    if isinstance(widget, tk.Text))
        self.assertIn(format_clue(app.state.revealed_clues[0], app.state), text.get("1.0", "end"))
        self.assertNotIn("clue_B1", text.get("1.0", "end"))
        app._close_clue_popup()
        app.card_buttons["A1"].invoke()
        self.assertIsNone(app.flipped_cell)
        self.assertIn("Revealed", app.card_buttons["A1"].cget("text"))
        self.assertEqual((app.session.engine.public_state(),
                          app.session.controller.trace.to_dict()), before)

    def test_select_only_public_clues_and_preserve_combined_cues(self):
        app = self.app
        app.select_cell("B1")
        app.select_clue("clue_A1")
        self.assertEqual(app.highlighted_cells, ("A1", "B1"))
        self.assertEqual(app.card_buttons["B1"].cget("bg"), "#deedff")
        self.assertEqual(app.card_frames["A1"].cget("highlightbackground"), "#173f72")
        self.assertIn("clue_A1", app.card_buttons["A1"].cget("text"))
        self.assertIn("INNOCENT", app.character_text.get())
        app.select_clue("clue_B1")
        self.assertEqual(app.selected_clue, "clue_A1")
        self.assertNotIn("clue_B1", app.card_buttons["B1"].cget("text"))

    def test_failed_load_preserves_session_trace_selection_and_widgets(self):
        app = self.app
        app.session.controller.step()  # Real proof/reveal, solely to arrange a nonempty trace.
        app.render(app.session.engine.public_state())
        app.select_cell("B1")
        app.select_clue("clue_B1")
        old_session = app.session
        old_trace = old_session.controller.trace
        old_state = app.state
        old_buttons = dict(app.card_buttons)
        with TemporaryDirectory() as directory:
            malformed = Path(directory) / "malformed.json"
            malformed.write_text("{broken", encoding="utf-8")
            schema = Path(directory) / "schema.json"
            schema.write_text("{}", encoding="utf-8")
            for path in (Path(directory) / "missing.json", malformed, schema):
                with self.subTest(path=path):
                    self.assertFalse(app.load(path))
                    self.assertIs(app.session, old_session)
                    self.assertIs(app.session.controller.trace, old_trace)
                    self.assertEqual(len(old_trace.steps), 1)
                    self.assertEqual(app.state, old_state)
                    self.assertEqual(app.card_buttons, old_buttons)
                    self.assertEqual(app.selected_cell, "B1")
                    self.assertEqual(app.selected_clue, "clue_B1")
                    self.assertIn("current game is unchanged", app.feedback.get())
        self.assertTrue(app.restart())  # Previous session remains usable.

    def test_construction_failure_does_not_replace_game(self):
        app = self.app
        old_session = app.session
        for target in ("LogicAgent", "GameEngine", "GameController"):
            with self.subTest(target=target):
                with patch("griductive.gui.session." + target, side_effect=RuntimeError("private details")):
                    self.assertFalse(app.load("puzzle_4x4_basic.json"))
                self.assertIs(app.session, old_session)
                self.assertNotIn("private details", app.feedback.get())

    def test_restart_restores_initial_snapshot_and_resets_real_trace(self):
        app = self.app
        initial = app.state
        app.session.controller.step()
        app.render(app.session.engine.public_state())
        app.select_cell("B1")
        app.select_clue("clue_B1")
        old_trace = app.session.controller.trace
        self.assertEqual(len(old_trace.steps), 1)
        self.assertTrue(app.restart())
        self.assertEqual(app.state, initial)
        self.assertIsNot(app.session.controller.trace, old_trace)
        self.assertEqual(app.session.controller.trace.steps, [])
        self.assertEqual(app.session.controller.trace.final_queries, ())
        self.assertIsNone(app.session.controller.trace.outcome)
        self.assertIsNone(app.selected_cell)
        self.assertIsNone(app.selected_clue)
        self.assertEqual(app.highlighted_cells, ())
        self.assertIn("UNKNOWN", app.card_buttons["B1"].cget("text"))
        self.assertNotIn("Step 1", app.trace_text.get("1.0", "end"))

    def test_load_sizes_both_directions_and_clear_selection(self):
        app = self.app
        for path, size in (("puzzle_4x4_extensions.json", 4), ("demo_3x3_chain.json", 3)):
            app.select_cell("B1")
            app.select_clue(app.state.revealed_clues[0].id)
            self.assertTrue(app.load(path))
            self.assertEqual(app.state.size, size)
            self.assertEqual(len(app.card_buttons), size * size)
            self.assertIsNone(app.selected_cell)
            self.assertIsNone(app.selected_clue)
            self.assertEqual(app.highlighted_cells, ())
            self.assertEqual(app.session.controller.trace.steps, [])
            self.assertEqual(app.session.path, DATA_DIR / path)

    def test_loader_errors_cannot_echo_unrevealed_clue_details(self):
        error = PuzzleValidationError("Clue secret_fact_A3 is false under the hidden solution")
        self.assertNotIn("secret_fact_A3", load_error_reason(error))
        self.assertNotIn("hidden solution", load_error_reason(error))

    def test_smaller_board_uses_space_after_loading_a_four_by_four(self):
        self.root.deiconify()
        self.assertTrue(self.app.load("puzzle_4x4_basic.json"))
        self.root.update()
        self.assertTrue(self.app.load("demo_3x3_chain.json"))
        self.root.update()
        last = self.app.card_frames["C3"]
        # Empty old rows/columns must not reserve a strip beside/below the new board.
        self.assertLessEqual(self.app.board.winfo_width() - last.winfo_x() - last.winfo_width(), 8)
        self.assertLessEqual(self.app.board.winfo_height() - last.winfo_y() - last.winfo_height(), 8)

    def test_all_real_dataset_clues_render_only_after_public_reveal(self):
        kinds = set()
        regions = set()
        for path in sorted(DATA_DIR.glob("*.json")):
            with self.subTest(puzzle=path.name):
                self.assertTrue(self.app.load(path))
                # This is test arrangement using the real reveal loop, never a GUI action.
                for _decision in self.app.session.controller.iter_solve():
                    state = self.app.session.engine.public_state()
                    self.app.render(state)
                    self.root.update_idletasks()
                    self.assertEqual(len(state.known_verdicts), len(state.revealed_clues))
                    for (cell, _verdict), clue in zip(state.known_verdicts,
                                                       state.revealed_clues):
                        kinds.add(clue.kind)
                        if clue.region:
                            regions.add(clue.region.kind)
                        if self.app.flipped_cell == cell:
                            self.app.card_buttons[cell].invoke()
                        self.app.card_buttons[cell].invoke()
                        self.assertEqual(self.app.selected_clue, clue.id)
                        expected = (resolve_region(clue.region, state.size) if clue.region
                                    else clue.people)
                        self.assertEqual(self.app.highlighted_cells, expected)
                        self.assertIn(clue.id, self.app.card_buttons[cell].cget("text"))
        self.assertEqual(kinds, set(ClueType))
        self.assertEqual(regions, set(RegionType))

    def test_card_text_fits_at_minimum_window_with_sidebar_trace(self):
        self.assertTrue(self.app.load("puzzle_4x4_extensions.json"))
        self.root.geometry("1000x780")
        self.root.deiconify()
        self.app.select_cell("D4")
        self.root.update()
        for cell, card in self.app.card_buttons.items():
            with self.subTest(cell=cell):
                frame = self.app.card_frames[cell]
                for label in (card.cell_label, card.name_label,
                              card.profession_label, card.verdict_label):
                    self.assertTrue(label.winfo_ismapped())
                    self.assertLessEqual(label.winfo_rooty() + label.winfo_height(),
                                         frame.winfo_rooty() + frame.winfo_height())
                self.assertEqual(tkfont.Font(root=self.root,
                                 font=card.name_label.cget("font")).actual("weight"), "bold")
                self.assertEqual(tkfont.Font(root=self.root,
                                 font=card.verdict_label.cget("font")).actual("weight"), "bold")
                self.assertEqual(card.verdict_label.cget("bg"), card.cget("bg"))
        revealed_cell = self.app.state.known_verdicts[0][0]
        self.app.card_buttons[revealed_cell].invoke()
        self.root.update()
        clue_card = self.app.card_buttons[revealed_cell]
        self.assertIn("clue_", clue_card.cget("text"))
        self.assertTrue(self.app.board.card_read_buttons[revealed_cell].winfo_ismapped())
        self.assertTrue(clue_card.clue_sentence.winfo_ismapped())
        self.assertLessEqual(clue_card.clue_sentence.winfo_rooty()
                             + clue_card.clue_sentence.winfo_height(),
                             clue_card.read_button.winfo_rooty())

    def test_five_by_five_cards_keep_headers_professions_and_clue_accessible(self):
        self.assertTrue(self.app.load("puzzle_5x5_mixed.json"))
        self.root.deiconify()
        for geometry in ("1000x780", "1100x800"):
            for dark in (False, True):
                with self.subTest(geometry=geometry, dark=dark):
                    self.root.geometry(geometry)
                    if self.app.dark_mode.get() != dark:
                        self.app.theme_button.invoke()
                    self.root.update()
                    self.assertEqual(len(self.app.card_buttons), 25)
                    for card in self.app.card_buttons.values():
                        self.assertTrue(card._compact)
                        self.assertLessEqual(card.cell_label.winfo_reqwidth()
                                             + card.face_label.winfo_reqwidth(),
                                             card.header.winfo_width())
                        self.assertEqual(card.name_label.winfo_height(),
                                         card.name_label.winfo_reqheight())
                        self.assertEqual(card.profession_label.winfo_height(),
                                         card.profession_label.winfo_reqheight())
                        self.assertEqual(card.verdict_label.winfo_height(),
                                         card.verdict_label.winfo_reqheight())
        self.app.select_clue("clue_A1")
        self.root.geometry("1000x780")
        self.root.update()
        clue_card = self.app.card_buttons["A1"]
        self.assertIn("Exactly 2 Criminals", clue_card.clue_sentence.cget("text"))
        self.assertTrue(clue_card.read_button.winfo_ismapped())
        self.assertLessEqual(clue_card.clue_sentence.winfo_rooty()
                             + clue_card.clue_sentence.winfo_height(),
                             clue_card.read_button.winfo_rooty())
        clue_card.read_button.invoke()
        self.assertIn(format_clue(self.app.state.revealed_clues[0], self.app.state),
                      self.app._clue_detail.get("1.0", "end"))
        self.app._close_clue_popup()
        card = self.app.card_buttons["B1"]
        self.assertTrue(card._compact)
        # Test a larger card without relying on the desktop fitting a 900 px window.
        card.event_generate("<Configure>", width=128, height=140)
        self.assertFalse(card._compact)


class BoardViewTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        # Worker exception tracebacks can keep a destroyed board alive in cycles.
        self.addCleanup(gc.collect)
        self.addCleanup(self.root.destroy)
        self.selected = []
        self.board = BoardView(self.root, on_select=self.selected.append)
        self.board.pack(fill="both", expand=True)
        self.initial = create_session(DATA_DIR / "demo_3x3_chain.json").engine.public_state()
        self.root.update_idletasks()

    def test_public_render_selection_and_rebuild_use_the_same_widget_maps(self):
        buttons, frames = self.board.card_buttons, self.board.card_frames
        for filename, size in (("demo_3x3_chain.json", 3), ("puzzle_4x4_extensions.json", 4),
                               ("demo_3x3_chain.json", 3)):
            with self.subTest(puzzle=filename):
                state = create_session(DATA_DIR / filename).engine.public_state()
                self.board.render(state)
                self.board.paint(state, selected_cell="B1", highlighted_cells=("A1", "B1"), hint_cell="B1")
                self.assertEqual(len(buttons), size ** 2)
                self.assertIs(self.board.card_buttons, buttons)
                self.assertIs(self.board.card_frames, frames)
                self.assertIn("UNKNOWN", buttons["B1"].cget("text"))
                self.assertEqual(buttons["B1"].cget("bg"), "#deedff")
                self.assertEqual(frames["B1"].cget("highlightbackground"), "#173f72")
                self.assertEqual(frames["B1"].cget("bg"), "#b56a00")
                buttons["B1"].invoke()
                last = f"{chr(64 + size)}{size}"
                buttons[last].invoke()
                self.assertEqual(self.selected[-2:], ["B1", last])

    def test_destroy_releases_the_bound_selection_callback(self):
        class SelectionTarget:
            def select(self, _cell):
                pass

        target = SelectionTarget()
        target_ref = ref(target)
        board = BoardView(self.root, on_select=target.select)
        board_ref = ref(board)
        board.render(self.initial)
        del target
        self.assertIsNotNone(target_ref())
        board.destroy()
        self.assertIsNone(target_ref())
        self.assertEqual(board.card_buttons, {})
        self.assertEqual(board.card_frames, {})
        del board
        self.assertIsNone(board_ref())


class EntryPointTests(unittest.TestCase):
    def setUp(self):
        self.main = runpy.run_path(str(MAIN))["main"]

    def test_default_launches_gui_and_returns_success(self):
        with patch("sys.argv", [str(MAIN)]), patch("griductive.gui.app.launch") as launch:
            self.assertEqual(self.main(), 0)
            launch.assert_called_once_with()

    def test_check_imports_real_modules_without_constructing_tk(self):
        output = StringIO()
        with patch("sys.argv", [str(MAIN), "--check"]), redirect_stdout(output), \
             patch("tkinter.Tk", side_effect=AssertionError("--check must not open Tk")), \
             patch("griductive.gui.app.launch", side_effect=AssertionError("--check must not launch")):
            self.assertEqual(self.main(), 0)
        self.assertEqual(output.getvalue(),
                         "OK: 16 modules imported. Import check only; no solver/game execution.\n")

    def test_help_does_not_launch_or_claim_implemented_modules_are_missing(self):
        output = StringIO()
        with patch("sys.argv", [str(MAIN), "--help"]), redirect_stdout(output), \
             patch("griductive.gui.app.launch") as launch, self.assertRaises(SystemExit) as exit:
            self.main()
        self.assertEqual(exit.exception.code, 0)
        self.assertIn("--check", output.getvalue())
        self.assertNotIn("scaffold", output.getvalue())
        launch.assert_not_called()


class GameplayTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = GriductiveApp(self.root)
        # Fault-injection tracebacks can retain GUI objects after the test returns.
        self.addCleanup(gc.collect)
        self.addCleanup(self.app.close)
        errors = self.errors = []
        self.root.report_callback_exception = lambda *args: errors.append(args)
        self.assertTrue(self.app.load("demo_3x3_chain.json"))
        self.root.update_idletasks()

    def pump(self, predicate=None, seconds=8):
        if predicate is None:
            predicate = lambda: not self.app.busy
        end = monotonic() + seconds
        while not predicate() and monotonic() < end:
            self.root.update()
            sleep(0.002)
        self.assertTrue(predicate(), "GUI did not finish the expected action")
        self.assertEqual(self.errors, [])

    def submit(self, cell, verdict):
        self.app.select_cell(cell)
        index = 0 if verdict is Verdict.CRIMINAL else 1
        self.assertFalse(self.app.manual_buttons[index].instate(["disabled"]))
        self.app.manual_buttons[index].invoke()
        self.pump()

    def test_manual_rejections_and_acceptance_from_fresh_game(self):
        cases = (("B1", Verdict.INNOCENT, "CONTRADICTED"),
                 ("C1", Verdict.CRIMINAL, "NOT_PROVABLE"),
                 ("B1", Verdict.CRIMINAL, "ACCEPTED"))
        for cell, verdict, label in cases:
            with self.subTest(label=label):
                self.assertTrue(self.app.restart())
                self.assertIsNone(self.app._verdict_popup)
                before = self.app.state
                buttons = dict(self.app.card_buttons)
                self.submit(cell, verdict)
                self.assertEqual(self.app.feedback.get(), "")
                self.assertEqual(self.app.status_label.winfo_manager(), "")
                self.assertEqual(self.app.summary_label.master.cget("text"), "Deduction trace")
                popup = self.app._verdict_popup
                self.assertEqual(self.app.session.controller.trace.steps, [])
                if label == "ACCEPTED":
                    self.assertIsNone(popup)
                    self.assertEqual(len(self.app.state.revealed_clues), len(before.revealed_clues) + 1)
                    self.assertIn("clue_B1", [clue.id for clue in self.app.state.revealed_clues])
                    self.assertEqual(dict(self.app.state.known_verdicts)[cell], verdict)
                    self.assertIn("clue_B1", self.app.card_buttons[cell].cget("text"))
                    for button in self.app.manual_buttons:
                        self.assertTrue(button.instate(["disabled"]))
                else:
                    self.assertIsNotNone(popup)
                    self.assertEqual(popup.title(), {
                        "CONTRADICTED": "Verdict contradicted",
                        "NOT_PROVABLE": "Not provable yet",
                    }[label])
                    notice = " ".join(widget.cget("text") for widget in popup.winfo_children()[0].winfo_children()
                                      if isinstance(widget, tk.Label))
                    self.assertIn(cell, notice)
                    if label == "CONTRADICTED":
                        self.assertIn("Bea at B1 is Criminal", notice)
                    self.assertEqual(self.app.state, before)
                    self.assertEqual(self.app.session.engine.public_state(), before)
                    self.assertEqual(self.app.card_buttons, buttons)
                    self.assertIn("Face down", self.app.card_buttons[cell].cget("text"))
        self.assertTrue(self.app.load("puzzle_4x4_basic.json"))
        self.assertIsNone(self.app._verdict_popup)

    def test_verdict_notice_closes_with_escape_without_submitting_again(self):
        self.root.deiconify()
        before = self.app.state
        self.submit("B1", Verdict.INNOCENT)
        popup = self.app._verdict_popup
        self.assertIsNotNone(popup)
        self.assertIs(popup.grab_current(), popup)
        popup.event_generate("<Escape>")
        self.root.update()
        self.assertIsNone(self.app._verdict_popup)
        self.assertEqual(self.app.state, before)
        self.assertEqual(self.app.session.controller.trace.steps, [])

    def test_manual_attempts_share_the_displayed_step_sequence(self):
        self.submit("B1", Verdict.INNOCENT)
        self.submit("B1", Verdict.CRIMINAL)
        self.assertIsNone(self.app._verdict_popup)
        log = self.app.trace_text.get("1.0", "end-1c")
        self.assertLess(log.index("Step 1: Manual | B1 | INNOCENT"),
                        log.index("Step 2: Manual | B1 | CRIMINAL"))
        self.assertIn("Result: CONTRADICTED", log)
        self.assertIn("Knowledge base: unchanged", log)
        self.assertIn("New clue: clue_B1", log)
        self.assertIn("Rejection: KB + B1=Innocent → UNSAT", log)
        self.assertIn("Proof: KB + B1=Innocent → UNSAT", log)
        self.assertLess(log.index("Proof: KB + B1=Innocent → UNSAT"),
                        log.index("New clue: clue_B1"))
        self.assertNotIn("Query 1: ENGINE", log)
        self.app.sat_details_button.invoke()
        self.assertIn("Query 1: ENGINE", self.app.trace_text.get("1.0", "end-1c"))
        self.app.sat_details_button.invoke()
        self.assertNotIn("Query 1: ENGINE", self.app.trace_text.get("1.0", "end-1c"))
        self.assertEqual(self.app.session.controller.trace.steps, [])

    def test_submit_captures_cell_and_verdict_and_all_writes_are_on_tk(self):
        entered, release = Event(), Event()
        self.addCleanup(release.set)
        real_submit = self.app.session.engine.submit
        calls, writes = [], []
        owner = get_ident()
        self.app.feedback.trace_add("write", lambda *_: writes.append(get_ident()))

        def slow(cell, verdict):
            calls.append((cell, verdict, get_ident()))
            entered.set()
            if not release.wait(3):
                raise TimeoutError("Test task not released")
            return real_submit(cell, verdict)

        with patch.object(self.app.session.engine, "submit", side_effect=slow):
            self.app.select_cell("B1")
            self.assertTrue(self.app.submit_verdict(Verdict.CRIMINAL))
            self.assertTrue(entered.wait(1))
            self.app.select_cell("C1")
            self.assertFalse(self.app.hint())
            self.assertFalse(self.app.auto_solve())
            self.assertFalse(self.app.restart())
            release.set()
            self.pump()
        self.assertEqual(calls[0][:2], ("B1", Verdict.CRIMINAL))
        self.assertNotEqual(calls[0][2], owner)
        self.assertEqual(set(writes), {owner})
        self.assertEqual(dict(self.app.state.known_verdicts).get("C1"), None)
        self.assertEqual(dict(self.app.state.known_verdicts)["B1"], Verdict.CRIMINAL)

    def test_hint_button_does_not_mutate_public_state_or_trace(self):
        before = self.app.state
        trace = self.app.session.controller.trace
        self.app.solver_buttons[0].invoke()
        self.pump()
        self.assertEqual(self.app.hint_text.get(), "B1 → Criminal")
        self.assertEqual(self.app.hint_banner.winfo_manager(), "grid")
        self.assertEqual(self.app.feedback.get(), "")
        self.assertEqual(self.app.status_label.winfo_manager(), "")
        self.assertIsNot(self.app.status_label.master, self.app.summary_label.master)
        self.assertEqual(self.app.state, before)
        self.assertEqual(self.app.session.engine.public_state(), before)
        self.assertIs(self.app.session.controller.trace, trace)
        self.assertEqual(trace.steps, [])
        button = self.app.card_buttons["B1"]
        self.assertEqual(button.cget("highlightbackground"), "#b56a00")
        self.assertEqual(self.app.card_frames["B1"].cget("highlightbackground"), "#b56a00")
        self.app.select_cell("B1")
        self.assertEqual(self.app.card_frames["B1"].cget("highlightbackground"), "#173f72")
        self.assertEqual(self.app.card_frames["B1"].cget("bg"), "#b56a00")
        self.assertIn("UNKNOWN", button.cget("text"))
        self.submit("C1", Verdict.CRIMINAL)
        self.assertEqual(self.app.hint_text.get(), "B1 → Criminal")
        self.assertEqual(self.app.hint_banner.winfo_manager(), "grid")
        self.app._close_verdict_popup()
        self.submit("B1", Verdict.CRIMINAL)
        self.assertEqual(self.app.hint_banner.winfo_manager(), "")
        self.assertTrue(self.app.hint())
        self.pump()
        self.assertTrue(self.app.hint_text.get().startswith("C1 → "))
        self.assertEqual(len(self.app.state.known_verdicts), 2)
        self.assertEqual(trace.steps, [])

    def test_hint_banner_recolors_and_clears_on_restart_load_and_auto_solve(self):
        self.assertTrue(self.app.hint())
        self.pump()
        self.app.theme_button.invoke()
        self.assertEqual(self.app.hint_banner.cget("bg"), DARK.hint_bg)
        self.assertEqual(self.app.hint_heading.cget("fg"), DARK.warning)
        self.assertEqual(self.app.card_frames["B1"].cget("highlightbackground"),
                         DARK.hint_outline)
        self.assertTrue(self.app.restart())
        self.assertEqual(self.app.hint_banner.winfo_manager(), "")
        self.assertEqual(self.app.hint_text.get(), "")
        self.assertTrue(self.app.hint())
        self.pump()
        self.assertTrue(self.app.load("puzzle_4x4_basic.json"))
        self.assertEqual(self.app.hint_banner.winfo_manager(), "")
        self.assertTrue(self.app.hint())
        self.pump()
        self.assertEqual(self.app.hint_text.get(), "B1 → Criminal")
        self.assertTrue(self.app.auto_solve())
        self.assertEqual(self.app.hint_banner.winfo_manager(), "")
        self.pump()

    def test_auto_reveal_order_terminal_and_ui_updates_between_jobs(self):
        renders = []
        original = self.app.render

        def record(state):
            renders.append((len(state.known_verdicts), get_ident()))
            original(state)

        with patch.object(self.app, "render", side_effect=record):
            self.app.solver_buttons[1].invoke()
            self.pump()
        trace = self.app.session.controller.trace
        self.assertEqual([step.cell for step in trace.steps],
                         ["B1", "C1", "A2", "B2", "C2", "A3", "B3", "C3"])
        self.assertEqual([count for count, _ in renders], list(range(2, 10)) + [9])
        self.assertEqual({thread for _, thread in renders}, {get_ident()})
        self.assertEqual(trace.outcome, RunOutcome.SOLVED)
        self.assertIn("SOLVED", self.app.feedback.get())
        self.assertIn("SOLVED", self.app.summary.get())
        self.assertEqual(len(self.app.state.revealed_clues), 9)
        self.assertFalse(self.app.auto_running)
        self.assertTrue(self.app.hint())
        self.pump()
        self.assertIn("SOLVED", self.app.feedback.get())
        self.assertEqual(len(trace.steps), 8)

    def test_summary_tracks_public_reveals_and_current_trace(self):
        self.assertEqual(self.app.summary.get(),
                         "Summary: Not finished | Revealed 1/9 | Agent steps 0 | Auto Solve SAT queries 0")
        self.submit("B1", Verdict.CRIMINAL)
        self.assertIn("Revealed 2/9 | Agent steps 0 | Auto Solve SAT queries 0", self.app.summary.get())
        self.assertTrue(self.app.hint())
        self.pump()
        self.assertIn("Revealed 2/9 | Agent steps 0 | Auto Solve SAT queries 0", self.app.summary.get())
        self.assertTrue(self.app.auto_solve())
        self.pump()
        trace = self.app.session.controller.trace
        queries = sum(len(step.queries) for step in trace.steps) + len(trace.final_queries)
        self.assertEqual(self.app.summary.get(),
                         f"Summary: SOLVED | Revealed 9/9 | Agent steps 7 | Auto Solve SAT queries {queries}")
        self.assertTrue(self.app.restart())
        self.assertEqual(self.app.summary.get(),
                         "Summary: Not finished | Revealed 1/9 | Agent steps 0 | Auto Solve SAT queries 0")

    def test_solver_metrics_exclude_manual_and_hint_and_reset(self):
        empty = "Run Auto Solve to see metrics."
        self.assertEqual(self.app.metrics_status.get(), empty)
        self.assertEqual(self.app.metrics_grid.winfo_manager(), "")
        self.submit("B1", Verdict.CRIMINAL)
        self.assertEqual(self.app.metrics_status.get(), empty)
        self.assertTrue(self.app.hint())
        self.pump()
        self.assertEqual(self.app.metrics_status.get(), empty)
        self.assertTrue(self.app.auto_solve())
        self.assertEqual(self.app.metrics_status.get(), "Auto Solve running…")
        self.pump()
        trace = self.app.session.controller.trace
        queries = [query for step in trace.steps for query in step.queries]
        queries.extend(trace.final_queries)
        self.assertEqual(self.app.metrics_status.get(), "Last Auto Solve: SOLVED")
        self.assertEqual(self.app.metrics_grid.winfo_manager(), "grid")
        self.assertEqual(self.app.metrics_status_label.master.cget("text"), "Solver Metrics")
        cells = self.app.metrics_grid.winfo_children()
        self.assertEqual([(int(cell.grid_info()["row"]), int(cell.grid_info()["column"]))
                          for cell in cells],
                         [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2)])
        values = {name: var.get() for name, var in self.app.metrics_values.items()}
        self.assertEqual(values, {
            "Agent steps": "7", "SAT calls": str(len(queries)),
            "Total SAT time": f"{sum(q.stats.runtime_seconds for q in queries) * 1000:.3f} ms",
            "Decisions": str(sum(q.stats.decisions for q in queries)),
            "Propagations": str(sum(q.stats.propagations for q in queries)),
            "Backtracks": str(sum(q.stats.backtracks for q in queries)),
        })
        self.assertTrue(self.app.auto_solve())
        self.assertEqual(self.app.metrics_status.get(), "Auto Solve running…")
        self.assertEqual(self.app.metrics_grid.winfo_manager(), "")
        self.pump()
        self.assertEqual(self.app.metrics_status.get(), "Last Auto Solve: SOLVED")
        self.assertEqual(self.app.metrics_values["Agent steps"].get(), "0")
        self.assertTrue(self.app.restart())
        self.assertEqual(self.app.metrics_status.get(), empty)
        self.assertEqual(self.app.metrics_grid.winfo_manager(), "")

    def test_sidebar_orders_controls_benchmark_and_visible_trace(self):
        self.root.deiconify()
        self.root.geometry("1000x780")
        self.root.update()
        panels = (self.app.manual_buttons[0].master,
                  self.app.solver_buttons[0].master,
                  self.app.metrics_status_label.master,
                  self.app.summary_label.master)
        self.assertEqual([int(panel.grid_info()["row"]) for panel in panels], [0, 1, 2, 3])
        self.assertTrue(all(panel.master is panels[0].master for panel in panels))
        self.assertTrue(self.app.trace_text.winfo_ismapped())
        self.assertTrue(self.app.trace_scroll.winfo_ismapped())
        self.assertLess(self.app.trace_text.winfo_rooty(),
                        self.root.winfo_rooty() + self.root.winfo_height())
        self.assertTrue(self.app.manual_buttons[0].winfo_ismapped())
        self.assertTrue(self.app.summary_label.winfo_ismapped())

    def test_auto_after_manual_starts_trace_at_current_public_state(self):
        self.submit("B1", Verdict.CRIMINAL)
        current = self.app.state
        self.assertTrue(self.app.auto_solve())
        self.pump()
        trace = self.app.session.controller.trace
        self.assertEqual(trace.initial_state, current)
        self.assertEqual([step.cell for step in trace.steps],
                         ["C1", "A2", "B2", "C2", "A3", "B3", "C3"])
        self.assertEqual(trace.outcome, RunOutcome.SOLVED)
        log = self.app.trace_text.get("1.0", "end-1c")
        self.assertLess(log.index("Step 1: Manual | B1 | CRIMINAL"),
                        log.index("Step 2: Auto Solve | C1 | CRIMINAL"))
        self.assertIn("Auto Solve outcome: SOLVED", log)
        self.assertTrue(self.app.restart())
        self.assertEqual(len(self.app.state.known_verdicts), 1)
        self.assertEqual(self.app.session.controller.trace.steps, [])
        self.assertIsNone(self.app._hint_cell)

    def test_real_four_by_four_auto_solve(self):
        for name in ("puzzle_4x4_basic.json", "puzzle_4x4_extensions.json", "puzzle_4x4_mixed.json"):
            with self.subTest(puzzle=name):
                self.assertTrue(self.app.load(name))
                initial = len(self.app.state.known_verdicts)
                self.assertTrue(self.app.auto_solve())
                self.pump(seconds=15)
                trace = self.app.session.controller.trace
                self.assertEqual(trace.outcome, RunOutcome.SOLVED)
                self.assertEqual(len(trace.steps), 16 - initial)
                self.assertEqual(len(self.app.state.known_verdicts), 16)

    def test_entire_auto_sequence_guards_gaps_between_workers(self):
        checked = []
        original = self.app.render

        def check_gap():
            self.assertTrue(self.app.busy)
            self.assertFalse(self.app.jobs.busy)
            for button in self.app.manual_buttons + self.app.solver_buttons:
                self.assertTrue(button.instate(["disabled"]))
            self.assertFalse(self.app.submit_verdict(Verdict.CRIMINAL))
            self.assertFalse(self.app.hint())
            self.assertFalse(self.app.auto_solve())
            self.assertFalse(self.app.restart())
            self.assertFalse(self.app.load("puzzle_4x4_basic.json"))
            self.assertFalse(self.app.start_controller_session())
            self.assertFalse(self.app.start_operation(lambda _session: None, lambda _value: None))
            checked.append(True)

        def record(state):
            original(state)
            if len(state.known_verdicts) == 2:
                self.root.after(0, check_gap)

        self.app.select_cell("C1")
        with patch.object(self.app, "render", side_effect=record):
            self.assertTrue(self.app.auto_solve())
            self.pump()
        self.assertEqual(checked, [True])
        self.assertEqual(self.app.session.controller.trace.outcome, RunOutcome.SOLVED)

    def test_invalidated_gap_cannot_continue_into_loaded_session(self):
        original = self.app.render
        marker = []
        stale_runs = []

        def replace_session():
            stale_runs.append(self.app._auto_run)
            self.app.invalidate_session()
            self.assertFalse(self.app.auto_running)
            self.assertTrue(self.app.load("puzzle_4x4_basic.json"))
            self.app.feedback.set("New session feedback")
            self.root.after(300, lambda: marker.append(True))

        def record(state):
            original(state)
            if self.app.auto_running and len(state.known_verdicts) == 2:
                self.root.after(0, replace_session)

        with patch.object(self.app, "render", side_effect=record):
            self.assertTrue(self.app.auto_solve())
            self.pump(lambda: bool(marker))
        self.assertEqual(self.app.state.size, 4)
        self.assertEqual(len(self.app.state.known_verdicts), 1)
        self.assertEqual(self.app.feedback.get(), "New session feedback")
        self.assertEqual(self.app.session.controller.trace.steps, [])
        self.assertFalse(self.app._advance_auto(stale_runs[0]))
        self.assertEqual(self.app.feedback.get(), "New session feedback")

    def install_terminal_fixture(self, inconsistent):
        state = replace(self.app.state, revealed_clues=())
        if inconsistent:
            state = replace(state, revealed_clues=(Clue("public_conflict", ClueType.FACT,
                            people=("A1",), status=Verdict.CRIMINAL),))
        game = PublicFixtureGame(state)
        controller = GameController(game, LogicAgent(), puzzle_id="public-terminal-test")
        self.app.session = replace(self.app.session, engine=game, controller=controller)
        self.app.render(state)
        return state

    def test_real_agent_terminal_stuck_and_inconsistent_for_hint_and_auto(self):
        for inconsistent, label in ((False, "STUCK"), (True, "INCONSISTENT")):
            with self.subTest(label=label):
                self.assertTrue(self.app.load("demo_3x3_chain.json"))
                state = self.install_terminal_fixture(inconsistent)
                self.assertTrue(self.app.hint())
                self.pump()
                self.assertIn(label, self.app.feedback.get())
                self.assertEqual(self.app.state, state)
                self.assertEqual(self.app.session.controller.trace.steps, [])
                self.assertTrue(self.app.auto_solve())
                self.pump()
                self.assertIn(label, self.app.feedback.get())
                self.assertEqual(self.app.state, state)
                self.assertEqual(self.app.session.controller.trace.outcome.value, label)
                self.assertEqual(self.app.session.controller.trace.steps, [])
                self.assertIn("UNKNOWN", self.app.card_buttons["B1"].cget("text"))

    def test_manual_inconsistent_popup_and_invalid_selection(self):
        self.assertFalse(self.app.submit_verdict(Verdict.CRIMINAL))
        self.app.select_cell("A1")
        self.assertFalse(self.app.submit_verdict(Verdict.CRIMINAL))
        from griductive.game.models import SubmissionResult, SubmissionStatus
        before = self.app.state
        # Fault-injected public response only, confined to this test.
        with patch.object(self.app.session.engine, "submit", return_value=SubmissionResult(SubmissionStatus.INCONSISTENT)):
            self.submit("B1", Verdict.CRIMINAL)
        self.assertEqual(self.app.feedback.get(), "")
        self.assertEqual(self.app._verdict_popup.title(), "Knowledge base inconsistent")
        self.assertEqual(self.app.state, before)

    def test_action_faults_are_safe_and_auto_stops_on_error(self):
        errors = ((InvalidActionError("secret data"), "Invalid action"),
                  (SolverTimeoutError(SolverStats()), "TIMEOUT"),
                  (RuntimeError("secret data"), "ERROR"))
        for error, label in errors:
            for action in ("manual", "hint", "auto"):
                with self.subTest(action=action, error=type(error).__name__):
                    self.assertTrue(self.app.load("demo_3x3_chain.json"))
                    before = self.app.state
                    if action == "manual":
                        target, name = self.app.session.engine, "submit"
                    else:
                        target, name = self.app.session.controller, "hint" if action == "hint" else "iter_solve"
                    # Fault injection belongs exclusively to tests; production has no fallback.
                    if action == "auto":
                        def fail_iterator():
                            raise error
                            yield
                        mocked = patch.object(target, name, side_effect=lambda: fail_iterator())
                    else:
                        mocked = patch.object(target, name, side_effect=error)
                    with mocked:
                        if action == "manual":
                            self.submit("B1", Verdict.CRIMINAL)
                        else:
                            self.assertTrue(self.app.hint() if action == "hint" else self.app.auto_solve())
                            self.pump()
                    self.assertIn(label, self.app.feedback.get())
                    self.assertNotIn("secret data", self.app.feedback.get())
                    self.assertFalse(self.app.auto_running)
                    self.assertEqual(self.app.state, before)
                    self.assertFalse(self.app.restart_button.instate(["disabled"]))

    def test_close_during_auto_gap_cancels_continuation(self):
        closed = []
        original = self.app.render
        controller = self.app.session.controller

        def close():
            self.app.close()
            closed.append(True)

        def record(state):
            original(state)
            if len(state.known_verdicts) == 2:
                self.root.after(0, close)

        with patch.object(self.app, "render", side_effect=record):
            self.assertTrue(self.app.auto_solve())
            self.pump(lambda: bool(closed))
        self.root.update()
        self.assertEqual(len(controller.trace.steps), 1)
        self.assertFalse(self.app.auto_running)
        self.assertEqual(self.errors, [])

    def test_inflight_retired_auto_result_cannot_overwrite_a_new_session(self):
        entered, release = Event(), Event()
        self.addCleanup(release.set)
        controller = self.app.session.controller
        real_iterator = controller.iter_solve

        def slow_iterator():
            stream = real_iterator()
            entered.set()
            if not release.wait(3):
                raise TimeoutError("Test task not released")
            yield next(stream)
            raise AssertionError("Retired sequence must never request another move")

        with patch.object(controller, "iter_solve", side_effect=slow_iterator):
            self.assertTrue(self.app.auto_solve())
            self.assertTrue(entered.wait(1))
            self.app.invalidate_session()
            self.assertFalse(self.app.load("puzzle_4x4_basic.json"))
            self.app.feedback.set("Retired computation must not replace this")
            release.set()
            self.pump()
        self.assertEqual(self.app.feedback.get(), "Retired computation must not replace this")
        self.assertEqual(len(controller.trace.steps), 1)
        self.assertTrue(self.app.load("puzzle_4x4_basic.json"))
        state = self.app.state
        marker = []
        self.root.after(300, lambda: marker.append(True))
        self.pump(lambda: bool(marker))
        self.assertEqual(self.app.state, state)
        self.assertEqual(self.app.session.controller.trace.steps, [])

    def test_close_during_active_auto_job_has_no_late_continuation(self):
        entered, release, finished = Event(), Event(), Event()
        self.addCleanup(release.set)
        controller = self.app.session.controller
        real_iterator = controller.iter_solve

        def slow_iterator():
            stream = real_iterator()
            entered.set()
            try:
                if not release.wait(3):
                    raise TimeoutError("Test task not released")
                decision = next(stream)
            finally:
                finished.set()
            yield decision
            raise AssertionError("Closed sequence must never request another move")

        with patch.object(controller, "iter_solve", side_effect=slow_iterator):
            self.assertTrue(self.app.auto_solve())
            self.assertTrue(entered.wait(1))
            self.app.close()
            release.set()
            self.assertTrue(finished.wait(1))
        self.root.update()
        self.assertFalse(self.app.auto_running)
        self.assertFalse(self.app.auto_solve())
        self.assertEqual(len(controller.trace.steps), 1)
        self.assertEqual(self.errors, [])


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = GriductiveApp(self.root)
        # Collect exception/mock cycles on Tk's thread after closing the window.
        self.addCleanup(gc.collect)
        self.addCleanup(self.app.close)
        errors = self.errors = []
        self.root.report_callback_exception = lambda *args: errors.append(args)
        self.assertTrue(self.app.load("demo_3x3_chain.json"))
        self.root.update_idletasks()

    def pump(self, predicate=None):
        predicate = predicate or (lambda: not self.app.busy)
        deadline = monotonic() + 15
        while not predicate() and monotonic() < deadline:
            self.root.update()
            sleep(.002)
        self.assertTrue(predicate(), "GUI action did not finish")
        self.assertEqual(self.errors, [])

    def log(self):
        return self.app.trace_text.get("1.0", "end-1c")

    def test_six_real_puzzles_through_gui_auto_and_public_clue_cards(self):
        paths = sorted(DATA_DIR.glob("*.json"))
        self.assertGreaterEqual(len(paths), 6)
        kinds, regions, sizes = set(), set(), set()
        self.root.deiconify()
        original = self.app.render
        snapshots = []

        def inspect_public(state):
            original(state)
            snapshots.append(len(state.known_verdicts))
            for clue in state.revealed_clues:
                kinds.add(clue.kind)
                if clue.region:
                    regions.add(clue.region.kind)
                self.app.select_clue(clue.id)
                expected = resolve_region(clue.region, state.size) if clue.region else clue.people
                self.assertEqual(self.app.highlighted_cells, expected)
                self.assertIn(clue.id, self.app.card_buttons[self.app.flipped_cell].cget("text"))

        for path in paths:
            with self.subTest(puzzle=path.name):
                self.app.path.set(str(path))
                self.app.load_button.invoke()
                initial = self.app.state
                sizes.add(initial.size)
                snapshots.clear()
                with patch.object(self.app, "render", side_effect=inspect_public):
                    self.app.solver_buttons[1].invoke()
                    self.pump()
                trace = self.app.session.controller.trace
                self.assertEqual(trace.outcome.value, "SOLVED")
                total = initial.size ** 2
                self.assertEqual(snapshots, list(range(len(initial.known_verdicts) + 1, total + 1)) + [total])
                self.assertEqual(len(trace.steps), total - len(initial.known_verdicts))
                self.assertIn("Auto Solve outcome: SOLVED", self.log())
                self.assertIn(f"Final SAT queries: {len(trace.final_queries)}", self.log())
                self.assertEqual(len(self.app._trace_events), len(trace.steps) + 1)
                before = trace.to_dict()
                with patch.object(LogicAgent, "next_move", side_effect=AssertionError("Presentation must not run SAT")):
                    displayed = self.log()
                    self.app._update_trace()
                    self.assertEqual(displayed, self.log())
                self.assertEqual(trace.to_dict(), before)
                self.app.restart_button.invoke()
                self.assertEqual(self.app.state, initial)
                self.assertEqual(self.app.session.controller.trace.steps, [])
                self.assertNotIn("Step 1:", self.log())
        self.assertEqual(sizes, {3, 4, 5})
        self.assertEqual(kinds, set(ClueType))
        self.assertEqual(regions, set(RegionType))

    def test_export_json_matches_public_controller_trace_and_step_queries(self):
        self.app.select_cell("B1")
        self.app.manual_buttons[0].invoke()
        self.pump()
        self.app.solver_buttons[0].invoke()
        self.pump()
        self.assertEqual(self.app.session.controller.trace.steps, [])
        self.app.solver_buttons[1].invoke()
        self.pump()
        trace = self.app.session.controller.trace
        before = trace.to_dict()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "new" / "nested" / "trace.json"
            with patch("griductive.gui.app.filedialog.asksaveasfilename", return_value=str(path)), \
                 patch.object(self.app.session.controller, "export_trace", wraps=self.app.session.controller.export_trace) as export:
                self.app.export_button.invoke()
                export.assert_called_once_with(path)
            data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data, json.loads(json.dumps(before)))
        self.assertEqual(data["outcome"], "SOLVED")
        self.assertEqual(len(data["steps"]), 7)
        self.assertEqual(data["steps"][0]["cell"], "C1")
        self.assertEqual(set(data), {"schema_version", "puzzle_id", "variable_map", "initial_state", "steps", "final_queries", "outcome"})
        self.assertIn("Step 1: Manual | B1 | CRIMINAL", self.log())
        for displayed_step, step in enumerate(data["steps"], 2):
            self.assertTrue(step["active_clue_ids"])
            self.assertEqual(step["revealed_clue"]["id"], step["revealed_clue_id"])
            self.assertIn(step["revealed_clue_id"], self.log())
            self.assertTrue(step["queries"])
            self.assertIn(f"Step {displayed_step}: Auto Solve | {step['cell']} | {step['verdict']}", self.log())
            self.assertIn("Active public clues: " + ", ".join(step["active_clue_ids"]), self.log())
        for query in [q for step in data["steps"] for q in step["queries"]] + data["final_queries"]:
            self.assertIn(query["caller"], {"AGENT", "ENGINE"})
            self.assertIn(query["outcome"], {"SAT", "UNSAT", "TIMEOUT"})
            self.assertIsInstance(query["assumptions"], list)
            self.assertEqual(set(query["stats"]), {"decisions", "propagations", "backtracks", "runtime_seconds"})
        self.assertIn("Export successful", self.app.feedback.get())
        self.assertEqual(trace.to_dict(), before)

    def test_cancel_and_export_failure_preserve_game_and_remain_usable(self):
        state, session = self.app.state, self.app.session
        with patch("griductive.gui.app.filedialog.asksaveasfilename", return_value=""):
            self.assertFalse(self.app.export_trace())
        self.assertIn("Export cancelled", self.app.feedback.get())
        with patch("griductive.gui.app.filedialog.asksaveasfilename", side_effect=tk.TclError("private text")):
            self.assertFalse(self.app.export_trace())
        self.assertIn("Export failed", self.app.feedback.get())
        self.assertNotIn("private text", self.app.feedback.get())
        with TemporaryDirectory() as directory:
            parent = Path(directory) / "file"
            parent.write_text("Keep this file", encoding="utf-8")
            with patch("griductive.gui.app.filedialog.asksaveasfilename", return_value=str(parent / "trace.json")):
                self.assertFalse(self.app.export_trace())
            self.assertIn("Export failed", self.app.feedback.get())
            self.assertEqual(parent.read_text(encoding="utf-8"), "Keep this file")
        with patch("griductive.gui.app.filedialog.asksaveasfilename", return_value="unused.json"), \
             patch.object(session.controller, "export_trace", side_effect=OSError("private data")):
            self.assertFalse(self.app.export_trace())
        self.assertNotIn("private data", self.app.feedback.get())
        self.assertIs(self.app.session, session)
        self.assertEqual(self.app.state, state)
        self.assertTrue(self.app.hint())
        self.pump()
        self.assertEqual(self.app.hint_text.get(), "B1 → Criminal")
        self.assertEqual(self.app.feedback.get(), "")

    def test_export_guard_during_worker_and_auto_gap(self):
        release = Event()
        self.addCleanup(release.set)
        with patch("griductive.gui.app.filedialog.asksaveasfilename") as dialog:
            self.assertTrue(self.app.start_operation(lambda _session: release.wait(3), lambda _value: None))
            self.assertTrue(self.app.export_button.instate(["disabled"]))
            self.assertFalse(self.app.export_trace())
            release.set()
            self.pump()
            with patch("griductive.gui.app.AUTO_ADVANCE_MS", 2000):
                self.assertTrue(self.app.auto_solve())
                self.pump(lambda: self.app.auto_running and not self.app.jobs.busy)
                self.assertTrue(self.app.export_button.instate(["disabled"]))
                self.assertFalse(self.app.export_trace())
                self.app.invalidate_session()
            dialog.assert_not_called()
        self.assertFalse(self.app.export_button.instate(["disabled"]))

    def test_save_dialog_rechecks_session_and_close_before_writing(self):
        controller = self.app.session.controller
        for action in (self.app.restart, self.app.close):
            with patch("griductive.gui.app.filedialog.asksaveasfilename", side_effect=lambda **_kwargs: (action(), "unused.json")[1]), \
                 patch.object(controller, "export_trace") as export:
                self.assertFalse(self.app.export_trace())
                export.assert_not_called()

    def test_zero_step_terminal_queries_and_unknown_remain_distinct(self):
        for inconsistent, outcome in ((False, "STUCK"), (True, "INCONSISTENT")):
            self.assertTrue(self.app.load("demo_3x3_chain.json"))
            state = replace(self.app.state, revealed_clues=())
            if inconsistent:
                state = replace(state, revealed_clues=(Clue("public_conflict", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL),))
            game = PublicFixtureGame(state)
            controller = GameController(game, LogicAgent(), puzzle_id="public-terminal-test")
            self.app.session = replace(self.app.session, engine=game, controller=controller)
            self.app.render(state)
            self.assertTrue(self.app.auto_solve())
            self.pump()
            self.assertEqual(controller.trace.steps, [])
            self.assertTrue(controller.trace.final_queries)
            self.assertIn(f"Auto Solve outcome: {outcome}", self.log())
            self.assertIn(f"Final SAT queries: {len(controller.trace.final_queries)}", self.log())
            self.assertNotIn("Query 1: AGENT", self.log())
            self.app.sat_details_button.invoke()
            self.assertIn("Query 1: AGENT", self.log())
            self.app.sat_details_button.invoke()
            self.assertIn("UNKNOWN", self.app.card_buttons["B1"].cget("text"))
            self.assertIn(outcome, self.app.summary.get())
            with TemporaryDirectory() as directory:
                path = Path(directory) / "terminal.json"
                with patch("griductive.gui.app.filedialog.asksaveasfilename", return_value=str(path)):
                    self.assertTrue(self.app.export_trace())
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(data["outcome"], outcome)
                self.assertEqual(data["steps"], [])
                self.assertEqual(len(data["final_queries"]), len(controller.trace.final_queries))
                self.assertIn(data["final_queries"][0]["outcome"], {"SAT", "UNSAT"})

    def test_timeout_records_timeout_query_without_reveal_or_unsat(self):
        query = SatQuery(QueryCaller.AGENT, (2,), QueryOutcome.TIMEOUT, SolverStats(decisions=3))
        before = self.app.state
        with patch.object(LogicAgent, "next_move", side_effect=SolverTimeoutError(query.stats, queries=(query,))):
            self.assertTrue(self.app.auto_solve())
            self.pump()
        self.assertEqual(self.app.state, before)
        self.assertEqual(self.app.session.controller.trace.steps, [])
        self.assertIn("Auto Solve outcome: TIMEOUT", self.log())
        self.assertEqual(self.app.metrics_status.get(), "Last Auto Solve: TIMEOUT")
        self.assertEqual(self.app.metrics_values["SAT calls"].get(), "1")
        self.assertEqual(self.app.metrics_values["Decisions"].get(), "3")
        self.assertIn("SAT query timed out: B1=Criminal", self.log())
        self.assertNotIn("UNSAT", self.log())
        self.assertIn("TIMEOUT", self.app.summary.get())

    def test_controller_error_is_distinct_and_bad_load_preserves_trace(self):
        with patch.object(LogicAgent, "next_move", side_effect=RuntimeError("private text")):
            self.assertTrue(self.app.auto_solve())
            self.pump()
        self.assertIn("Auto Solve outcome: ERROR", self.log())
        self.assertNotIn("private text", self.log() + self.app.feedback.get())
        before = self.log(), self.app.state, self.app.session, self.app.generation
        self.assertFalse(self.app.load("missing-p1-review.json"))
        self.assertEqual((self.log(), self.app.state, self.app.session, self.app.generation), before)

    def test_long_trace_scrolls_and_restart_resets_terminal_content(self):
        self.root.deiconify()
        self.root.geometry("1000x860")
        self.assertTrue(self.app.auto_solve())
        self.pump()
        self.root.update()
        self.assertLess(self.app.trace_text.yview()[1], 1)
        self.app.trace_text.yview_moveto(1)
        self.root.update()
        self.assertGreater(self.app.trace_text.yview()[0], 0)
        self.assertTrue(self.app.trace_scroll.winfo_ismapped())
        self.app.restart_button.invoke()
        self.assertIn("Initial public clues:", self.log())
        self.assertNotIn("Auto Solve outcome:", self.log())
        self.assertNotIn("Step 1:", self.log())

    def test_real_long_clue_card_and_log_at_practical_sizes(self):
        self.assertTrue(self.app.load("puzzle_4x4_extensions.json"))
        self.root.deiconify()
        self.app.solver_buttons[1].invoke()
        self.pump()
        clue = max(self.app.state.revealed_clues, key=lambda clue: len(format_clue(clue, self.app.state)))
        self.app.select_clue(clue.id)
        self.app.select_cell("D4")
        for geometry in ("1000x900", "1100x950"):
            with self.subTest(geometry=geometry):
                self.root.geometry(geometry)
                self.root.update()
                for widget in (self.app.board.card_read_buttons[self.app.flipped_cell],
                               self.app.manual_buttons[1],
                               self.app.trace_text, self.app.export_button):
                    self.assertTrue(widget.winfo_ismapped())
                    self.assertLessEqual(widget.winfo_rooty() + widget.winfo_height(),
                                         self.root.winfo_rooty() + self.root.winfo_height())
                self.assertIn(clue.id, self.app.card_buttons[self.app.flipped_cell].cget("text"))
                self.app.board.card_read_buttons[self.app.flipped_cell].invoke()
                detail = next(widget for widget in self.app._clue_popup.winfo_children()[0].winfo_children()
                              if isinstance(widget, tk.Text))
                self.assertIn(format_clue(clue, self.app.state), detail.get("1.0", "end"))
                self.app._close_clue_popup()
                self.app.trace_text.yview_moveto(1)
                self.root.update()
                self.assertGreater(self.app.trace_text.yview()[0], 0)


if __name__ == "__main__":
    unittest.main()
