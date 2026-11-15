"""Public Tkinter gameplay and trace review through Engine/controller APIs."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk
from typing import TypeVar

from griductive.agent.solver import MoveDecision, MoveStatus
from griductive.core.errors import InvalidActionError, SolverTimeoutError
from griductive.core.models import PublicState, Verdict
from griductive.game.models import SubmissionResult, SubmissionStatus

from .board_view import BoardView
from .presentation import board_cards, clue_cells, format_clue
from .session import DATA_DIR, SOURCE_DIR, Session, create_session, load_error_reason
from .trace_view import format_trace
from .worker import Completion, SessionIterator, TkJobRunner


EMPTY_CHARACTER = "Select a card to inspect its public information."
EMPTY_CLUE = "Select a revealed clue to see the cells it references."
AUTO_ADVANCE_MS = 120  # Presentation pacing on Tk; never part of a SAT operation.
T = TypeVar("T")


@dataclass(frozen=True)
class _AutoRun:
    generation: int
    session: Session
    iterator: SessionIterator[MoveDecision]


class GriductiveApp:
    """Main-thread view; each backend computation goes through the worker handoff."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self._closed = False
        self._auto_run: _AutoRun | None = None
        self._auto_after: str | None = None
        self._hint_cell: str | None = None
        self._outcome: str | None = None
        self.jobs = TkJobRunner(root, self._busy_changed)
        self.session: Session | None = None
        self.state: PublicState | None = None
        self.selected_cell: str | None = None
        self.selected_clue: str | None = None
        self.highlighted_cells: tuple[str, ...] = ()
        self.path = tk.StringVar(root)
        self.progress = tk.StringVar(root, "No puzzle loaded")
        self.puzzle_title = tk.StringVar(root, "Choose a puzzle JSON file")
        self.character_text = tk.StringVar(root, EMPTY_CHARACTER)
        self.clue_text = tk.StringVar(root, EMPTY_CLUE)
        self.highlight_text = tk.StringVar(root, "")
        self.feedback = tk.StringVar(root, "Load a puzzle to begin.")
        self.trace_open = tk.BooleanVar(root, False)
        self.activity = tk.StringVar(root, "Idle")
        root.title("Griductive Solver")
        root.geometry("1100x800")
        root.minsize(1000, 780)
        self._build()
        root.protocol("WM_DELETE_WINDOW", self.close)
        # Also cover callers destroying the root directly (including test teardown).
        root.bind("<Destroy>", self._destroyed, add="+")

    def _build(self) -> None:
        outer = ttk.Frame(self.root, padding=14)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(2, weight=1)
        header = ttk.Frame(outer)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Griductive Solver", font=("Segoe UI", 20, "bold")).grid(sticky="w")
        ttk.Label(header, text="Prove each verdict · never guess").grid(row=1, sticky="w")
        ttk.Label(header, textvariable=self.progress).grid(row=0, column=1, rowspan=2)
        toolbar = ttk.Frame(outer)
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        toolbar.columnconfigure(1, weight=1)
        ttk.Label(toolbar, text="Puzzle").grid(row=0, column=0, padx=(0, 8))
        self.path_entry = ttk.Entry(toolbar, textvariable=self.path)
        self.path_entry.grid(row=0, column=1, sticky="ew")
        self.browse_button = ttk.Button(toolbar, text="Browse…", command=self.browse)
        self.browse_button.grid(row=0, column=2, padx=6)
        self.load_button = ttk.Button(toolbar, text="Load", command=self.load)
        self.load_button.grid(row=0, column=3)
        self.restart_button = ttk.Button(toolbar, text="Restart", command=self.restart, state="disabled")
        self.restart_button.grid(row=0, column=4, padx=(6, 0))
        ttk.Label(toolbar, textvariable=self.puzzle_title).grid(row=1, column=1, sticky="w", pady=(5, 0))
        workspace = ttk.Frame(outer)
        workspace.grid(row=2, column=0, sticky="nsew")
        workspace.columnconfigure(0, weight=58, uniform="workspace")
        workspace.columnconfigure(1, weight=42, uniform="workspace")
        workspace.rowconfigure(0, weight=1)
        board_section = ttk.LabelFrame(workspace, text="Board", padding=8)
        board_section.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        board_section.columnconfigure(0, weight=1)
        board_section.rowconfigure(0, weight=1)
        self.board = BoardView(board_section, on_select=self.select_cell)
        self.board.grid(row=0, column=0, sticky="nsew")
        # Existing GUI callers share the widget dictionaries owned by BoardView.
        self.card_buttons = self.board.card_buttons
        self.card_frames = self.board.card_frames
        ttk.Label(board_section, text="Blue fill: clue references · Dark outline: selected · Amber border: Hint",
                  wraplength=550).grid(row=1, column=0, sticky="w", pady=(8, 0))
        sidebar = ttk.Frame(workspace)
        sidebar.grid(row=0, column=1, sticky="nsew")
        sidebar.columnconfigure(0, weight=1)
        sidebar.rowconfigure(1, weight=1)
        character = ttk.LabelFrame(sidebar, text="Selected character", padding=10)
        character.grid(sticky="ew", pady=(0, 10))
        character.columnconfigure((0, 1), weight=1)
        self.character_label = ttk.Label(character, textvariable=self.character_text, wraplength=390)
        self.character_label.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self.manual_buttons = []
        for column, verdict in enumerate((Verdict.CRIMINAL, Verdict.INNOCENT)):
            button = ttk.Button(character, text=verdict.value.title(), state="disabled",
                                command=lambda verdict=verdict: self.submit_verdict(verdict))
            button.grid(row=1, column=column, sticky="ew", padx=(0, 4))
            self.manual_buttons.append(button)
        ttk.Label(character, text="Select an unrevealed card, then choose a verdict.",
                  wraplength=390).grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
        clues = ttk.LabelFrame(sidebar, text="Revealed clues", padding=10)
        clues.grid(row=1, column=0, sticky="nsew")
        clues.columnconfigure(0, weight=1)
        clues.rowconfigure(0, weight=1)
        self.clue_list = ttk.Treeview(clues, columns=("clue",), show="headings", selectmode="browse", height=5)
        self.clue_list.heading("clue", text="Clue ID · Kind · Description")
        self.clue_list.column("clue", width=360, minwidth=200, stretch=True)
        self.clue_list.grid(row=0, column=0, sticky="nsew")
        yscroll = ttk.Scrollbar(clues, orient="vertical", command=self.clue_list.yview)
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll = ttk.Scrollbar(clues, orient="horizontal", command=self.clue_list.xview)
        xscroll.grid(row=1, column=0, sticky="ew")
        self.clue_list.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.clue_list.bind("<<TreeviewSelect>>", self._select_clue_event)
        ttk.Label(clues, text="Selected clue", font=("Segoe UI", 10, "bold")).grid(row=2, sticky="w", pady=(10, 4))
        self.clue_label = ttk.Label(clues, textvariable=self.clue_text, wraplength=390)
        self.clue_label.grid(row=3, sticky="ew")
        self.highlight_label = ttk.Label(clues, textvariable=self.highlight_text, wraplength=390, foreground="#2168a8")
        self.highlight_label.grid(row=4, sticky="ew", pady=(8, 0))
        sidebar.bind("<Configure>", self._wrap_sidebar)
        solver = ttk.LabelFrame(outer, text="Solver controls", padding=8)
        solver.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        solver.columnconfigure(0, weight=1)
        ttk.Label(solver, text="Hint suggests a proved move. Auto Solve reveals one card at a time.",
                  wraplength=570).grid(row=0, column=0, sticky="w")
        self.solver_buttons = []
        for column, (text, command) in enumerate((("Hint", self.hint), ("Auto Solve", self.auto_solve)), 1):
            button = ttk.Button(solver, text=text, command=command, state="disabled")
            button.grid(row=0, column=column, padx=(6, 0))
            self.solver_buttons.append(button)
        feedback = ttk.LabelFrame(outer, text="Deduction trace & feedback", padding=8)
        feedback.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        feedback.columnconfigure(0, weight=1)
        self.feedback_label = ttk.Label(feedback, textvariable=self.feedback, wraplength=1000)
        self.feedback_label.grid(row=0, column=0, sticky="ew")
        feedback.bind("<Configure>", lambda event: self.feedback_label.configure(wraplength=max(200, event.width - 30)))
        trace_toolbar = ttk.Frame(feedback)
        trace_toolbar.grid(row=1, sticky="ew", pady=(5, 0))
        trace_toolbar.columnconfigure(1, weight=1)
        ttk.Checkbutton(trace_toolbar, text="Expand log", variable=self.trace_open,
                        command=self._toggle_trace).grid(row=0, column=0, sticky="w")
        ttk.Label(trace_toolbar, textvariable=self.activity).grid(row=0, column=1, sticky="e", padx=8)
        self.export_button = ttk.Button(trace_toolbar, text="Export trace", command=self.export_trace,
                                        state="disabled")
        self.export_button.grid(row=0, column=2)
        self.trace_frame = ttk.Frame(feedback)
        self.trace_frame.grid(row=2, column=0, sticky="ew")
        self.trace_frame.columnconfigure(0, weight=1)
        self.trace_text = tk.Text(self.trace_frame, height=4, wrap="word", state="disabled")
        self.trace_text.grid(row=0, column=0, sticky="ew")
        self.trace_scroll = ttk.Scrollbar(self.trace_frame, command=self.trace_text.yview)
        self.trace_scroll.grid(row=0, column=1, sticky="ns")
        self.trace_text.configure(yscrollcommand=self.trace_scroll.set)
        self.trace_frame.grid_remove()

    def _wrap_sidebar(self, event: tk.Event) -> None:
        for label in (self.character_label, self.clue_label, self.highlight_label):
            label.configure(wraplength=max(240, event.width - 34))

    def browse(self) -> None:
        if not self._allow_session_change():
            return
        path = filedialog.askopenfilename(parent=self.root, title="Choose a puzzle",
                                         initialdir=DATA_DIR,
                                         filetypes=(("Puzzle JSON files", "*.json"), ("All files", "*.*")))
        if path and not self._closed:
            self.path.set(path)

    def load(self, path: Path | str | None = None) -> bool:
        if not self._allow_session_change():
            return False
        supplied = str(path) if path is not None else self.path.get().strip()
        if not supplied:
            self.feedback.set("Choose a puzzle JSON file before loading. The current game is unchanged.")
            return False
        candidate_path = Path(supplied).expanduser()
        if not candidate_path.is_absolute():
            candidate_path = DATA_DIR / candidate_path
        try:
            candidate = create_session(candidate_path)
            state = candidate.engine.public_state()
            board_cards(state)
            for clue in state.revealed_clues:
                format_clue(clue, state)
                clue_cells(clue, state.size)
        except Exception as error:
            self.feedback.set("Could not load this puzzle: " + load_error_reason(error)
                              + " The current game is unchanged.")
            return False
        self.invalidate_session()
        self.session = candidate
        self.path.set(str(candidate.path))
        self.puzzle_title.set(candidate.puzzle_id)
        self._clear_selection()
        self.render(state)
        self.restart_button.state(["!disabled"])
        self._busy_changed(False)
        self.feedback.set(f"Loaded {candidate.puzzle_id}. Select a card, request a Hint, or use Auto Solve.")
        return True

    def restart(self) -> bool:
        if not self._allow_session_change() or self.session is None:
            return False
        try:
            self.session.controller.restart()
            state = self.session.engine.public_state()
        except Exception:
            self.feedback.set("Restart failed. The game could not be reset.")
            return False
        self.invalidate_session()
        self._clear_selection()
        self.render(state)
        self._busy_changed(False)
        self.feedback.set("Restarted. Initial revealed cards restored; selections, Hint and trace reset.")
        return True

    def export_trace(self) -> bool:
        """Save only the controller's public trace, with no active backend writer."""
        if not self._allow_session_change() or self.session is None:
            return False
        session, generation = self.session, self.generation
        try:
            chosen = filedialog.asksaveasfilename(
                parent=self.root, title="Export public deduction trace", defaultextension=".json",
                initialfile="trace.json", filetypes=(("Trace JSON files", "*.json"), ("All files", "*.*")))
        except Exception:
            if not self._closed and generation == self.generation and session is self.session:
                self.feedback.set("Export failed. The save dialog could not be opened. The game is still usable.")
            return False
        # A native dialog has a nested event loop. Recheck ownership afterwards.
        if self._closed or generation != self.generation or session is not self.session:
            return False
        if not self._allow_session_change():
            return False
        if not chosen:
            self.feedback.set("Export cancelled. The current game is unchanged.")
            return False
        try:
            path = Path(chosen).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            session.controller.export_trace(path)
        except Exception:
            self.feedback.set("Export failed. The public trace could not be saved. Check the destination and permissions; the game is still usable.")
            return False
        self.feedback.set(f"Export successful. Public deduction trace saved to {path}.")
        return True

    @property
    def generation(self) -> int:
        return self.jobs.generation

    @property
    def busy(self) -> bool:
        return self.jobs.busy or self._auto_run is not None

    @property
    def auto_running(self) -> bool:
        self.jobs.assert_owner()
        return self._auto_run is not None

    def _allow_session_change(self) -> bool:
        self.jobs.assert_owner()
        if self._closed:
            return False
        if self.busy:
            self.feedback.set("Busy. Wait for the current computation before changing the session.")
            return False
        return True

    def _busy_changed(self, busy: bool) -> None:
        """Sequence ownership keeps controls locked even between Auto Solve jobs."""
        self.jobs.assert_owner()
        if self._closed:
            return
        busy = busy or self.busy
        self.activity.set("Auto Solve in progress" if self.auto_running else
                          "Busy · computation in progress" if busy else "Idle")
        for widget in (self.path_entry, self.browse_button, self.load_button):
            widget.state(["disabled"] if busy else ["!disabled"])
        self.restart_button.state(["disabled"] if busy or self.session is None else ["!disabled"])
        self.export_button.state(["disabled"] if busy or self.session is None else ["!disabled"])
        can_submit = (not busy and self.session is not None and self.state is not None
                      and self.selected_cell in self.card_buttons
                      and self.selected_cell not in dict(self.state.known_verdicts))
        for widget in self.manual_buttons:
            widget.state(["!disabled"] if can_submit else ["disabled"])
        for widget in self.solver_buttons:
            widget.state(["!disabled"] if self.session is not None and not busy else ["disabled"])

    def invalidate_session(self) -> int:
        """Retire callbacks/iterators. An in-flight backend call still owns the session.

        Load/Restart remain guarded until it settles; invalidation cannot undo
        an Engine mutation or interrupt SAT. Successful Load/Restart call this
        automatically. Fresh controller sessions invalidate here as well.
        """
        generation = self.jobs.invalidate()
        self._stop_auto()
        self._hint_cell = None
        self._outcome = None
        if not self._closed:
            self._paint_cards()
        return generation

    def bind_session_iterator(self, iterator: Iterator[T]) -> SessionIterator[T]:
        """Bind a controller.iter_solve() iterator without consuming a move."""
        if not self._allow_session_change() or self.session is None:
            raise InvalidActionError("An idle loaded session is required")
        return self.jobs.bind_iterator(iterator)

    def start_controller_session(self) -> bool:
        """Solve-session boundary: retire handles without resetting the game."""
        if not self._allow_session_change() or self.session is None:
            return False
        try:
            self.session.controller.start_session()
        except Exception:
            self.feedback.set("ERROR: A new controller session could not be started.")
            return False
        self.invalidate_session()
        return True

    def start_operation(self, operation: Callable[[Session], T],
                        on_success: Callable[[T], None], *,
                        description: str = "Computation",
                        on_error: Callable[[BaseException], None] | None = None,
                        _sequence: _AutoRun | None = None) -> bool:
        """Backend-only computation with generation-checked main-thread delivery.

        `operation` receives a captured session and MUST use backend APIs only:
        never reference widgets, Tk variables, this app or its mutable session.
        `on_success`/`on_error` run on Tk's owner thread for the current generation.
        Auto Solve submits one `next(bound_iterator)` per job.
        """
        self.jobs.assert_owner()
        if _sequence is None:
            allowed = self._allow_session_change()
        else:
            allowed = (not self._closed and _sequence is self._auto_run
                       and _sequence.generation == self.generation
                       and _sequence.session is self.session and not self.jobs.busy)
        if not allowed or self.session is None:
            return False
        session = self.session
        generation = self.generation

        def completed(outcome: Completion[T]) -> None:
            if self._closed or generation != self.generation:
                return
            if outcome.error is not None:
                failed(outcome.error)
                return
            self.feedback.set(f"{description} completed.")
            try:
                on_success(outcome.value)
            except Exception as error:
                if not self._closed and generation == self.generation:
                    failed(error)

        def failed(error: BaseException) -> None:
            # Raw backend exceptions may include private puzzle data.
            if isinstance(error, SolverTimeoutError):
                self.feedback.set("TIMEOUT: The computation exceeded its time limit. Restart or load a puzzle before retrying.")
            elif isinstance(error, InvalidActionError):
                self.feedback.set("Invalid action: The operation is no longer available. Select an unrevealed card or restart.")
            else:
                self.feedback.set("ERROR: The computation failed. Restart or load a puzzle before retrying.")
            if on_error is not None:
                on_error(error)

        try:
            started = self.jobs.start(lambda: operation(session), completed)
        except Exception as error:
            failed(error)
            return False
        if started:
            self.feedback.set(f"Busy: {description}. Please wait.")
        return started

    def submit_verdict(self, verdict: Verdict) -> bool:
        if not self._allow_session_change() or self.session is None or self.state is None:
            return False
        cell = self.selected_cell  # Capture on Tk before starting; never read selection in a worker.
        if (cell not in self.card_buttons or cell in dict(self.state.known_verdicts)
                or verdict not in (Verdict.CRIMINAL, Verdict.INNOCENT)):
            self.feedback.set("Invalid action: Select an unrevealed card and choose Criminal or Innocent.")
            return False

        def submit(session: Session) -> tuple[SubmissionResult, PublicState]:
            result = session.engine.submit(cell, verdict)
            return result, session.engine.public_state()

        def display(value: tuple[SubmissionResult, PublicState]) -> None:
            result, state = value
            self._outcome = None
            if result.status is SubmissionStatus.ACCEPTED:
                self._hint_cell = None
                self.render(state)
                self.feedback.set(f"ACCEPTED: {cell} is {verdict.value.title()}. A new clue was revealed.")
            elif result.status is SubmissionStatus.NOT_PROVABLE:
                self.feedback.set("NOT_PROVABLE: Neither verdict follows from the revealed clues. No card was revealed.")
            elif result.status is SubmissionStatus.CONTRADICTED:
                self.feedback.set("CONTRADICTED: The opposite verdict is forced by the revealed clues. No card was revealed.")
            elif result.status is SubmissionStatus.INCONSISTENT:
                self._outcome = "INCONSISTENT"
                self.feedback.set("INCONSISTENT: The public knowledge base is inconsistent. No card was revealed.")
            else:
                raise RuntimeError("Unsupported submission status")
            self._update_progress()
            self._busy_changed(False)

        return self.start_operation(submit, display, description="Checking the selected verdict",
                                    on_error=self._game_error)

    def hint(self) -> bool:
        if not self._allow_session_change() or self.session is None:
            return False

        def display(decision: MoveDecision) -> None:
            self._hint_cell = None
            if decision.status is MoveStatus.FORCED:
                self._outcome = None
                self._hint_cell = decision.cell
                self.feedback.set(f"Hint: {decision.cell} can be proved {decision.verdict.value.title()}. No card was revealed.")
            else:
                self._show_terminal(decision.status)
            self._paint_cards()
            self._update_progress()

        return self.start_operation(lambda session: session.controller.hint(), display,
                                    description="Finding a Hint", on_error=self._game_error)

    def auto_solve(self) -> bool:
        if not self._allow_session_change() or self.session is None:
            return False
        # Always use a fresh controller trace from the current public state, including after manual play.
        if not self.start_controller_session():
            return False
        try:
            stream = self.bind_session_iterator(self.session.controller.iter_solve())
        except Exception as error:
            self._game_error(error)
            return False
        run = _AutoRun(self.generation, self.session, stream)
        self._auto_run = run
        self._hint_cell = None
        self._outcome = None
        self._paint_cards()
        self._update_trace()
        self._busy_changed(True)
        return self._advance_auto(run)

    def _advance_auto(self, run: _AutoRun) -> bool:
        if self._closed or run is not self._auto_run or run.generation != self.generation:
            return False
        self._auto_after = None

        def advance(session: Session) -> tuple[MoveDecision, PublicState]:
            decision = next(run.iterator)  # Exactly one controller step in this job.
            return decision, session.engine.public_state()

        def display(value: tuple[MoveDecision, PublicState]) -> None:
            decision, state = value
            self.render(state)
            if decision.status is MoveStatus.FORCED:
                self.feedback.set(f"Agent revealed {decision.cell} as {decision.verdict.value.title()}.")
                # Keep sequence ownership while Tk displays the snapshot, before the next job.
                self._auto_after = self.root.after(AUTO_ADVANCE_MS, lambda: self._advance_auto(run))
            else:
                self._show_terminal(decision.status)
                self._stop_auto()
                self._update_progress()

        started = self.start_operation(advance, display, description="Auto Solve step",
                                       on_error=self._game_error, _sequence=run)
        if not started and run is self._auto_run:
            self._stop_auto()
        return started

    def _show_terminal(self, status: MoveStatus) -> None:
        messages = {
            MoveStatus.SOLVED: "SOLVED: Every card has been revealed.",
            MoveStatus.STUCK: "STUCK: No forced move is available. Remaining cards stay UNKNOWN.",
            MoveStatus.INCONSISTENT: "INCONSISTENT: The public knowledge base is inconsistent.",
        }
        self.feedback.set(messages[status])
        self._outcome = status.value

    def _stop_auto(self) -> None:
        if self._auto_after is not None:
            self.root.after_cancel(self._auto_after)
            self._auto_after = None
        self._auto_run = None
        if not self._closed:
            self._busy_changed(False)

    def _game_error(self, error: BaseException) -> None:
        self._stop_auto()
        self._hint_cell = None
        self._outcome = ("TIMEOUT" if isinstance(error, SolverTimeoutError) else
                         "INVALID_ACTION" if isinstance(error, InvalidActionError) else "ERROR")
        # Reconcile only a fresh public snapshot; never display raw private exception text.
        if self.session is not None:
            try:
                self.render(self.session.engine.public_state())
            except Exception:
                pass  # Keep the last readable public view and the operational error.
        self._update_progress()
        if self._outcome == "TIMEOUT":
            self.feedback.set("TIMEOUT: The solver exceeded its time limit. Restart or try a new solve session.")
        elif self._outcome == "INVALID_ACTION":
            self.feedback.set("Invalid action: The operation is no longer available. Select an unrevealed card or restart.")
        else:
            self.feedback.set("ERROR: The operation failed. Restart or load a puzzle to recover.")

    def close(self) -> None:
        self.jobs.assert_owner()
        if self._closed:
            return
        self._closed = True
        self._stop_auto()
        self.jobs.close()
        self.root.destroy()

    def _destroyed(self, event: tk.Event) -> None:
        if event.widget is self.root:
            self._closed = True
            self._stop_auto()
            self.jobs.close()

    def _clear_selection(self) -> None:
        self.selected_cell = None
        self.selected_clue = None
        self.highlighted_cells = ()
        self.character_text.set(EMPTY_CHARACTER)
        self.clue_text.set(EMPTY_CLUE)
        self.highlight_text.set("")

    def render(self, state: PublicState) -> None:
        """The single rendering path consumes an Engine public snapshot only."""
        self.jobs.assert_owner()
        if self._closed:
            return
        self.board.render(state)
        self.state = state
        public_ids = {clue.id for clue in state.revealed_clues}
        if self.selected_cell not in self.card_buttons:
            self.selected_cell = None
            self.character_text.set(EMPTY_CHARACTER)
        if self.selected_clue not in public_ids:
            self.selected_clue = None
            self.highlighted_cells = ()
            self.clue_text.set(EMPTY_CLUE)
            self.highlight_text.set("")
        self.clue_list.delete(*self.clue_list.get_children())
        for index, clue in enumerate(state.revealed_clues):
            self.clue_list.insert("", "end", iid=str(index),
                                  values=(f"{clue.id} · {clue.kind.value} · {format_clue(clue, state)}",))
            if clue.id == self.selected_clue:
                self.clue_list.selection_set(str(index))
        if self.selected_cell:
            self.select_cell(self.selected_cell)
        if self.selected_clue:
            self.select_clue(self.selected_clue)
        self._update_progress()
        self._paint_cards()
        self._update_trace()
        self._busy_changed(False)

    def _update_progress(self) -> None:
        if self.state is None:
            return
        revealed = len(self.state.known_verdicts)
        total = self.state.size * self.state.size
        status = self._outcome or ("All cards revealed" if revealed == total else "In progress")
        self.progress.set(f"Revealed {revealed}/{total} · {status}")

    def select_cell(self, cell: str) -> None:
        self.jobs.assert_owner()
        if self._closed or self.state is None:
            return
        card = next((card for card in board_cards(self.state) if card.cell == cell), None)
        if card is None:
            return
        self.selected_cell = cell
        self.character_text.set(f"{card.cell} · {card.name}\n{card.profession}\n{card.verdict.value} · {card.card_state}")
        self._paint_cards()
        self._busy_changed(False)

    def _select_clue_event(self, _event: tk.Event) -> None:
        selection = self.clue_list.selection()
        if selection and self.state:
            self.select_clue(self.state.revealed_clues[int(selection[0])].id)

    def select_clue(self, clue_id: str) -> None:
        self.jobs.assert_owner()
        if self._closed or self.state is None:
            return
        clue = next((clue for clue in self.state.revealed_clues if clue.id == clue_id), None)
        if clue is None:
            return
        self.selected_clue = clue.id
        self.highlighted_cells = clue_cells(clue, self.state.size)
        self.clue_text.set(f"{clue.id} · {clue.kind.value}\n{format_clue(clue, self.state)}")
        cells = ", ".join(self.highlighted_cells) or "None (empty region)"
        self.highlight_text.set("Referenced cells: " + cells)
        self._paint_cards()

    def _paint_cards(self) -> None:
        if self.state is None:
            return
        self.board.paint(self.state, selected_cell=self.selected_cell,
                         highlighted_cells=self.highlighted_cells, hint_cell=self._hint_cell)

    def _toggle_trace(self) -> None:
        if self.trace_open.get():
            self.trace_frame.grid()
            # Keep four card rows readable when the optional log uses space.
            self.root.minsize(1000, 860)
        else:
            self.trace_frame.grid_remove()
            self.root.minsize(1000, 780)

    def _update_trace(self) -> None:
        trace = self.session.controller.trace if self.session else None
        content = format_trace(trace) if trace else "No puzzle loaded."
        position = self.trace_text.yview()[0]
        self.trace_text.configure(state="normal")
        self.trace_text.delete("1.0", "end")
        self.trace_text.insert("1.0", content)
        self.trace_text.yview_moveto(position)
        self.trace_text.configure(state="disabled")


def launch(path: Path | str | None = None) -> None:
    root = tk.Tk()
    app = GriductiveApp(root)
    if path is not None:
        app.load(path)
    root.mainloop()


if __name__ == "__main__":
    launch()
