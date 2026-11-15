"""Tk board widgets rendered from public snapshots and selection cues."""

from collections.abc import Callable
from threading import get_ident
import tkinter as tk
from tkinter import ttk

from griductive.core.models import PublicState, Verdict

from .presentation import board_cards


class BoardView(ttk.Frame):
    """Own card widgets, with selection sent back to the application by callback."""

    def __init__(self, parent: tk.Misc, on_select: Callable[[str], None]) -> None:
        super().__init__(parent)
        self._owner_thread = get_ident()
        self._on_select: Callable[[str], None] | None = on_select
        self.card_buttons: dict[str, tk.Button] = {}
        self.card_frames: dict[str, tk.Frame] = {}

    def _assert_owner(self) -> None:
        if get_ident() != self._owner_thread:
            raise RuntimeError("Board updates must run on the Tk owner thread")

    def _select_cell(self, cell: str) -> None:
        self._assert_owner()
        if self._on_select is not None:
            self._on_select(cell)

    def destroy(self) -> None:
        self._assert_owner()
        # Release the callback and widget maps on Tk's thread. Each child has
        # a master reference back to this board, so retaining either creates
        # cycles that a worker's garbage collection could reclaim later.
        self._on_select = None
        super().destroy()
        self.card_buttons.clear()
        self.card_frames.clear()

    def render(self, state: PublicState) -> None:
        self._assert_owner()
        cards = board_cards(state)
        for widget in self.winfo_children():
            widget.destroy()
        for index in range(27):
            self.rowconfigure(index, weight=0, minsize=0, uniform="")
            self.columnconfigure(index, weight=0, minsize=0, uniform="")
        self.card_buttons.clear()
        self.card_frames.clear()
        for index in range(state.size):
            self.rowconfigure(index + 1, weight=1, uniform="cards")
            self.columnconfigure(index + 1, weight=1, uniform="cards")
            ttk.Label(self, text=chr(65 + index), anchor="center").grid(row=0, column=index + 1, pady=(0, 5))
            ttk.Label(self, text=str(index + 1)).grid(row=index + 1, column=0, padx=(0, 6))
        for index, card in enumerate(cards):
            frame = tk.Frame(self, highlightthickness=3, bd=0)
            frame.grid(row=index // state.size + 1, column=index % state.size + 1,
                       sticky="nsew", padx=3, pady=3)
            button = tk.Button(frame, text=card.text, command=lambda cell=card.cell: self._select_cell(cell),
                               font=("Segoe UI", 10), relief="flat", bd=0, justify="left",
                               anchor="w", padx=8, pady=5, width=1, takefocus=True)
            button.pack(fill="both", expand=True)
            button.bind("<Configure>", lambda event, widget=button: widget.configure(wraplength=max(50, event.width - 16)))
            self.card_buttons[card.cell] = button
            self.card_frames[card.cell] = frame

    def paint(self, state: PublicState, *, selected_cell: str | None,
              highlighted_cells: tuple[str, ...], hint_cell: str | None) -> None:
        self._assert_owner()
        colors = {Verdict.UNKNOWN: ("#f3f5f8", "#44536a"),
                  Verdict.CRIMINAL: ("#fcecee", "#a3283c"),
                  Verdict.INNOCENT: ("#eaf5ed", "#24613b")}
        for card in board_cards(state):
            background, foreground = colors[card.verdict]
            if card.cell in highlighted_cells:
                background = "#deedff"
            hint = card.cell == hint_cell
            outline = ("#173f72" if card.cell == selected_cell else
                       "#b56a00" if hint else "#c9d2df")
            # Native Windows buttons may ignore their highlight options. A frame
            # border plus an inner strip keeps Hint visible even when selected.
            self.card_frames[card.cell].configure(highlightbackground=outline, highlightcolor=outline,
                                                  bg="#b56a00" if hint else background)
            self.card_buttons[card.cell].pack_configure(padx=1 if hint else 0, pady=1 if hint else 0)
            self.card_buttons[card.cell].configure(bg=background, fg=foreground,
                                                  activebackground=background, activeforeground=foreground,
                                                  highlightthickness=2 if hint else 1,
                                                  highlightbackground="#b56a00" if hint else background,
                                                  highlightcolor="#b56a00" if hint else background)
