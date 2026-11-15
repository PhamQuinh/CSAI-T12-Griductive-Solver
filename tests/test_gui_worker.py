"""P0-04 infrastructure tests. Slow tasks here are never production solvers."""

from concurrent.futures import ThreadPoolExecutor
import gc
from threading import Event, get_ident
from time import monotonic, sleep
import tkinter as tk
import unittest
from unittest.mock import patch

from griductive.core.errors import InvalidActionError, SolverTimeoutError
from griductive.gui.app import GriductiveApp
from griductive.gui.board_view import BoardView
from griductive.gui.session import DATA_DIR, create_session
from griductive.sat.dpll import SolverStats


class GuiWorkerTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = GriductiveApp(self.root)
        # Release fault-injection traceback cycles on the Tk owner thread.
        self.addCleanup(gc.collect)
        self.addCleanup(self.app.close)
        self.assertTrue(self.app.load("demo_3x3_chain.json"))
        self.root.update_idletasks()
        errors = self.tk_errors = []
        self.root.report_callback_exception = lambda *args: errors.append(args)

    def pump_until(self, predicate, seconds=3):
        deadline = monotonic() + seconds
        while not predicate() and monotonic() < deadline:
            self.root.update()
            sleep(0.002)
        self.assertTrue(predicate(), "Tk event loop did not reach the expected state")
        self.assertEqual(self.tk_errors, [])

    def blocked_operation(self, *, error=None):
        entered, release = Event(), Event()
        self.addCleanup(release.set)

        def operation(session):
            entered.set()
            if not release.wait(3):
                raise TimeoutError("Test task was not released")
            if error is not None:
                raise error
            return session.engine.public_state()

        return operation, entered, release

    def assert_milestone_controls_disabled(self):
        for button in self.app.manual_buttons:
            unavailable = (self.app.busy or self.app.selected_cell is None
                           or self.app.selected_cell in dict(self.app.state.known_verdicts))
            self.assertEqual(button.instate(["disabled"]), unavailable)
        for button in self.app.solver_buttons:
            self.assertEqual(button.instate(["disabled"]), self.app.busy)

    def test_slow_job_responsive_main_thread_delivery_and_single_job_guards(self):
        app = self.app
        owner = get_ident()
        operation, entered, release = self.blocked_operation()
        threads, writes, delivered, heartbeats = [], [], [], []
        pulse_timer = [None]
        self.addCleanup(lambda: self.root.after_cancel(pulse_timer[0]) if pulse_timer[0] else None)
        app.feedback.trace_add("write", lambda *_: writes.append(get_ident()))
        app.activity.trace_add("write", lambda *_: writes.append(get_ident()))

        def slow(session):
            threads.append(get_ident())
            return operation(session)

        def pulse():
            heartbeats.append(get_ident())
            if app.busy:
                pulse_timer[0] = self.root.after(5, pulse)

        initial = app.state
        session, generation = app.session, app.generation
        self.assertTrue(app.start_operation(slow, lambda state: delivered.append((state, get_ident())),
                                            description="Infrastructure test"))
        self.assertTrue(entered.wait(1))
        self.assertTrue(app.busy)
        self.assertIn("Busy", app.feedback.get())
        for widget in (app.load_button, app.restart_button, app.browse_button, app.path_entry):
            self.assertTrue(widget.instate(["disabled"]))
        self.assert_milestone_controls_disabled()
        with patch("griductive.gui.app.create_session") as create, patch("griductive.gui.app.filedialog.askopenfilename") as dialog:
            self.assertFalse(app.start_operation(slow, delivered.append))
            self.assertFalse(app.load("puzzle_4x4_basic.json"))
            self.assertFalse(app.restart())
            self.assertFalse(app.start_controller_session())
            app.browse()
            create.assert_not_called()
            dialog.assert_not_called()
        self.root.after(0, pulse)
        self.pump_until(lambda: len(heartbeats) >= 4)
        app.select_cell("B1")
        self.assertEqual(app.selected_cell, "B1")
        self.assertEqual(delivered, [])
        self.assertIs(app.session, session)
        self.assertEqual(app.generation, generation)
        release.set()
        self.pump_until(lambda: not app.busy)
        self.assertEqual(delivered, [(initial, owner)])
        self.assertEqual(len(threads), 1)
        self.assertNotEqual(threads[0], owner)
        self.assertEqual(set(writes + heartbeats), {owner})
        self.assertEqual(app.activity.get(), "Idle")
        self.assertFalse(app.load_button.instate(["disabled"]))
        self.assertFalse(app.restart_button.instate(["disabled"]))
        self.assert_milestone_controls_disabled()

    def test_exception_and_timeout_are_delivered_without_private_text(self):
        for error, label in ((RuntimeError("private clue details"), "ERROR"),
                             (SolverTimeoutError(SolverStats()), "TIMEOUT")):
            with self.subTest(error=type(error).__name__):
                errors, values = [], []
                owner = get_ident()

                def fail(_session):
                    raise error

                self.assertTrue(self.app.start_operation(fail, values.append,
                                  on_error=lambda caught: errors.append((caught, get_ident()))))
                self.pump_until(lambda: not self.app.busy)
                self.assertEqual(errors, [(error, owner)])
                self.assertEqual(values, [])
                self.assertIn(label, self.app.feedback.get())
                self.assertNotIn("private clue details", self.app.feedback.get())
                self.assert_milestone_controls_disabled()
                self.assertTrue(self.app.restart())

    def test_stale_success_and_error_cannot_write_current_view(self):
        for error in (None, RuntimeError("old failure")):
            with self.subTest(error=error):
                operation, entered, release = self.blocked_operation(error=error)
                values, errors = [], []
                self.assertTrue(self.app.start_operation(operation, values.append, on_error=errors.append))
                self.assertTrue(entered.wait(1))
                old = self.app.generation
                self.assertGreater(self.app.invalidate_session(), old)
                # Invalidation does not interrupt a backend mutation: keep guards until settled.
                self.assertFalse(self.app.restart())
                self.app.feedback.set("Current generation feedback")
                self.app.select_cell("C2")
                self.app.select_clue("clue_A1")
                before = (self.app.state, self.app.selected_cell, self.app.highlighted_cells,
                          self.app.clue_text.get(), self.app.progress.get())
                release.set()
                self.pump_until(lambda: not self.app.busy)
                self.assertEqual(values, [])
                self.assertEqual(errors, [])
                self.assertEqual(self.app.feedback.get(), "Current generation feedback")
                self.assertEqual(before, (self.app.state, self.app.selected_cell, self.app.highlighted_cells,
                                         self.app.clue_text.get(), self.app.progress.get()))
                self.assertTrue(self.app.load("puzzle_4x4_basic.json"))

    def test_generation_load_failure_restart_trace_and_iterator_retirement(self):
        app = self.app
        generation = app.generation
        # Bind without consuming. Even the old controller must never be resumed after Load.
        stream = app.bind_session_iterator(app.session.controller.iter_solve())
        old_controller = app.session.controller
        self.assertFalse(app.load("missing-worker-test.json"))
        self.assertEqual(app.generation, generation)
        self.assertTrue(app.load("puzzle_4x4_basic.json"))
        self.assertGreater(app.generation, generation)
        with self.assertRaises(InvalidActionError):
            next(stream)
        self.assertEqual(old_controller.trace.steps, [])
        # Real backend one-step handoff; this is test integration, not a solver control.
        initial = app.state
        stream = app.bind_session_iterator(app.session.controller.iter_solve())
        decisions = []

        def display(decision):
            decisions.append(decision)
            app.render(app.session.engine.public_state())

        self.assertTrue(app.start_operation(lambda _session: next(stream), display))
        self.pump_until(lambda: not app.busy)
        self.assertEqual(len(decisions), 1)
        self.assertEqual(len(app.state.known_verdicts), len(initial.known_verdicts) + 1)
        self.assertEqual(len(app.session.controller.trace.steps), 1)
        generation = app.generation
        self.assertTrue(app.restart())
        self.assertGreater(app.generation, generation)
        self.assertEqual(app.state, initial)
        self.assertEqual(app.session.controller.trace.steps, [])
        with self.assertRaises(InvalidActionError):
            next(stream)

        generation = app.generation
        stream = app.bind_session_iterator(app.session.controller.iter_solve())
        self.assertTrue(app.start_controller_session())
        self.assertGreater(app.generation, generation)
        self.assertEqual(app.state, initial)
        with self.assertRaises(InvalidActionError):
            next(stream)

    def test_real_hint_handoff_does_not_reveal_or_change_trace(self):
        initial = self.app.state
        trace = self.app.session.controller.trace
        values = []
        self.assertTrue(self.app.start_operation(lambda session: session.controller.hint(), values.append))
        self.pump_until(lambda: not self.app.busy)
        self.assertEqual(len(values), 1)
        self.assertTrue(values[0].queries)  # Real Encoder/DPLL queries, no oracle.
        self.assertEqual(self.app.session.engine.public_state(), initial)
        self.assertIs(self.app.session.controller.trace, trace)
        self.assertEqual(trace.steps, [])
        self.assert_milestone_controls_disabled()

    def test_lifecycle_entry_from_worker_is_rejected_before_tk(self):
        values, errors = [], []
        self.assertTrue(self.app.start_operation(lambda _session: self.app.restart(), values.append,
                                                on_error=errors.append))
        self.pump_until(lambda: not self.app.busy)
        self.assertEqual(values, [])
        self.assertIsInstance(errors[0], RuntimeError)
        self.assertIn("Tk owner thread", str(errors[0]))

    def test_close_while_job_is_active_never_delivers_and_does_not_wait(self):
        operation, entered, release = self.blocked_operation()
        delivered, errors, finished = [], [], Event()

        def slow(session):
            try:
                return operation(session)
            finally:
                finished.set()

        self.assertTrue(self.app.start_operation(slow, delivered.append, on_error=errors.append))
        self.assertTrue(entered.wait(1))
        started = monotonic()
        self.app.close()
        self.assertLess(monotonic() - started, 0.5)
        release.set()
        self.assertTrue(finished.wait(1))
        self.root.update()  # Process any leftover Tcl events after destruction.
        self.assertEqual(delivered, [])
        self.assertEqual(errors, [])
        self.assertEqual(self.tk_errors, [])
        self.assertFalse(self.app.load("demo_3x3_chain.json"))
        self.assertFalse(self.app.restart())
        self.assertFalse(self.app.start_operation(lambda _session: None, delivered.append))

    def test_external_root_destroy_also_retires_delivery(self):
        operation, entered, release = self.blocked_operation(error=RuntimeError("old error"))
        delivered = []
        self.assertTrue(self.app.start_operation(operation, delivered.append, on_error=delivered.append))
        self.assertTrue(entered.wait(1))
        self.root.destroy()
        release.set()
        self.root.update()
        self.assertEqual(delivered, [])
        self.assertEqual(self.tk_errors, [])


class BoardThreadTests(unittest.TestCase):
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

    def test_board_updates_from_a_worker_are_rejected_before_touching_tk(self):
        self.board.render(self.initial)
        before = dict(self.board.card_buttons)
        with ThreadPoolExecutor(max_workers=1) as worker:
            calls = ((self.board.render, (self.initial,), {}),
                     (self.board.paint, (self.initial,),
                      {"selected_cell": "B1", "highlighted_cells": (), "hint_cell": None}))
            for operation, args, kwargs in calls:
                with self.subTest(operation=operation.__name__):
                    result = worker.submit(operation, *args, **kwargs)
                    with self.assertRaisesRegex(RuntimeError, "Tk owner thread"):
                        result.result(timeout=1)
        self.assertEqual(self.board.card_buttons, before)


if __name__ == "__main__":
    unittest.main()
