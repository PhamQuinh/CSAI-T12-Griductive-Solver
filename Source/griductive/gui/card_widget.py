"""A keyboard-accessible card with separate typography for public fields."""

from collections.abc import Callable
import tkinter as tk
from tkinter import font as tkfont

from griductive.core.models import Clue, PublicState, Verdict

from .presentation import CardView, format_clue
from .theme import GuiTheme


class CardWidget(tk.Frame):
    """Keep character and clue faces in one clickable, focusable card."""

    def __init__(self, parent: tk.Misc, card: CardView,
                 on_select: Callable[[str], None], on_read: Callable[[str], None],
                 theme: GuiTheme) -> None:
        super().__init__(parent, width=110, height=110, bg=theme.card_unknown, takefocus=True,
                         highlightthickness=1, highlightbackground=theme.card_unknown)
        self.grid_propagate(False)
        self.theme = theme
        self.cell = card.cell
        self._on_select = on_select
        self._on_read = on_read
        self._public_text = ""
        self._clue_text = ""
        self._clue_visible = False
        self._compact = False
        self._painted: tuple[str, str, bool] | None = None
        self._clue_font = tkfont.Font(root=self, family="Segoe UI", size=9)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self.header = tk.Frame(self, bg=theme.card_unknown)
        self.header.grid(row=0, column=0, sticky="ew", padx=9, pady=(8, 0))
        self.header.columnconfigure(1, weight=1)
        self.cell_label = tk.Label(self.header, font=("Segoe UI", 10, "bold"), anchor="w")
        self.cell_label.grid(row=0, column=0, sticky="w")
        self.face_label = tk.Label(self.header, font=("Segoe UI", 8), anchor="e")
        self.face_label.grid(row=0, column=1, sticky="e")

        self.person_area = tk.Frame(self, bg=theme.card_unknown)
        self.person_center = tk.Frame(self.person_area, bg=theme.card_unknown)
        self.person_center.pack(expand=True)
        self.name_label = tk.Label(self.person_center, font=("Segoe UI", 14, "bold"),
                                   justify="center")
        self.name_label.pack()
        self.profession_label = tk.Label(self.person_center, font=("Segoe UI", 10),
                                         justify="center")
        self.profession_label.pack(pady=(3, 0))
        self.verdict_label = tk.Label(self, font=("Segoe UI", 10, "bold"), anchor="center")

        self.clue_area = tk.Frame(self, bg=theme.card_unknown)
        self.clue_area.columnconfigure(0, weight=1)
        self.clue_area.rowconfigure(1, weight=1)
        self.clue_meta = tk.Label(self.clue_area, font=("Segoe UI", 8, "bold"),
                                  anchor="w", justify="left")
        self.clue_meta.grid(row=0, column=0, sticky="ew")
        self.clue_sentence = tk.Label(self.clue_area, font=self._clue_font,
                                      anchor="n", justify="left")
        self.clue_sentence.grid(row=1, column=0, sticky="nsew", pady=(5, 0))
        self.read_button = tk.Button(self, text="Read full clue", font=("Segoe UI", 8),
                                     relief="flat", bd=0, pady=0, takefocus=True,
                                     command=lambda: self._on_read(self.cell))

        for widget in (self, self.header, self.cell_label, self.face_label,
                       self.person_area, self.person_center, self.name_label,
                       self.profession_label, self.verdict_label, self.clue_area,
                       self.clue_meta, self.clue_sentence):
            widget.bind("<Button-1>", lambda _event: self.invoke())
        self.bind("<Return>", lambda _event: self.invoke())
        self.bind("<space>", lambda _event: self.invoke())
        self.bind("<Configure>", self._resize)
        self.show_character(card)

    def cget(self, key: str) -> str:
        if key == "text":
            return self._public_text
        return super().cget(key)

    def invoke(self) -> None:
        self.focus_set()
        if self._on_select is not None:
            self._on_select(self.cell)

    def destroy(self) -> None:
        self._on_select = None
        self._on_read = None
        self._clue_visible = False
        self._clue_font = None
        super().destroy()
        for name in ("header", "cell_label", "face_label", "person_area",
                     "person_center", "name_label", "profession_label",
                     "verdict_label", "clue_area", "clue_meta", "clue_sentence",
                     "read_button"):
            setattr(self, name, None)

    def show_character(self, card: CardView) -> None:
        self._clue_visible = False
        self._clue_text = ""
        self._public_text = card.text
        self.cell_label.configure(text=card.cell)
        self.face_label.configure(text="REVEALED" if card.verdict is not Verdict.UNKNOWN
                                  else "FACE DOWN",
                                  font=("Segoe UI", 7 if self._compact else 8))
        self.name_label.configure(text=card.name)
        self.profession_label.configure(text=card.profession)
        self.verdict_label.configure(text=card.verdict.value)
        self.clue_area.grid_remove()
        self.read_button.grid_remove()
        self.person_area.grid(row=1, column=0, sticky="nsew",
                              padx=4 if self._compact else 8)
        self.verdict_label.grid(row=2, column=0, sticky="ew",
                                pady=(0, 3 if self._compact else 9))

    def show_clue(self, card: CardView, clue: Clue, state: PublicState) -> None:
        self._clue_visible = True
        self._clue_text = format_clue(clue, state)
        self.cell_label.configure(text=card.cell)
        self.face_label.configure(text=card.verdict.value,
                                  font=("Segoe UI", 7 if self._compact else 8, "bold"))
        self.clue_meta.configure(text=f"{clue.id} · {clue.kind.value}")
        self.person_area.grid_remove()
        self.verdict_label.grid_remove()
        self.clue_area.grid(row=1, column=0, sticky="nsew",
                            padx=4 if self._compact else 9,
                            pady=(4 if self._compact else 9, 0))
        self.read_button.grid(row=2, column=0, sticky="ew",
                              padx=4 if self._compact else 9, pady=(2, 3) if self._compact else (3, 5))
        self._fit_clue(self.winfo_width(), self.winfo_height())

    def set_theme(self, theme: GuiTheme) -> None:
        self.theme = theme
        self._painted = None

    def paint(self, background: str, foreground: str, *, hint: bool) -> None:
        current = (background, foreground, hint)
        if self._painted == current:
            return
        self._painted = current
        self.configure(bg=background, highlightthickness=2 if hint else 1,
                       highlightbackground=self.theme.hint_outline if hint else background,
                       highlightcolor=self.theme.hint_outline if hint else background)
        for widget in (self.header, self.person_area, self.person_center, self.clue_area):
            widget.configure(bg=background)
        for widget in (self.cell_label, self.face_label, self.name_label,
                       self.profession_label, self.verdict_label, self.clue_meta,
                       self.clue_sentence):
            widget.configure(bg=background)
        self.cell_label.configure(fg=foreground)
        self.face_label.configure(fg=foreground)
        self.name_label.configure(fg=self.theme.text)
        self.profession_label.configure(fg=self.theme.muted)
        self.verdict_label.configure(fg=foreground)
        self.clue_meta.configure(fg=foreground)
        self.clue_sentence.configure(fg=self.theme.text)
        self.read_button.configure(bg=background, fg=foreground,
                                   activebackground=background, activeforeground=foreground)

    def _resize(self, event: tk.Event) -> None:
        if self._clue_font is None:
            return
        self._set_compact(event.width < 112 or event.height < 124)
        self.name_label.configure(wraplength=max(40, event.width - 20))
        self.profession_label.configure(wraplength=max(40, event.width - 20))
        if self._clue_visible:
            self._fit_clue(event.width, event.height)

    def _set_compact(self, compact: bool) -> None:
        if self._compact == compact:
            return
        self._compact = compact
        self.header.grid_configure(padx=4 if compact else 9,
                                   pady=(3, 0) if compact else (8, 0))
        self.cell_label.configure(font=("Segoe UI", 9 if compact else 10, "bold"))
        self.face_label.configure(font=("Segoe UI", 7 if compact else 8,
                                        "bold" if self._clue_visible else "normal"))
        self.name_label.configure(font=("Segoe UI", 12 if compact else 14, "bold"))
        self.profession_label.configure(font=("Segoe UI", 9 if compact else 10))
        self.profession_label.pack_configure(pady=(1 if compact else 3, 0))
        self.verdict_label.configure(font=("Segoe UI", 9 if compact else 10, "bold"))
        if not self._clue_visible:
            self.verdict_label.grid_configure(pady=(0, 3 if compact else 9))
            self.person_area.grid_configure(padx=4 if compact else 8)
        self.clue_meta.configure(font=("Segoe UI", 7 if compact else 8, "bold"))
        self._clue_font.configure(size=8 if compact else 9)
        self.read_button.configure(font=("Segoe UI", 7 if compact else 8))
        if self._clue_visible:
            self.clue_area.grid_configure(padx=4 if compact else 9,
                                          pady=(4 if compact else 9, 0))
            self.read_button.grid_configure(padx=4 if compact else 9,
                                            pady=(2, 3) if compact else (3, 5))

    def _fit_clue(self, width: int, height: int) -> None:
        wrap = max(40, width - (12 if self._compact else 24))
        self.clue_meta.configure(wraplength=wrap)
        self.clue_sentence.configure(wraplength=wrap)
        available = max(1, (height - self.header.winfo_reqheight()
                            - self.clue_meta.winfo_reqheight()
                            - self.read_button.winfo_reqheight()
                            - (20 if self._compact else 38))
                        // self._clue_font.metrics("linespace"))
        words = self._clue_text.split()
        if self._wrapped_lines(self._clue_text, wrap) <= available:
            shown = self._clue_text
        else:
            lo, hi = 0, len(words)
            while lo < hi:
                count = (lo + hi + 1) // 2
                candidate = " ".join(words[:count]) + "…"
                if self._wrapped_lines(candidate, wrap) <= available:
                    lo = count
                else:
                    hi = count - 1
            shown = " ".join(words[:lo]) + "…" if lo else "…"
        self.clue_sentence.configure(text=shown)
        self._public_text = (f"{self.cell} · {self.face_label.cget('text')}\n"
                             f"{self.clue_meta.cget('text')}\n{shown}")

    def _wrapped_lines(self, text: str, width: int) -> int:
        lines, used = 1, 0
        space = self._clue_font.measure(" ")
        for word in text.split():
            measured = self._clue_font.measure(word)
            if used and used + space + measured > width:
                lines += 1
                used = 0
            used += (space if used else 0) + measured
        return lines
