"""Public Tkinter gameplay and trace review through Engine/controller APIs."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk
from typing import TypeVar

from griductive.agent.solver import MoveDecision, MoveStatus
from griductive.agent.trace import DeductionTrace
from griductive.core.errors import InvalidActionError, SolverTimeoutError
from griductive.core.models import PublicState, Verdict
from griductive.game.models import SubmissionResult, SubmissionStatus

from .board_view import BoardView
from .presentation import board_cards, clue_cells, format_clue, revealed_card_clues
from .session import DATA_DIR, SOURCE_DIR, Session, create_session, load_error_reason
from .theme import DARK, LIGHT, GuiTheme
from .trace_view import GameplayTraceEvent, collect_auto_metrics, format_gameplay_trace, format_summary
from .worker import Completion, SessionIterator, TkJobRunner


EMPTY_CHARACTER = "Select a card to inspect its public information."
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
        self.theme: GuiTheme = LIGHT
        self.dark_mode = tk.BooleanVar(root, False)
        self.session: Session | None = None
        self.state: PublicState | None = None
        self._trace_initial: PublicState | None = None
        self._trace_events: list[GameplayTraceEvent] = []
        self.selected_cell: str | None = None
        self.selected_clue: str | None = None
        self.flipped_cell: str | None = None
        self._clue_popup: tk.Toplevel | None = None
        self._clue_detail: tk.Text | None = None
        self._verdict_popup: tk.Toplevel | None = None
        self._metrics_outcome: str | None = None
        self.highlighted_cells: tuple[str, ...] = ()
        self.path = tk.StringVar(root)
        self.character_text = tk.StringVar(root, EMPTY_CHARACTER)
        self.hint_text = tk.StringVar(root, "")
        self.feedback = tk.StringVar(root, "")
        self.summary = tk.StringVar(root, "Summary: No puzzle loaded")
        self.metrics_status = tk.StringVar(root, "Run Auto Solve to see metrics.")
        self.metrics_values = {
            name: tk.StringVar(root, "—") for name in
            ("Agent steps", "SAT calls", "Total SAT time", "Decisions", "Propagations", "Backtracks")
        }
        self.show_sat_details = tk.BooleanVar(root, False)
        self.activity = tk.StringVar(root, "Idle")
        root.title("Griductive Solver")
        root.geometry("1100x800")
        root.minsize(1000, 780)
        root.configure(bg=self.theme.app_bg)
        self._configure_styles()
        self._build()
        self.feedback.trace_add("write", self._sync_status_visibility)
        self._sync_status_visibility()
        root.protocol("WM_DELETE_WINDOW", self.close)
        # Also cover callers destroying the root directly (including test teardown).
        root.bind("<Destroy>", self._destroyed, add="+")

    def _configure_styles(self) -> None:
        theme = self.theme
        style = ttk.Style(self.root)
        # Native Windows themes can ignore ttk background colors. The default
        # cross-platform theme honors our panel colors without enlarging controls.
        style.theme_use("default")
        style.configure("TButton", background=theme.control_bg, foreground=theme.text,
                        bordercolor=theme.card_border)
        style.map("TButton", background=[("disabled", theme.control_disabled),
                                         ("active", theme.control_hover)],
                  foreground=[("disabled", theme.muted), ("!disabled", theme.text)])
        style.configure("TEntry", fieldbackground=theme.entry_bg, foreground=theme.text,
                        insertcolor=theme.text, bordercolor=theme.card_border)
        style.configure("TScrollbar", background=theme.control_bg,
                        troughcolor=theme.app_bg, arrowcolor=theme.text)
        style.map("TScrollbar", background=[("active", theme.control_hover)])
        style.configure("App.TFrame", background=theme.app_bg)
        style.configure("App.TLabel", background=theme.app_bg, foreground=theme.text)
        style.configure("App.TCheckbutton", background=theme.app_bg, foreground=theme.text)
        style.map("App.TCheckbutton", background=[("active", theme.app_bg)],
                  foreground=[("disabled", theme.muted), ("!disabled", theme.text)])
        style.configure("Panel.TFrame", background=theme.panel_bg)
        style.configure("Panel.TLabel", background=theme.panel_bg, foreground=theme.text)
        style.configure("Panel.TLabelframe", background=theme.panel_bg,
                        relief="flat", borderwidth=0)
        style.configure("Panel.TLabelframe.Label", background=theme.panel_bg,
                        foreground=theme.text, font=("Segoe UI", 9, "bold"))
        style.configure("Panel.TCheckbutton", background=theme.panel_bg, foreground=theme.text)
        style.map("Panel.TCheckbutton", background=[("active", theme.panel_bg)],
                  foreground=[("disabled", theme.muted), ("!disabled", theme.text)])
        style.configure("MetricsValue.TLabel", background=theme.panel_bg, foreground=theme.text,
                        font=("Segoe UI", 12, "bold"))
        style.configure("MetricsCaption.TLabel", background=theme.panel_bg, foreground=theme.muted,
                        font=("Segoe UI", 8))
        for name, normal, hover, disabled, muted in (
            ("Criminal.TButton", "#a3283c", "#812033", "#f4d9dd", "#76565c"),
            ("Innocent.TButton", "#24613b", "#194b2c", "#dceee1", "#4f715b"),
        ):
            if theme is DARK:
                normal, hover, disabled, muted = (
                    ("#a9364d", "#c44760", "#563443", "#baaab0") if name == "Criminal.TButton"
                    else ("#28794b", "#35965e", "#2c493a", "#a9c4b4")
                )
            style.configure(name, background=normal, foreground="#ffffff",
                            font=("Segoe UI", 9, "bold"), padding=(6, 3),
                            borderwidth=1, relief="flat")
            style.map(name,
                      background=[("disabled", disabled), ("pressed", hover), ("active", hover)],
                      foreground=[("disabled", muted), ("!disabled", "#ffffff")])

    def _build(self) -> None:
        outer = ttk.Frame(self.root, padding=12, style="App.TFrame")
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(2, weight=1)
        header = ttk.Frame(outer, style="App.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ttk.Label(header, text="Griductive Solver", font=("Segoe UI", 20, "bold"),
                  style="App.TLabel").grid(sticky="w")
        toolbar = ttk.Frame(outer, style="App.TFrame")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        toolbar.columnconfigure(1, weight=1)
        ttk.Label(toolbar, text="Puzzle", style="App.TLabel").grid(row=0, column=0, padx=(0, 8))
        self.path_entry = ttk.Entry(toolbar, textvariable=self.path)
        self.path_entry.grid(row=0, column=1, sticky="ew")
        self.browse_button = ttk.Button(toolbar, text="Browse…", command=self.browse)
        self.browse_button.grid(row=0, column=2, padx=6)
        self.load_button = ttk.Button(toolbar, text="Load", command=self.load)
        self.load_button.grid(row=0, column=3)
        self.restart_button = ttk.Button(toolbar, text="Restart", command=self.restart, state="disabled")
        self.restart_button.grid(row=0, column=4, padx=(6, 0))
        self.theme_button = ttk.Checkbutton(toolbar, text="Dark mode", variable=self.dark_mode,
                                            command=self._toggle_theme, style="App.TCheckbutton")
        self.theme_button.grid(row=0, column=5, padx=(14, 0))
        workspace = ttk.Frame(outer, style="App.TFrame")
        workspace.grid(row=2, column=0, sticky="nsew")
        workspace.columnconfigure(0, weight=58, uniform="workspace")
        workspace.columnconfigure(1, weight=42, uniform="workspace")
        workspace.rowconfigure(0, weight=1)
        board_section = ttk.LabelFrame(workspace, text="Board", padding=8,
                                       style="Panel.TLabelframe")
        board_section.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        board_section.columnconfigure(0, weight=1)
        board_section.rowconfigure(0, weight=1)
        self.board = BoardView(board_section, on_select=self._activate_card,
                               on_read=self._read_card_clue, theme=self.theme)
        self.board.grid(row=0, column=0, sticky="nsew")
        # Existing GUI callers share the widget dictionaries owned by BoardView.
        self.card_buttons = self.board.card_buttons
        self.card_frames = self.board.card_frames
        ttk.Label(board_section, text="Blue fill: clue references · Outline: selected · Amber border: Hint",
                  wraplength=550, style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=(8, 0))
        sidebar = ttk.Frame(workspace, style="App.TFrame")
        sidebar.grid(row=0, column=1, sticky="nsew")
        sidebar.columnconfigure(0, weight=1)
        sidebar.rowconfigure(3, weight=1)
        character = ttk.LabelFrame(sidebar, text="Selected character", padding=10,
                                   style="Panel.TLabelframe")
        character.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        character.columnconfigure((0, 1), weight=1)
        self.character_label = ttk.Label(character, textvariable=self.character_text,
                                          wraplength=390, style="Panel.TLabel")
        self.character_label.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self.manual_buttons = []
        for column, verdict in enumerate((Verdict.CRIMINAL, Verdict.INNOCENT)):
            button = ttk.Button(character, text=verdict.value.title(), state="disabled",
                                style=("Criminal.TButton" if verdict is Verdict.CRIMINAL
                                       else "Innocent.TButton"),
                                command=lambda verdict=verdict: self.submit_verdict(verdict))
            button.grid(row=1, column=column, sticky="ew", padx=(0, 4))
            self.manual_buttons.append(button)
        solver = ttk.LabelFrame(sidebar, text="Solver controls", padding=8,
                                style="Panel.TLabelframe")
        solver.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        solver.columnconfigure(2, weight=1)
        self.solver_buttons = []
        for column, (text, command) in enumerate((("Hint", self.hint), ("Auto Solve", self.auto_solve))):
            button = ttk.Button(solver, text=text, command=command, state="disabled")
            button.grid(row=0, column=column, padx=(0, 6))
            self.solver_buttons.append(button)
        self.hint_banner = tk.Frame(solver, bg=self.theme.hint_bg, padx=10, pady=7,
                                    highlightthickness=2,
                                    highlightbackground=self.theme.hint_outline)
        self.hint_banner.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.hint_heading = tk.Label(self.hint_banner, text="HINT", anchor="w",
                                      font=("Segoe UI", 8, "bold"),
                                      bg=self.theme.hint_bg, fg=self.theme.warning)
        self.hint_heading.pack(fill="x")
        self.hint_result = tk.Label(self.hint_banner, textvariable=self.hint_text,
                                     anchor="w", font=("Segoe UI", 12, "bold"),
                                     bg=self.theme.hint_bg, fg=self.theme.text)
        self.hint_result.pack(fill="x", pady=(2, 0))
        self.hint_note = tk.Label(self.hint_banner, text="Card remains face down.", anchor="w",
                                   font=("Segoe UI", 8),
                                   bg=self.theme.hint_bg, fg=self.theme.muted)
        self.hint_note.pack(fill="x", pady=(2, 0))
        self.hint_banner.grid_remove()
        benchmark_frame = ttk.LabelFrame(sidebar, text="Solver Metrics", padding=8,
                                         style="Panel.TLabelframe")
        benchmark_frame.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        benchmark_frame.columnconfigure(0, weight=1)
        self.metrics_status_label = tk.Label(benchmark_frame, textvariable=self.metrics_status,
                                             bg=self.theme.panel_bg, fg=self.theme.text,
                                             font=("Segoe UI", 9, "bold"), anchor="w")
        self.metrics_status_label.grid(row=0, column=0, sticky="ew")
        self.metrics_grid = ttk.Frame(benchmark_frame, style="Panel.TFrame")
        self.metrics_grid.grid(row=1, column=0, sticky="ew", pady=(7, 0))
        for column in range(3):
            self.metrics_grid.columnconfigure(column, weight=1, uniform="metrics")
        for index, name in enumerate(self.metrics_values):
            cell = ttk.Frame(self.metrics_grid, style="Panel.TFrame")
            cell.grid(row=index // 3, column=index % 3, sticky="ew",
                      padx=(0, 4), pady=(0, 7))
            ttk.Label(cell, textvariable=self.metrics_values[name],
                      style="MetricsValue.TLabel").pack(anchor="w")
            ttk.Label(cell, text=name, style="MetricsCaption.TLabel").pack(anchor="w")
        self.metrics_grid.grid_remove()
        trace_panel = ttk.LabelFrame(sidebar, text="Deduction trace", padding=8,
                                     style="Panel.TLabelframe")
        trace_panel.grid(row=3, column=0, sticky="nsew")
        trace_panel.columnconfigure(0, weight=1)
        trace_panel.rowconfigure(2, weight=1)
        self.summary_label = ttk.Label(trace_panel, textvariable=self.summary, style="Panel.TLabel")
        self.summary_label.grid(row=0, column=0, sticky="ew")
        trace_toolbar = ttk.Frame(trace_panel, style="Panel.TFrame")
        trace_toolbar.grid(row=1, column=0, sticky="ew", pady=(5, 0))
        trace_toolbar.columnconfigure(1, weight=1)
        self.sat_details_button = ttk.Checkbutton(
            trace_toolbar, text="Show SAT details", variable=self.show_sat_details,
            command=self._update_trace, style="Panel.TCheckbutton")
        self.sat_details_button.grid(row=0, column=0, sticky="w")
        ttk.Label(trace_toolbar, textvariable=self.activity,
                  style="Panel.TLabel").grid(row=0, column=1, sticky="e", padx=(4, 8))
        self.export_button = ttk.Button(trace_toolbar, text="Export Agent trace", command=self.export_trace,
                                        state="disabled")
        self.export_button.grid(row=0, column=2)
        self.trace_frame = ttk.Frame(trace_panel, style="Panel.TFrame")
        self.trace_frame.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        self.trace_frame.columnconfigure(0, weight=1)
        self.trace_frame.rowconfigure(0, weight=1)
        self.trace_text = tk.Text(self.trace_frame, height=6, wrap="word", state="disabled",
                                  bg=self.theme.log_bg, fg=self.theme.text,
                                  selectbackground=self.theme.selection_bg)
        self.trace_text.grid(row=0, column=0, sticky="nsew")
        self.trace_scroll = ttk.Scrollbar(self.trace_frame, command=self.trace_text.yview)
        self.trace_scroll.grid(row=0, column=1, sticky="ns")
        self.trace_text.configure(yscrollcommand=self.trace_scroll.set)
        sidebar.bind("<Configure>", self._wrap_sidebar)
        self.status_label = ttk.Label(outer, textvariable=self.feedback, style="App.TLabel",
                                      wraplength=1000)
        self.status_label.grid(row=3, column=0, sticky="ew", pady=(6, 0))
        outer.bind("<Configure>", lambda event: self.status_label.configure(
            wraplength=max(200, event.width - 30)))

    def _sync_status_visibility(self, *_args: str) -> None:
        if self.feedback.get():
            self.status_label.grid()
        else:
            self.status_label.grid_remove()

    def _show_hint_banner(self, cell: str, verdict: Verdict) -> None:
        self.hint_text.set(f"{cell} → {verdict.value.title()}")
        self.hint_banner.grid()

    def _clear_hint_banner(self) -> None:
        self.hint_text.set("")
        self.hint_banner.grid_remove()

    def _wrap_sidebar(self, event: tk.Event) -> None:
        for label in (self.character_label, self.summary_label):
            label.configure(wraplength=max(240, event.width - 34))

    def _toggle_theme(self) -> None:
        self.jobs.assert_owner()
        if self._closed:
            return
        self.theme = DARK if self.dark_mode.get() else LIGHT
        self.root.configure(bg=self.theme.app_bg)
        self._configure_styles()
        self.board.set_theme(self.theme)
        self._paint_cards()
        self.hint_banner.configure(bg=self.theme.hint_bg,
                                   highlightbackground=self.theme.hint_outline)
        for label, foreground in ((self.hint_heading, self.theme.warning),
                                  (self.hint_result, self.theme.text),
                                  (self.hint_note, self.theme.muted)):
            label.configure(bg=self.theme.hint_bg, fg=foreground)
        self.metrics_status_label.configure(bg=self.theme.panel_bg,
                                            fg=self._metrics_color(self._metrics_outcome))
        self.trace_text.configure(bg=self.theme.log_bg, fg=self.theme.text,
                                  insertbackground=self.theme.text,
                                  selectbackground=self.theme.selection_bg)
        if self._clue_popup is not None and self._clue_popup.winfo_exists():
            self._clue_popup.configure(bg=self.theme.app_bg)
            if self._clue_detail is not None:
                self._clue_detail.configure(bg=self.theme.log_bg, fg=self.theme.text,
                                            insertbackground=self.theme.text,
                                            selectbackground=self.theme.selection_bg)
        if self._verdict_popup is not None and self._verdict_popup.winfo_exists():
            self._verdict_popup.configure(bg=self.theme.app_bg)
            panel = self._verdict_popup.winfo_children()[0]
            panel.configure(bg=self.theme.panel_bg)
            labels = [child for child in panel.winfo_children() if isinstance(child, tk.Label)]
            accent = self._verdict_color(self._verdict_popup.title())
            for index, label in enumerate(labels):
                label.configure(bg=self.theme.panel_bg,
                                fg=accent if index < 2 else
                                   self.theme.text if index == 2 else self.theme.muted)

    def _metrics_color(self, outcome: str | None) -> str:
        if outcome == "SOLVED":
            return self.theme.success
        if outcome == "STUCK":
            return self.theme.warning
        if outcome is not None:
            return self.theme.error
        return self.theme.text

    def _verdict_color(self, title: str) -> str:
        if title == "Not provable yet":
            return self.theme.warning
        return self.theme.error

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
        self._clear_selection()
        self._trace_initial = state
        self.render(state)
        self.restart_button.state(["!disabled"])
        self._busy_changed(False)
        self.feedback.set("")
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
        self._trace_initial = state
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
                parent=self.root, title="Export Agent deduction trace", defaultextension=".json",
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
        self._clear_hint_banner()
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
        before_state = self.state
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
                self._clear_hint_banner()
                self.render(state)
                self.select_clue(result.revealed_clue.id)
            elif result.status is SubmissionStatus.INCONSISTENT:
                self._outcome = "INCONSISTENT"
            elif result.status not in (SubmissionStatus.NOT_PROVABLE,
                                       SubmissionStatus.CONTRADICTED):
                raise RuntimeError("Unsupported submission status")
            self.feedback.set("")
            self._trace_events.append(GameplayTraceEvent(
                source="Manual", status=result.status.value, queries=result.queries,
                cell=cell, verdict=verdict,
                active_clue_ids=tuple(clue.id for clue in before_state.revealed_clues),
                revealed_clue=result.revealed_clue))
            self._update_trace()
            self._update_summary()
            self._busy_changed(False)
            if result.status is SubmissionStatus.ACCEPTED:
                self._close_verdict_popup()
            else:
                self._show_verdict_popup(result.status, cell, verdict, state)

        def failed(error: BaseException) -> None:
            self._game_error(error)
            status = ("TIMEOUT" if isinstance(error, SolverTimeoutError) else
                      "INVALID_ACTION" if isinstance(error, InvalidActionError) else "ERROR")
            queries = error.queries if isinstance(error, SolverTimeoutError) else ()
            self._trace_events.append(GameplayTraceEvent(
                source="Manual", status=status, queries=queries,
                cell=cell, verdict=verdict,
                active_clue_ids=tuple(clue.id for clue in before_state.revealed_clues)))
            self._update_trace()

        return self.start_operation(submit, display, description="Checking the selected verdict",
                                    on_error=failed)

    def hint(self) -> bool:
        if not self._allow_session_change() or self.session is None:
            return False

        def display(decision: MoveDecision) -> None:
            self._hint_cell = None
            if decision.status is MoveStatus.FORCED:
                self._outcome = None
                self._hint_cell = decision.cell
                self._show_hint_banner(decision.cell, decision.verdict)
                self.feedback.set("")
            else:
                self._clear_hint_banner()
                self._show_terminal(decision.status)
            self._paint_cards()
            self._update_summary()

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
        self.metrics_status.set("Auto Solve running…")
        self._metrics_outcome = None
        self.metrics_status_label.configure(fg=self.theme.text)
        self.metrics_grid.grid_remove()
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
                step = run.session.controller.trace.steps[-1]
                self._trace_events.append(GameplayTraceEvent(
                    source="Auto Solve", status="ACCEPTED", queries=step.queries,
                    cell=step.cell, verdict=step.verdict,
                    active_clue_ids=step.active_clue_ids,
                    revealed_clue=step.revealed_clue))
                self._update_trace()
                clue = revealed_card_clues(state).get(decision.cell)
                if clue is not None:
                    self.select_clue(clue.id)
                self.feedback.set(f"Agent revealed {decision.cell} as {decision.verdict.value.title()}.")
                # Keep sequence ownership while Tk displays the snapshot, before the next job.
                self._auto_after = self.root.after(AUTO_ADVANCE_MS, lambda: self._advance_auto(run))
            else:
                self._show_terminal(decision.status)
                self._trace_events.append(GameplayTraceEvent(
                    source="Auto Solve", status=decision.status.value,
                    queries=run.session.controller.trace.final_queries))
                self._update_trace()
                self._show_auto_metrics(run.session.controller.trace)
                self._stop_auto()
                self._update_summary()

        started = self.start_operation(advance, display, description="Auto Solve step",
                                       on_error=self._game_error, _sequence=run)
        if not started and run is self._auto_run:
            self._stop_auto()
        return started

    def _show_auto_metrics(self, trace: DeductionTrace, outcome: str | None = None) -> None:
        metrics = collect_auto_metrics(trace, outcome)
        self.metrics_status.set(f"Last Auto Solve: {metrics.outcome}")
        self._metrics_outcome = metrics.outcome
        self.metrics_status_label.configure(fg=self._metrics_color(metrics.outcome))
        values = (metrics.agent_steps, metrics.sat_calls,
                  f"{metrics.total_sat_seconds * 1000:.3f} ms",
                  metrics.decisions, metrics.propagations, metrics.backtracks)
        for name, value in zip(self.metrics_values, values):
            self.metrics_values[name].set(str(value))
        self.metrics_grid.grid()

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
        was_auto = self._auto_run is not None
        self._stop_auto()
        self._hint_cell = None
        self._clear_hint_banner()
        self._outcome = ("TIMEOUT" if isinstance(error, SolverTimeoutError) else
                         "INVALID_ACTION" if isinstance(error, InvalidActionError) else "ERROR")
        if was_auto and self.session is not None:
            self._show_auto_metrics(self.session.controller.trace, self._outcome)
        # Reconcile only a fresh public snapshot; never display raw private exception text.
        if self.session is not None:
            try:
                self.render(self.session.engine.public_state())
            except Exception:
                pass  # Keep the last readable public view and the operational error.
        self._update_summary()
        if was_auto and self.session is not None:
            self._trace_events.append(GameplayTraceEvent(
                source="Auto Solve", status=self._outcome,
                queries=self.session.controller.trace.final_queries))
            self._update_trace()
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
        self._close_clue_popup()
        self._close_verdict_popup()
        self._stop_auto()
        self.jobs.close()
        self.root.destroy()

    def _destroyed(self, event: tk.Event) -> None:
        if event.widget is self.root:
            self._closed = True
            self._stop_auto()
            self.jobs.close()

    def _clear_selection(self) -> None:
        self._close_clue_popup()
        self._close_verdict_popup()
        self._trace_initial = None
        self._trace_events.clear()
        self.metrics_status.set("Run Auto Solve to see metrics.")
        self._metrics_outcome = None
        self.metrics_status_label.configure(fg=self.theme.text)
        self.metrics_grid.grid_remove()
        self.selected_cell = None
        self.selected_clue = None
        self.flipped_cell = None
        self.highlighted_cells = ()
        self.character_text.set(EMPTY_CHARACTER)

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
            self.flipped_cell = None
            self.highlighted_cells = ()
        if self.selected_cell:
            self.select_cell(self.selected_cell)
        if self.selected_clue:
            self.select_clue(self.selected_clue)
        self._update_summary()
        self._paint_cards()
        self._update_trace()
        self._busy_changed(False)

    def _update_summary(self) -> None:
        if self.state is None:
            return
        trace = self.session.controller.trace if self.session else None
        self.summary.set(format_summary(self.state, trace, self._outcome))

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

    def _activate_card(self, cell: str) -> None:
        """A click selects any card and toggles only a revealed card's clue face."""
        self.select_cell(cell)
        if self.state is None:
            return
        clue = revealed_card_clues(self.state).get(cell)
        if clue is None:
            return
        if self.flipped_cell == cell:
            self.board.set_face(self.state, cell, None)
            self.flipped_cell = None
            self.selected_clue = None
            self.highlighted_cells = ()
            self._paint_cards()
        else:
            self.select_clue(clue.id)

    def _show_card_clue(self, cell: str) -> None:
        if self.state is None:
            return
        clue = revealed_card_clues(self.state).get(cell)
        if clue is None:
            return
        if self.flipped_cell and self.flipped_cell != cell:
            self.board.set_face(self.state, self.flipped_cell, None)
        self.flipped_cell = cell
        self.board.set_face(self.state, cell, clue)
        self.select_cell(cell)

    def _read_card_clue(self, cell: str) -> None:
        if self.state is None:
            return
        clue = revealed_card_clues(self.state).get(cell)
        if clue is not None:
            self.read_full_clue(clue.id)

    def _show_verdict_popup(self, status: SubmissionStatus, cell: str,
                            verdict: Verdict, state: PublicState) -> None:
        """Explain a rejected or inconsistent verdict from the public snapshot."""
        self.jobs.assert_owner()
        self._close_verdict_popup()
        name = next(person.name for person in state.characters if person.cell == cell)
        if status is SubmissionStatus.NOT_PROVABLE:
            title, symbol, accent = "Not provable yet", "?", self.theme.warning
            message = f"The revealed clues do not prove a verdict for {name} at {cell}."
            detail = "The card stays face down. Try Hint or another proved move."
        elif status is SubmissionStatus.CONTRADICTED:
            title, symbol, accent = "Verdict contradicted", "×", self.theme.error
            opposite = (Verdict.INNOCENT if verdict is Verdict.CRIMINAL
                        else Verdict.CRIMINAL)
            message = f"The revealed clues prove {name} at {cell} is {opposite.value.title()}."
            detail = f"The {verdict.value.title()} verdict was rejected. The card stays face down."
        elif status is SubmissionStatus.INCONSISTENT:
            title, symbol, accent = "Knowledge base inconsistent", "!", self.theme.error
            message = "The public clues are inconsistent. No card was revealed."
            detail = "Restart or load another puzzle."
        else:
            return

        popup = tk.Toplevel(self.root)
        self._verdict_popup = popup
        popup.withdraw()
        popup.title(title)
        popup.configure(bg=self.theme.app_bg)
        popup.resizable(False, False)
        popup.transient(self.root)
        panel = tk.Frame(popup, bg=self.theme.panel_bg, padx=24, pady=16)
        panel.pack(fill="both", expand=True, padx=10, pady=10)
        tk.Label(panel, text=symbol, font=("Segoe UI", 27, "bold"),
                 fg=accent, bg=self.theme.panel_bg).pack(pady=(0, 2))
        tk.Label(panel, text=title, font=("Segoe UI", 14, "bold"),
                 fg=accent, bg=self.theme.panel_bg).pack()
        tk.Label(panel, text=message, font=("Segoe UI", 10),
                 fg=self.theme.text, bg=self.theme.panel_bg, wraplength=370,
                 justify="center").pack(pady=(10, 0))
        tk.Label(panel, text=detail, font=("Segoe UI", 9),
                 fg=self.theme.muted, bg=self.theme.panel_bg, wraplength=370,
                 justify="center").pack(pady=(8, 14))
        ttk.Button(panel, text="Close", command=self._close_verdict_popup).pack(fill="x")
        popup.protocol("WM_DELETE_WINDOW", self._close_verdict_popup)
        popup.bind("<Escape>", lambda _event: self._close_verdict_popup())
        popup.update_idletasks()
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - 440) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - 250) // 2)
        popup.geometry(f"440x250+{x}+{y}")
        popup.deiconify()
        popup.lift()
        if self.root.winfo_viewable():
            popup.grab_set()
        popup.focus_set()

    def _close_verdict_popup(self) -> None:
        popup = self._verdict_popup
        self._verdict_popup = None
        if popup is not None and popup.winfo_exists():
            if popup.grab_current() is popup:
                popup.grab_release()
            popup.destroy()

    def select_clue(self, clue_id: str) -> None:
        self.jobs.assert_owner()
        if self._closed or self.state is None:
            return
        clue = next((clue for clue in self.state.revealed_clues if clue.id == clue_id), None)
        if clue is None:
            return
        self.selected_clue = clue.id
        self.highlighted_cells = clue_cells(clue, self.state.size)
        owner = next((cell for cell, public_clue in revealed_card_clues(self.state).items()
                      if public_clue.id == clue_id), None)
        if owner is not None:
            self._show_card_clue(owner)
        self._paint_cards()

    def read_full_clue(self, clue_id: str | None = None) -> None:
        """Show the complete text of an already public clue in a temporary view."""
        self.jobs.assert_owner()
        if self._closed or self.state is None:
            return
        wanted = clue_id or self.selected_clue
        clue = next((item for item in self.state.revealed_clues if item.id == wanted), None)
        if clue is None:
            return
        self._close_clue_popup()
        popup = tk.Toplevel(self.root)
        self._clue_popup = popup
        popup.title(f"Clue {clue.id}")
        popup.configure(bg=self.theme.app_bg)
        popup.geometry("540x280")
        popup.minsize(380, 220)
        frame = ttk.Frame(popup, padding=12, style="Panel.TFrame")
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        ttk.Label(frame, text=f"{clue.id} · {clue.kind.value}",
                  font=("Segoe UI", 11, "bold"), style="Panel.TLabel").grid(
                      row=0, column=0, sticky="w", pady=(0, 8))
        detail = tk.Text(frame, wrap="word", height=6, bg=self.theme.log_bg,
                         fg=self.theme.text, insertbackground=self.theme.text,
                         selectbackground=self.theme.selection_bg)
        self._clue_detail = detail
        detail.grid(row=1, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, command=detail.yview)
        scroll.grid(row=1, column=1, sticky="ns")
        detail.configure(yscrollcommand=scroll.set)
        detail.insert("1.0", format_clue(clue, self.state) + "\n\nReferenced cells: "
                      + (", ".join(clue_cells(clue, self.state.size)) or "None"))
        detail.configure(state="disabled")
        ttk.Button(frame, text="Close", command=self._close_clue_popup).grid(
            row=2, column=0, sticky="e", pady=(8, 0))
        popup.protocol("WM_DELETE_WINDOW", self._close_clue_popup)
        popup.bind("<Escape>", lambda _event: self._close_clue_popup())
        popup.focus_set()

    def _close_clue_popup(self) -> None:
        if self._clue_popup is not None:
            self._clue_popup.destroy()
            self._clue_popup = None
            self._clue_detail = None
            if not self._closed and self.flipped_cell in self.card_buttons:
                self.card_buttons[self.flipped_cell].focus_set()

    def _paint_cards(self) -> None:
        if self.state is None:
            return
        self.board.paint(self.state, selected_cell=self.selected_cell,
                         highlighted_cells=self.highlighted_cells, hint_cell=self._hint_cell)

    def _update_trace(self) -> None:
        trace = self.session.controller.trace if self.session else None
        self.summary.set(format_summary(self.state, trace, self._outcome))
        content = (format_gameplay_trace(self.session.puzzle_id, self._trace_initial,
                                         tuple(self._trace_events),
                                         show_sat_details=self.show_sat_details.get())
                   if self.session is not None and self._trace_initial is not None
                   else "No puzzle loaded.")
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
