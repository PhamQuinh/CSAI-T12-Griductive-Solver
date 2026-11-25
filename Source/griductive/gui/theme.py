"""Light and dark color palettes for Tkinter presentation only."""

from dataclasses import dataclass


@dataclass(frozen=True)
class GuiTheme:
    app_bg: str
    panel_bg: str
    text: str
    muted: str
    log_bg: str
    control_bg: str
    control_hover: str
    control_disabled: str
    entry_bg: str
    selection_bg: str
    card_unknown: str
    card_criminal: str
    card_innocent: str
    card_reference: str
    unknown_fg: str
    criminal_fg: str
    innocent_fg: str
    card_border: str
    selected_outline: str
    hint_outline: str
    hint_bg: str
    success: str
    warning: str
    error: str


LIGHT = GuiTheme(
    app_bg="#e7e9ed", panel_bg="#ffffff", text="#1d2a3a", muted="#586579",
    log_bg="#ffffff", control_bg="#e8e8e8", control_hover="#d7dce3",
    control_disabled="#f2f3f5", entry_bg="#ffffff", selection_bg="#c7dfff",
    card_unknown="#f3f5f8", card_criminal="#fcecee", card_innocent="#eaf5ed",
    card_reference="#deedff", unknown_fg="#44536a", criminal_fg="#a3283c",
    innocent_fg="#24613b", card_border="#c9d2df", selected_outline="#173f72",
    hint_outline="#b56a00", hint_bg="#fff3dd", success="#24613b", warning="#a16613",
    error="#a3283c",
)


DARK = GuiTheme(
    app_bg="#151b25", panel_bg="#222c3a", text="#eef3fa", muted="#b9c6d8",
    log_bg="#1a2431", control_bg="#344256", control_hover="#455873",
    control_disabled="#293545", entry_bg="#1b2634", selection_bg="#365b80",
    card_unknown="#2b3646", card_criminal="#462f39", card_innocent="#294137",
    card_reference="#294b68", unknown_fg="#d6e2f2", criminal_fg="#ff9bad",
    innocent_fg="#9ee6b7", card_border="#53657d", selected_outline="#8ebcff",
    hint_outline="#f0bd6a", hint_bg="#39311f", success="#9ee6b7", warning="#ffd186",
    error="#ff9bad",
)
