"""Tk board widgets rendered from public snapshots and selection cues."""

from collections.abc import Callable
from threading import get_ident
import tkinter as tk
from tkinter import ttk

from griductive.core.models import Clue, PublicState, Verdict

from .card_widget import CardWidget
from .presentation import board_cards
from .theme import GuiTheme, LIGHT


class BoardView(ttk.Frame):
    """Own card widgets, with selection sent back to the application by callback."""

    def __init__(self, parent: tk.Misc, on_select: Callable[[str], None],
                 on_read: Callable[[str], None] | None = None,
                 theme: GuiTheme = LIGHT) -> None:
        super().__init__(parent, style="Panel.TFrame")
        self.theme = theme
        self._owner_thread = get_ident()
        self._on_select: Callable[[str], None] | None = on_select
        self._on_read: Callable[[str], None] | None = on_read
        self.card_buttons: dict[str, CardWidget] = {}
        self.card_frames: dict[str, tk.Frame] = {}
        self.card_read_buttons: dict[str, tk.Button] = {}
        self._size = 0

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
        self._on_read = None
        super().destroy()
        self.card_buttons.clear()
        self.card_frames.clear()
        self.card_read_buttons.clear()
        self._size = 0

    def render(self, state: PublicState) -> None:
        self._assert_owner()
        cards = board_cards(state)
        if self._size == state.size and len(self.card_buttons) == len(cards):
            for card in cards:
                self.card_buttons[card.cell].show_character(card)
            return
        for widget in self.winfo_children():
            widget.destroy()
        for index in range(27):
            self.rowconfigure(index, weight=0, minsize=0, uniform="")
            self.columnconfigure(index, weight=0, minsize=0, uniform="")
        self.card_buttons.clear()
        self.card_frames.clear()
        self.card_read_buttons.clear()
        self._size = state.size
        for index in range(state.size):
            self.rowconfigure(index + 1, weight=1, uniform="cards")
            self.columnconfigure(index + 1, weight=1, uniform="cards")
            ttk.Label(self, text=chr(65 + index), anchor="center",
                      style="Panel.TLabel").grid(row=0, column=index + 1, pady=(0, 5))
            ttk.Label(self, text=str(index + 1), style="Panel.TLabel").grid(
                row=index + 1, column=0, padx=(0, 6))
        for index, card in enumerate(cards):
            frame = tk.Frame(self, bg=self.theme.panel_bg, highlightthickness=3, bd=0)
            frame.grid(row=index // state.size + 1, column=index % state.size + 1,
                       sticky="nsew", padx=3, pady=3)
            widget = CardWidget(frame, card, on_select=self._select_cell,
                                on_read=self._read_cell, theme=self.theme)
            widget.pack(fill="both", expand=True)
            self.card_buttons[card.cell] = widget
            self.card_frames[card.cell] = frame
            self.card_read_buttons[card.cell] = widget.read_button

    def _read_cell(self, cell: str) -> None:
        self._assert_owner()
        if self._on_read is not None:
            self._on_read(cell)

    def set_theme(self, theme: GuiTheme) -> None:
        self._assert_owner()
        self.theme = theme
        for widget in self.card_buttons.values():
            widget.set_theme(theme)

    def set_face(self, state: PublicState, cell: str, clue: Clue | None) -> None:
        """Switch only a public, revealed card between character and clue views."""
        self._assert_owner()
        card = next((item for item in board_cards(state) if item.cell == cell), None)
        if card is None or cell not in self.card_buttons:
            return
        if clue is None or card.verdict is Verdict.UNKNOWN:
            self.card_buttons[cell].show_character(card)
            return
        self.card_buttons[cell].show_clue(card, clue, state)

    def paint(self, state: PublicState, *, selected_cell: str | None,
              highlighted_cells: tuple[str, ...], hint_cell: str | None) -> None:
        self._assert_owner()
        colors = {Verdict.UNKNOWN: (self.theme.card_unknown, self.theme.unknown_fg),
                  Verdict.CRIMINAL: (self.theme.card_criminal, self.theme.criminal_fg),
                  Verdict.INNOCENT: (self.theme.card_innocent, self.theme.innocent_fg)}
        for card in board_cards(state):
            background, foreground = colors[card.verdict]
            if card.cell in highlighted_cells:
                background = self.theme.card_reference
            hint = card.cell == hint_cell
            outline = (self.theme.selected_outline if card.cell == selected_cell else
                       self.theme.hint_outline if hint else self.theme.card_border)
            # Native Windows buttons may ignore their highlight options. A frame
            # border plus an inner strip keeps Hint visible even when selected.
            self.card_frames[card.cell].configure(highlightbackground=outline, highlightcolor=outline,
                                                  bg=self.theme.hint_outline if hint else background)
            self.card_buttons[card.cell].pack_configure(padx=1 if hint else 0, pady=1 if hint else 0)
            self.card_buttons[card.cell].paint(background, foreground, hint=hint)
