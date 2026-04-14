"""Character Viewer — a tkinter desktop app for viewing D&D 5e player characters."""

import sys
import tkinter as tk
from tkinter import ttk
from pathlib import Path
import threading

# Local modules
sys.path.insert(0, str(Path(__file__).parent))
from character_db import (
    connect,
    fetch_character_names,
    fetch_character,
    fetch_character_versions,
    fetch_character_version_snapshot,
    fetch_character_count,
    fetch_spells_by_names,
    update_character_field,
)
import tavola_integration

# Palette
HILLARY = "#B0A784"
BIRCH = "#3A3424"
MILLBROOK = "#5B4730"
COSTA_DEL_SOL = "#665633"
DARK_GOLDENROD = "#B8860B"
PARCHMENT_DARK = "#A89B72"
PARCHMENT_LIGHT = "#D4C5A0"
MUTED_GOLD = "#998B6E"
COMBAT_HEADER_BG = "#4A3D2A"
PILL_BG = "#2a2618"
GREEN_CONNECTED = "#4A7C59"
RED_DISCONNECTED = "#8C3A3A"

ICON_PATH = Path(__file__).parent / "character_viewer_icon.ico"
WINDOW_WIDTH = 520
WINDOW_HEIGHT = 650

# All 18 SRD skills mapped to their ability
SKILLS = [
    ("Acrobatics", "DEX"),
    ("Animal Handling", "WIS"),
    ("Arcana", "INT"),
    ("Athletics", "STR"),
    ("Deception", "CHA"),
    ("History", "INT"),
    ("Insight", "WIS"),
    ("Intimidation", "CHA"),
    ("Investigation", "INT"),
    ("Medicine", "WIS"),
    ("Nature", "INT"),
    ("Perception", "WIS"),
    ("Performance", "CHA"),
    ("Persuasion", "CHA"),
    ("Religion", "INT"),
    ("Sleight of Hand", "DEX"),
    ("Stealth", "DEX"),
    ("Survival", "WIS"),
]

ABILITY_MAP = {
    "STR": "strength",
    "DEX": "dexterity",
    "CON": "constitution",
    "INT": "intelligence",
    "WIS": "wisdom",
    "CHA": "charisma",
}

TAB_NAMES_BASE = ["Stats", "Skills", "Combat", "Gear", "Features"]

CASTER_CLASSES = {
    "Bard", "Cleric", "Druid", "Sorcerer", "Warlock", "Wizard",
    "Paladin", "Ranger", "Eldritch Knight", "Arcane Trickster",
}


def ability_modifier(score):
    """Calculate ability modifier from score."""
    if score is None:
        return 0
    return (score - 10) // 2


def fmt_mod(value):
    """Format a modifier with +/- prefix."""
    if value >= 0:
        return f"+{value}"
    return str(value)


class CharacterViewerApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Character Viewer")
        self.root.configure(bg=BIRCH)
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)

        if ICON_PATH.exists():
            self.root.iconbitmap(str(ICON_PATH))

        # Center on screen
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = (screen_w - WINDOW_WIDTH) // 2
        y = (screen_h - WINDOW_HEIGHT) // 2
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}+{x}+{y}")

        # State
        self.conn = None
        self.character_list = []     # [(id, name), ...]
        self.character_count = 0
        self.current_character = None
        self.version_list = []       # [(version, created_at, source, notes), ...]
        self.viewing_version = None  # None = current, else version number
        self.active_tab = "Stats"
        self._connecting = False
        self._spell_cache = {}       # {spell_name: spell_dict} — loaded on Spells tab
        self._expanded_spell = None  # name of currently expanded spell

        # Build UI
        self._configure_styles()
        self._build_top_bar()
        self._build_combat_header()
        self._build_tab_bar()
        self._build_tab_content()
        self._build_status_bar()

        # Initial state
        self._clear_combat_header()
        self._render_tab()

        # Fade-in
        self.root.attributes("-alpha", 0.0)
        self.root.after(50, self._fade_in, 0.0)

        # Auto-connect
        self.root.after(200, self._do_connect)

        # Tavola + cleanup
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<Map>", self._on_map)
        self.root.bind("<Unmap>", self._on_unmap)

    # ------------------------------------------------------------------
    # Styles
    # ------------------------------------------------------------------

    def _configure_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "CV.TCombobox",
            fieldbackground=PILL_BG,
            background=MILLBROOK,
            foreground=HILLARY,
            arrowcolor=COSTA_DEL_SOL,
            selectbackground=MILLBROOK,
            selectforeground=HILLARY,
            bordercolor=MILLBROOK,
        )
        style.map(
            "CV.TCombobox",
            fieldbackground=[("readonly", PILL_BG), ("disabled", PILL_BG)],
            foreground=[("readonly", HILLARY), ("disabled", COSTA_DEL_SOL)],
        )

    # ------------------------------------------------------------------
    # Top Bar
    # ------------------------------------------------------------------

    def _build_top_bar(self):
        bar_wrapper = tk.Frame(self.root, bg=MILLBROOK)
        bar_wrapper.pack(fill="x", side="top")

        bar = tk.Frame(bar_wrapper, bg=BIRCH, height=48)
        bar.pack(fill="x", side="top", padx=0, pady=(0, 1))
        bar.pack_propagate(False)

        # Left: app name + badge + server pill
        left = tk.Frame(bar, bg=BIRCH)
        left.pack(side="left", padx=10, pady=6)

        tk.Label(
            left, text="Character Viewer",
            fg=PARCHMENT_LIGHT, bg=BIRCH,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=(0, 6))

        # Compendium badge
        badge = tk.Label(
            left, text="Compendium",
            fg=MUTED_GOLD, bg=MILLBROOK,
            font=("Segoe UI", 7), padx=5, pady=1,
        )
        badge.pack(side="left", padx=(0, 8))

        # Server pill
        self.pill_frame = tk.Frame(
            left, bg=PILL_BG, padx=8, pady=3,
            highlightthickness=1, highlightbackground=PILL_BG,
        )
        self.pill_frame.pack(side="left")

        self.conn_dot = tk.Canvas(
            self.pill_frame, width=10, height=10,
            bg=PILL_BG, highlightthickness=0,
        )
        self.conn_dot.pack(side="left", padx=(0, 5))
        self._draw_dot(RED_DISCONNECTED)

        self.server_label = tk.Label(
            self.pill_frame, text="srdbot-dev",
            fg=COSTA_DEL_SOL, bg=PILL_BG,
            font=("Segoe UI", 9),
        )
        self.server_label.pack(side="left")

        # Right: character dropdown + version dropdown + disconnect button
        right = tk.Frame(bar, bg=BIRCH)
        right.pack(side="right", padx=10, pady=6)

        self.toggle_btn = tk.Button(
            right, text="Connect",
            font=("Segoe UI", 8, "bold"),
            fg=HILLARY, bg=GREEN_CONNECTED,
            activeforeground=HILLARY, activebackground="#3d6648",
            bd=0, padx=10, pady=2, cursor="hand2",
            command=self._on_toggle_connection,
        )
        self.toggle_btn.pack(side="right", padx=(6, 0))

        self.char_dropdown_var = tk.StringVar()
        self.char_dropdown = ttk.Combobox(
            right, textvariable=self.char_dropdown_var,
            state="disabled", width=20,
            style="CV.TCombobox",
        )
        self.char_dropdown.pack(side="right", padx=(0, 4))
        self.char_dropdown.bind("<<ComboboxSelected>>", self._on_character_selected)

    # ------------------------------------------------------------------
    # Combat Header (persistent)
    # ------------------------------------------------------------------

    def _build_combat_header(self):
        self.header_frame = tk.Frame(self.root, bg=COMBAT_HEADER_BG, height=72)
        self.header_frame.pack(fill="x", side="top")
        self.header_frame.pack_propagate(False)

        # Bottom gold border
        tk.Frame(self.root, bg=DARK_GOLDENROD, height=2).pack(fill="x", side="top")

        # Left: name + subline
        left = tk.Frame(self.header_frame, bg=COMBAT_HEADER_BG)
        left.pack(side="left", padx=14, pady=8)

        self.header_name = tk.Label(
            left, text="—",
            fg=PARCHMENT_LIGHT, bg=COMBAT_HEADER_BG,
            font=("Georgia", 16, "bold"),
            anchor="w",
        )
        self.header_name.pack(anchor="w")

        self.header_subline = tk.Label(
            left, text="",
            fg=MUTED_GOLD, bg=COMBAT_HEADER_BG,
            font=("Georgia", 10),
            anchor="w",
        )
        self.header_subline.pack(anchor="w")

        # Right: combat stats
        right = tk.Frame(self.header_frame, bg=COMBAT_HEADER_BG)
        right.pack(side="right", padx=14, pady=8)

        self.combat_stats = {}
        for label_text in ["AC", "Init", "Spd", "Prof", "HP"]:
            block = tk.Frame(right, bg=COMBAT_HEADER_BG)
            block.pack(side="left", padx=5)

            lbl = tk.Label(
                block, text=label_text.upper(),
                fg=MUTED_GOLD, bg=COMBAT_HEADER_BG,
                font=("Segoe UI", 8),
            )
            lbl.pack()

            val_color = "#6B8E5A" if label_text == "HP" else PARCHMENT_LIGHT
            val = tk.Label(
                block, text="—",
                fg=val_color, bg=COMBAT_HEADER_BG,
                font=("Georgia", 16, "bold"),
            )
            val.pack()

            self.combat_stats[label_text] = val

    def _clear_combat_header(self):
        self.header_name.configure(text="—")
        self.header_subline.configure(text="")
        for val in self.combat_stats.values():
            val.configure(text="—")

    def _update_combat_header(self, char):
        if not char:
            self._clear_combat_header()
            return

        name = (char.get("name") or "Unknown").upper()
        self.header_name.configure(text=name)

        race = char.get("race") or ""
        cls = char.get("class") or ""
        level = char.get("level") or ""
        alignment = char.get("alignment") or ""
        subline_parts = [p for p in [race, f"{cls} {level}" if cls else "", alignment] if p]
        self.header_subline.configure(text=" \u00b7 ".join(subline_parts))

        ac = char.get("armor_class")
        self.combat_stats["AC"].configure(text=str(ac) if ac else "—")

        init = char.get("initiative_bonus")
        self.combat_stats["Init"].configure(
            text=fmt_mod(init) if init is not None else "—"
        )

        spd = char.get("speed")
        self.combat_stats["Spd"].configure(text=str(spd) if spd else "—")

        prof = char.get("proficiency_bonus")
        self.combat_stats["Prof"].configure(
            text=fmt_mod(prof) if prof is not None else "—"
        )

        hp_cur = char.get("hit_point_current")
        hp_max = char.get("hit_point_max")
        if hp_cur is not None and hp_max is not None:
            self.combat_stats["HP"].configure(text=f"{hp_cur}/{hp_max}")
        else:
            self.combat_stats["HP"].configure(text="—")

        # Version indicator
        if self.viewing_version is not None:
            ver_text = f" (v{self.viewing_version})"
            self.header_name.configure(text=name + ver_text)

    # ------------------------------------------------------------------
    # Tab Bar
    # ------------------------------------------------------------------

    def _build_tab_bar(self):
        bar_wrapper = tk.Frame(self.root, bg=MILLBROOK)
        bar_wrapper.pack(fill="x", side="top")

        self.tab_bar = tk.Frame(bar_wrapper, bg=BIRCH, height=36)
        self.tab_bar.pack(fill="x", side="top", padx=0, pady=(0, 1))
        self.tab_bar.pack_propagate(False)

        # Left side: tabs (rebuilt dynamically per character)
        self.tabs_frame = tk.Frame(self.tab_bar, bg=BIRCH)
        self.tabs_frame.pack(side="left", padx=10, pady=0)

        self.tab_buttons = {}
        self._current_tab_names = list(TAB_NAMES_BASE)
        self._build_tab_buttons()

        # Right side: version dropdown
        ver_frame = tk.Frame(self.tab_bar, bg=BIRCH)
        ver_frame.pack(side="right", padx=10)

        self.ver_dropdown_var = tk.StringVar()
        self.ver_dropdown = ttk.Combobox(
            ver_frame, textvariable=self.ver_dropdown_var,
            state="disabled", width=18,
            style="CV.TCombobox",
        )
        self.ver_dropdown.pack(side="right")
        self.ver_dropdown.bind("<<ComboboxSelected>>", self._on_version_selected)

        self._style_tabs()

    def _build_tab_buttons(self):
        """Create tab buttons for the current tab list."""
        for btn in self.tab_buttons.values():
            btn.destroy()
        self.tab_buttons = {}
        for name in self._current_tab_names:
            btn = tk.Button(
                self.tabs_frame, text=name,
                font=("Segoe UI", 9),
                bd=0, padx=10, pady=6, cursor="hand2",
                command=lambda n=name: self._switch_tab(n),
            )
            btn.pack(side="left")
            self.tab_buttons[name] = btn
        self._style_tabs()

    def _update_tabs_for_character(self, char):
        """Add or remove Spells tab based on character class/subclass."""
        cls = (char.get("class") or "") if char else ""
        subcls = (char.get("subclass") or "") if char else ""
        is_caster = cls in CASTER_CLASSES or subcls in CASTER_CLASSES

        new_tabs = list(TAB_NAMES_BASE)
        if is_caster:
            new_tabs.append("Spells")

        if new_tabs != self._current_tab_names:
            self._current_tab_names = new_tabs
            # If active tab was Spells but character isn't a caster, reset
            if self.active_tab not in new_tabs:
                self.active_tab = "Stats"
            self._build_tab_buttons()

    def _style_tabs(self):
        for name, btn in self.tab_buttons.items():
            if name == self.active_tab:
                btn.configure(
                    fg=DARK_GOLDENROD, bg=BIRCH,
                    activeforeground=DARK_GOLDENROD, activebackground=BIRCH,
                )
            else:
                btn.configure(
                    fg=MUTED_GOLD, bg=BIRCH,
                    activeforeground=PARCHMENT_LIGHT, activebackground=BIRCH,
                )

    def _switch_tab(self, tab_name):
        if tab_name == self.active_tab:
            return
        self.active_tab = tab_name
        self._style_tabs()
        self._render_tab()

    # ------------------------------------------------------------------
    # Tab Content Area
    # ------------------------------------------------------------------

    def _build_tab_content(self):
        container = tk.Frame(self.root, bg=BIRCH)
        container.pack(fill="both", expand=True, padx=10, pady=(6, 4))

        self.canvas = tk.Canvas(
            container, bg=HILLARY, highlightthickness=1,
            highlightbackground=MILLBROOK, borderwidth=0,
        )

        self.scrollbar = tk.Scrollbar(
            container, orient="vertical", command=self.canvas.yview,
            bg=MILLBROOK, troughcolor=BIRCH, activebackground=COSTA_DEL_SOL,
        )

        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all(
            "<MouseWheel>", self._on_mousewheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all(
            "<MouseWheel>"))

    # ------------------------------------------------------------------
    # Status Bar
    # ------------------------------------------------------------------

    def _build_status_bar(self):
        bar_wrapper = tk.Frame(self.root, bg=MILLBROOK)
        bar_wrapper.pack(fill="x", side="bottom")

        bar = tk.Frame(bar_wrapper, bg=BIRCH, height=28)
        bar.pack(fill="x", side="bottom", padx=0, pady=(1, 0))
        bar.pack_propagate(False)

        self.status_left = tk.Label(
            bar, text="—", fg=MUTED_GOLD, bg=BIRCH,
            font=("Segoe UI", 9),
        )
        self.status_left.pack(side="left", padx=12, pady=4)

        self.status_right = tk.Label(
            bar, text="", fg=MUTED_GOLD, bg=BIRCH,
            font=("Segoe UI", 9),
        )
        self.status_right.pack(side="right", padx=12, pady=4)

    def _update_status_bar(self, char):
        if not char:
            self.status_left.configure(text="—")
            self.status_right.configure(text="")
            return

        source = char.get("source", "SRD 5.1")
        campaign = char.get("campaign", "")
        self.status_left.configure(text=f"Source: {source} \u00b7 {campaign}")

        cls = char.get("class") or ""
        level = char.get("level") or ""
        xp = char.get("experience_points") or 0
        self.status_right.configure(text=f"{cls} {level} \u00b7 {xp:,} XP")

    # ------------------------------------------------------------------
    # Connection logic (same pattern as Bestiary)
    # ------------------------------------------------------------------

    def _on_toggle_connection(self):
        if self._connecting:
            return
        if self.conn:
            self._do_disconnect()
        else:
            self._do_connect()

    def _do_connect(self):
        if self._connecting:
            return
        self._connecting = True
        self.toggle_btn.configure(text="...", state="disabled", bg=COSTA_DEL_SOL)
        self.status_left.configure(text="Connecting...")

        def bg_connect():
            try:
                conn = connect()
                characters = fetch_character_names(conn)
                count = fetch_character_count(conn)
                self.root.after(0, self._on_connected, conn, characters, count)
            except Exception as e:
                self.root.after(0, self._on_connect_failed, str(e))

        t = threading.Thread(target=bg_connect, daemon=True)
        t.start()

    def _on_connected(self, conn, characters, count):
        self.conn = conn
        self.character_list = characters
        self.character_count = count
        self._connecting = False

        self._draw_dot(GREEN_CONNECTED)
        self.server_label.configure(fg=HILLARY)

        names = [name for _, name in self.character_list]
        self.char_dropdown["values"] = names
        self.char_dropdown.configure(
            state="readonly" if names else "disabled"
        )

        self.toggle_btn.configure(
            text="Disconnect", state="normal",
            bg=MILLBROOK, activebackground=COSTA_DEL_SOL,
        )
        self.status_left.configure(text=f"Connected \u00b7 {count} characters")

        # Tavola
        try:
            tavola_integration.report_state(
                "character_viewer", "Character Viewer",
                "running", self.root.winfo_id(),
            )
        except Exception:
            pass

        # Load first character
        if self.character_list:
            self.char_dropdown.current(0)
            self._on_character_selected(None)

    def _on_connect_failed(self, error: str):
        self._connecting = False
        self._draw_dot(RED_DISCONNECTED)
        self.server_label.configure(fg=COSTA_DEL_SOL)

        self.toggle_btn.configure(
            text="Connect", state="normal",
            bg=GREEN_CONNECTED, activebackground="#3d6648",
        )

        short = error.split("\n")[0][:80]
        self.status_left.configure(text=f"Failed: {short}")
        self._show_disconnected()

    def _do_disconnect(self):
        if self.conn:
            try:
                self.conn.close()
            except Exception:
                pass
            self.conn = None

        self.character_list = []
        self.character_count = 0
        self.current_character = None
        self.version_list = []
        self.viewing_version = None

        self._draw_dot(RED_DISCONNECTED)
        self.server_label.configure(fg=COSTA_DEL_SOL)

        self.char_dropdown.set("")
        self.char_dropdown["values"] = []
        self.char_dropdown.configure(state="disabled")
        self.ver_dropdown.set("")
        self.ver_dropdown["values"] = []
        self.ver_dropdown.configure(state="disabled")

        self.toggle_btn.configure(
            text="Connect", state="normal",
            bg=GREEN_CONNECTED, activebackground="#3d6648",
        )

        self._clear_combat_header()
        self._update_status_bar(None)
        self._show_disconnected()

    # ------------------------------------------------------------------
    # Character selection
    # ------------------------------------------------------------------

    def _on_character_selected(self, event):
        idx = self.char_dropdown.current()
        if idx < 0 or idx >= len(self.character_list):
            return
        char_id, char_name = self.character_list[idx]
        self.viewing_version = None

        def do_fetch():
            try:
                char = fetch_character(self.conn, char_id)
                versions = fetch_character_versions(self.conn, char_id)
                self.root.after(0, self._display_character, char, versions)
            except Exception as e:
                self.root.after(0, self._on_query_failed, str(e))

        t = threading.Thread(target=do_fetch, daemon=True)
        t.start()

    def _display_character(self, char, versions):
        self.current_character = char
        self.version_list = versions
        self._update_tabs_for_character(char)

        # Populate version dropdown
        if versions:
            ver_labels = []
            for v, ts, src, notes in versions:
                date_str = ts.strftime("%b %d") if ts else ""
                label = f"v{v} — {date_str}"
                if notes:
                    label += f" ({notes})"
                ver_labels.append(label)
            self.ver_dropdown["values"] = ver_labels
            self.ver_dropdown.configure(state="readonly")
            self.ver_dropdown.current(0)  # Latest version selected
        else:
            self.ver_dropdown.set("")
            self.ver_dropdown["values"] = []
            self.ver_dropdown.configure(state="disabled")

        self._update_combat_header(char)
        self._update_status_bar(char)
        self._render_tab()

    def _on_version_selected(self, event):
        idx = self.ver_dropdown.current()
        if idx < 0 or idx >= len(self.version_list):
            return

        version_num = self.version_list[idx][0]
        current_ver = self.current_character.get("current_version") if self.current_character else None

        # If selecting the latest version, show current character data
        if current_ver is not None and version_num == current_ver:
            self.viewing_version = None
            self._update_combat_header(self.current_character)
            self._update_status_bar(self.current_character)
            self._render_tab()
            return

        # Otherwise load historical snapshot
        char_id = self.current_character.get("id") if self.current_character else None
        if not char_id:
            return
        self.viewing_version = version_num

        def do_fetch():
            try:
                snapshot = fetch_character_version_snapshot(
                    self.conn, char_id, version_num
                )
                self.root.after(0, self._display_version, snapshot, version_num)
            except Exception as e:
                self.root.after(0, self._on_query_failed, str(e))

        t = threading.Thread(target=do_fetch, daemon=True)
        t.start()

    def _display_version(self, snapshot, version_num):
        if not snapshot:
            return
        self.viewing_version = version_num
        self._update_combat_header(snapshot)
        self._update_status_bar(snapshot)
        self._render_tab(char_override=snapshot)

    def _on_query_failed(self, error: str):
        self.canvas.delete("all")
        self.canvas.create_text(
            20, 30, text=f"Query failed: {error[:80]}",
            fill=BIRCH, font=("Georgia", 11), anchor="nw",
            width=self.canvas.winfo_width() - 40,
        )

    # ------------------------------------------------------------------
    # Disconnected placeholder
    # ------------------------------------------------------------------

    def _show_disconnected(self):
        self.canvas.delete("all")
        self.canvas.update_idletasks()
        w = self.canvas.winfo_width() or 480
        h = self.canvas.winfo_height() or 400

        pad = 30
        self.canvas.create_rectangle(
            pad, pad, w - pad, h - pad,
            outline=COSTA_DEL_SOL, width=1, dash=(6, 4),
        )
        self.canvas.create_text(
            w // 2, h // 2,
            text="Not connected",
            font=("Georgia", 16, "italic"),
            fill=COSTA_DEL_SOL, anchor="center",
        )

    # ------------------------------------------------------------------
    # Tab rendering
    # ------------------------------------------------------------------

    def _render_tab(self, char_override=None):
        char = char_override or self.current_character
        self.canvas.delete("all")

        if not char:
            if not self.conn:
                self._show_disconnected()
            return

        self._y = 36
        self._cw = self.canvas.winfo_width() or 480
        self._tw = self._cw - 40  # text width with padding

        renderer = {
            "Stats": self._render_stats,
            "Skills": self._render_skills,
            "Combat": self._render_combat,
            "Gear": self._render_gear,
            "Features": self._render_features,
            "Spells": self._render_spells,
        }.get(self.active_tab, self._render_stats)

        renderer(char)
        bbox = self.canvas.bbox("all")
        if bbox:
            self.canvas.configure(scrollregion=(0, 0, bbox[2], bbox[3] + 16))
        else:
            self.canvas.configure(scrollregion=(0, 0, self._cw, self._y))
        self.canvas.yview_moveto(0)

    # --- Drawing helpers ---

    def _draw_text(self, x, text, font, color, anchor="nw", width=None):
        w = width or self._tw
        item = self.canvas.create_text(
            x, self._y, text=text, font=font, fill=color,
            anchor=anchor, width=w,
        )
        bbox = self.canvas.bbox(item)
        if bbox:
            self._y = bbox[3] + 4
        return item

    def _draw_divider(self, color=MILLBROOK, pad=6):
        self._y += pad
        self.canvas.create_line(
            20, self._y, self._cw - 20, self._y,
            fill=color, width=1,
        )
        self._y += pad + 2

    def _draw_section_label(self, text):
        self._draw_text(20, text, ("Segoe UI", 9, "bold"), MILLBROOK)
        self._y += 2

    # --- Stats Tab ---

    def _render_stats(self, char):
        # Ability scores in 6-column grid
        abilities = ["STR", "DEX", "CON", "INT", "WIS", "CHA"]
        box_w = (self._cw - 40) // 6
        start_x = 20
        casting_ability = (char.get("spellcasting_ability") or "").upper()[:3]
        # Map full names to abbreviations
        cast_map = {"STRENGTH": "STR", "DEXTERITY": "DEX", "CONSTITUTION": "CON",
                     "INTELLIGENCE": "INT", "WISDOM": "WIS", "CHARISMA": "CHA"}
        if casting_ability in cast_map.values():
            pass
        elif char.get("spellcasting_ability", "") in cast_map:
            casting_ability = cast_map[char["spellcasting_ability"]]
        else:
            # Try first 3 chars
            casting_ability = (char.get("spellcasting_ability") or "")[:3].upper()

        box_top = self._y
        box_height = 64

        for i, ab in enumerate(abilities):
            bx = start_x + i * box_w
            score = char.get(ABILITY_MAP[ab])
            mod = ability_modifier(score)
            is_casting = (ab == casting_ability)

            border_color = "#6B8E5A" if is_casting else MILLBROOK

            # Box background
            self.canvas.create_rectangle(
                bx + 2, box_top, bx + box_w - 2, box_top + box_height,
                fill=PARCHMENT_DARK, outline=border_color, width=1,
            )

            # Label
            self.canvas.create_text(
                bx + box_w // 2, box_top + 10, text=ab,
                font=("Segoe UI", 9), fill=MILLBROOK, anchor="center",
            )

            # Score
            score_color = "#6B8E5A" if is_casting else BIRCH
            self.canvas.create_text(
                bx + box_w // 2, box_top + 30, text=str(score or "—"),
                font=("Georgia", 18, "bold"), fill=score_color, anchor="center",
            )

            # Modifier
            self.canvas.create_text(
                bx + box_w // 2, box_top + 52, text=fmt_mod(mod),
                font=("Georgia", 10), fill=COSTA_DEL_SOL, anchor="center",
            )

        self._y = box_top + box_height + 8

        # Saving throws divider
        self._draw_divider(DARK_GOLDENROD, pad=4)
        self._draw_section_label("SAVING THROWS")

        save_profs = set(char.get("saving_throw_proficiencies") or [])
        prof_bonus = char.get("proficiency_bonus") or 2
        col_w = (self._cw - 40) // 3
        row_y = self._y

        for i, ab in enumerate(abilities):
            col = i % 3
            row = i // 3
            sx = 20 + col * col_w
            sy = row_y + row * 20

            score = char.get(ABILITY_MAP[ab])
            mod = ability_modifier(score)
            is_prof = ab in save_profs
            total = mod + (prof_bonus if is_prof else 0)

            prefix = "\u25cf " if is_prof else "  "
            text = f"{prefix}{ab} {fmt_mod(total)}"
            color = BIRCH if is_prof else COSTA_DEL_SOL
            weight = "bold" if is_prof else "normal"

            self.canvas.create_text(
                sx, sy, text=text,
                font=("Georgia", 10, weight), fill=color, anchor="nw",
            )

        self._y = row_y + 44

        # Proficiencies & Languages
        self._draw_divider(MILLBROOK, pad=4)
        self._draw_section_label("PROFICIENCIES & LANGUAGES")

        prof_sections = [
            ("Armor", char.get("armor_proficiencies")),
            ("Weapons", char.get("weapon_proficiencies")),
            ("Tools", char.get("tool_proficiencies")),
            ("Languages", char.get("languages")),
        ]

        for label, values in prof_sections:
            if not values:
                continue
            if isinstance(values, list):
                val_text = ", ".join(values)
            else:
                val_text = str(values)
            self._draw_text(
                20, f"{label}:  {val_text}",
                ("Georgia", 10), BIRCH,
            )

    # --- Skills Tab ---

    def _render_skills(self, char):
        prof_bonus = char.get("proficiency_bonus") or 2
        skill_profs = set(char.get("skill_proficiencies") or [])
        expertise = set(char.get("expertise") or [])

        col_w = (self._cw - 40) // 2
        row_h = 22
        start_y = self._y

        for i, (skill_name, ability_abbr) in enumerate(SKILLS):
            col = i % 2
            row = i // 2
            sx = 20 + col * col_w
            sy = start_y + row * row_h

            score = char.get(ABILITY_MAP[ability_abbr])
            mod = ability_modifier(score)

            is_prof = skill_name in skill_profs
            is_expert = skill_name in expertise
            bonus = prof_bonus * (2 if is_expert else 1) if (is_prof or is_expert) else 0
            total = mod + bonus

            prefix = "\u25cf " if is_prof else "  "
            color = BIRCH if is_prof else COSTA_DEL_SOL
            weight = "bold" if is_prof else "normal"

            # Skill name + ability
            self.canvas.create_text(
                sx, sy,
                text=f"{prefix}{skill_name} ({ability_abbr})",
                font=("Georgia", 9, weight), fill=color, anchor="nw",
            )

            # Modifier on right
            self.canvas.create_text(
                sx + col_w - 10, sy,
                text=fmt_mod(total),
                font=("Georgia", 10, weight), fill=color, anchor="ne",
            )

            # Row divider
            if col == 0:
                self.canvas.create_line(
                    20, sy + row_h - 2, self._cw - 20, sy + row_h - 2,
                    fill=PARCHMENT_DARK, width=1,
                )

        self._y = start_y + (len(SKILLS) // 2) * row_h + 8

        # Passive scores (use DB override if set, else calculate)
        self._draw_divider(MILLBROOK, pad=4)

        wis_score = char.get(ABILITY_MAP["WIS"])
        wis_mod = ability_modifier(wis_score)
        int_score = char.get(ABILITY_MAP["INT"])
        int_mod = ability_modifier(int_score)

        perception_prof = "Perception" in skill_profs
        investigation_prof = "Investigation" in skill_profs

        passive_perc = char.get("passive_perception")
        if passive_perc is None:
            passive_perc = 10 + wis_mod + (prof_bonus if perception_prof else 0)
        passive_inv = char.get("passive_investigation")
        if passive_inv is None:
            passive_inv = 10 + int_mod + (prof_bonus if investigation_prof else 0)

        self._draw_text(
            20,
            f"Passive Perception: {passive_perc}  \u00b7  Passive Investigation: {passive_inv}",
            ("Georgia", 10), MILLBROOK,
        )

    # --- Combat Tab ---

    # Combat palette
    HP_GREEN = "#6B8E5A"        # Muted forest green — HP current value, up arrows
    HP_BROWN = "#8B4513"        # SaddleBrown — down arrows

    def _make_arrow(self, cx, cy, direction, color, tag):
        """Draw a small up or down triangle arrow on the canvas, return the item id."""
        size = 8
        if direction == "up":
            points = [cx, cy - size, cx - size, cy + size, cx + size, cy + size]
        else:
            points = [cx, cy + size, cx - size, cy - size, cx + size, cy - size]
        item = self.canvas.create_polygon(
            points, fill=color, outline=color, tags=(tag,),
        )
        return item

    def _adjust_hp(self, delta):
        """Adjust current HP by delta, clamped to [0, max]."""
        char = self.current_character
        if not char or not self.conn:
            return
        hp_cur = char.get("hit_point_current") or 0
        hp_max = char.get("hit_point_max") or 0
        new_hp = max(0, min(hp_cur + delta, hp_max))
        if new_hp == hp_cur:
            return
        char["hit_point_current"] = new_hp

        def do_update():
            try:
                update_character_field(self.conn, char["id"], "hit_point_current", new_hp)
            except Exception:
                pass
            self.root.after(0, self._refresh_combat)

        threading.Thread(target=do_update, daemon=True).start()

    def _adjust_temp_hp(self, delta):
        """Adjust temp HP by delta, clamped to >= 0."""
        char = self.current_character
        if not char or not self.conn:
            return
        temp_hp = char.get("hit_point_temp") or 0
        new_temp = max(0, temp_hp + delta)
        if new_temp == temp_hp:
            return
        char["hit_point_temp"] = new_temp

        def do_update():
            try:
                update_character_field(self.conn, char["id"], "hit_point_temp", new_temp)
            except Exception:
                pass
            self.root.after(0, self._refresh_combat)

        threading.Thread(target=do_update, daemon=True).start()

    def _toggle_death_save(self, save_type, index):
        """Toggle a death save circle. save_type is 'successes' or 'failures'."""
        char = self.current_character
        if not char or not self.conn:
            return
        field = f"death_save_{save_type}"
        current = char.get(field) or 0
        # If clicking a filled circle at or below current count, reduce to that index
        # If clicking an unfilled circle, fill up to that index + 1
        if index < current:
            new_val = index
        else:
            new_val = index + 1
        new_val = max(0, min(3, new_val))
        char[field] = new_val

        def do_update():
            try:
                update_character_field(self.conn, char["id"], field, new_val)
            except Exception:
                pass
            self.root.after(0, self._refresh_combat)

        threading.Thread(target=do_update, daemon=True).start()

    def _refresh_combat(self):
        """Re-render combat tab and update header without re-fetching from DB."""
        self._update_combat_header(self.current_character)
        if self.active_tab == "Combat":
            self._render_tab()

    def _render_combat(self, char):
        # Hit Points boxes
        box_w = (self._cw - 50) // 2
        box_h = 50
        box_top = self._y

        # Current/Max HP box
        self.canvas.create_rectangle(
            20, box_top, 20 + box_w, box_top + box_h,
            fill=PARCHMENT_DARK, outline=MILLBROOK, width=1,
        )
        self.canvas.create_text(
            20 + box_w // 2, box_top + 12, text="HIT POINTS",
            font=("Segoe UI", 8), fill=MILLBROOK, anchor="center",
        )
        hp_cur = char.get("hit_point_current") or 0
        hp_max = char.get("hit_point_max") or 0
        self.canvas.create_text(
            20 + box_w // 2, box_top + 34,
            text=f"{hp_cur}",
            font=("Georgia", 18, "bold"), fill=self.HP_GREEN, anchor="center",
        )
        self.canvas.create_text(
            20 + box_w // 2 + 24, box_top + 38,
            text=f"/ {hp_max}",
            font=("Georgia", 11), fill=COSTA_DEL_SOL, anchor="w",
        )

        # HP up/down arrows
        arrow_up = self._make_arrow(
            32, box_top + box_h // 2, "up", self.HP_GREEN, "hp_up",
        )
        arrow_dn = self._make_arrow(
            52, box_top + box_h // 2, "down", self.HP_BROWN, "hp_dn",
        )
        self.canvas.tag_bind("hp_up", "<Button-1>", lambda e: self._adjust_hp(1))
        self.canvas.tag_bind("hp_dn", "<Button-1>", lambda e: self._adjust_hp(-1))
        # Cursor hand on hover
        self.canvas.tag_bind("hp_up", "<Enter>",
                             lambda e: self.canvas.configure(cursor="hand2"))
        self.canvas.tag_bind("hp_up", "<Leave>",
                             lambda e: self.canvas.configure(cursor=""))
        self.canvas.tag_bind("hp_dn", "<Enter>",
                             lambda e: self.canvas.configure(cursor="hand2"))
        self.canvas.tag_bind("hp_dn", "<Leave>",
                             lambda e: self.canvas.configure(cursor=""))

        # Temp HP box
        temp_x = 30 + box_w
        self.canvas.create_rectangle(
            temp_x, box_top, temp_x + box_w, box_top + box_h,
            fill=PARCHMENT_DARK, outline=MILLBROOK, width=1,
        )
        self.canvas.create_text(
            temp_x + box_w // 2, box_top + 12, text="TEMP HP",
            font=("Segoe UI", 8), fill=MILLBROOK, anchor="center",
        )
        temp_hp = char.get("hit_point_temp") or 0
        self.canvas.create_text(
            temp_x + box_w // 2, box_top + 34,
            text=str(temp_hp),
            font=("Georgia", 18, "bold"), fill=BIRCH, anchor="center",
        )

        # Temp HP up/down arrows
        self._make_arrow(
            temp_x + 12, box_top + box_h // 2, "up", self.HP_GREEN, "thp_up",
        )
        self._make_arrow(
            temp_x + 32, box_top + box_h // 2, "down", self.HP_BROWN, "thp_dn",
        )
        self.canvas.tag_bind("thp_up", "<Button-1>", lambda e: self._adjust_temp_hp(1))
        self.canvas.tag_bind("thp_dn", "<Button-1>", lambda e: self._adjust_temp_hp(-1))
        self.canvas.tag_bind("thp_up", "<Enter>",
                             lambda e: self.canvas.configure(cursor="hand2"))
        self.canvas.tag_bind("thp_up", "<Leave>",
                             lambda e: self.canvas.configure(cursor=""))
        self.canvas.tag_bind("thp_dn", "<Enter>",
                             lambda e: self.canvas.configure(cursor="hand2"))
        self.canvas.tag_bind("thp_dn", "<Leave>",
                             lambda e: self.canvas.configure(cursor=""))

        self._y = box_top + box_h + 10

        # Hit dice
        hd_total = char.get("hit_dice_total") or "—"
        hd_remaining = char.get("hit_dice_remaining") or "—"
        self._draw_text(
            20, f"Hit Dice: {hd_remaining} / {hd_total}",
            ("Georgia", 10), BIRCH,
        )

        # ── Death Saves section ──
        self._draw_section_label("DEATH SAVES")

        ds_y = self._y
        successes = char.get("death_save_successes") or 0
        failures = char.get("death_save_failures") or 0
        circle_d = 22  # diameter
        circle_gap = 6
        half_w = (self._cw - 40) // 2

        # Successes (left side)
        self.canvas.create_text(
            20, ds_y + 4, text="Successes",
            font=("Segoe UI", 9), fill=MILLBROOK, anchor="nw",
        )
        succ_start_x = 100
        for i in range(3):
            cx = succ_start_x + i * (circle_d + circle_gap)
            tag = f"ds_s_{i}"
            if i < successes:
                # Filled success — green circle with shield icon
                self.canvas.create_oval(
                    cx, ds_y, cx + circle_d, ds_y + circle_d,
                    fill=self.HP_GREEN, outline=MILLBROOK, width=1, tags=(tag,),
                )
                self.canvas.create_text(
                    cx + circle_d // 2, ds_y + circle_d // 2,
                    text="\u26E8", font=("Segoe UI", 10), fill=PARCHMENT_LIGHT,
                    anchor="center", tags=(tag,),
                )
            else:
                # Empty circle
                self.canvas.create_oval(
                    cx, ds_y, cx + circle_d, ds_y + circle_d,
                    fill=PARCHMENT_DARK, outline=MILLBROOK, width=2, tags=(tag,),
                )
            idx = i
            self.canvas.tag_bind(tag, "<Button-1>",
                                 lambda e, ii=idx: self._toggle_death_save("successes", ii))
            self.canvas.tag_bind(tag, "<Enter>",
                                 lambda e: self.canvas.configure(cursor="hand2"))
            self.canvas.tag_bind(tag, "<Leave>",
                                 lambda e: self.canvas.configure(cursor=""))

        # Failures (right side)
        fail_label_x = 20 + half_w + 10
        self.canvas.create_text(
            fail_label_x, ds_y + 4, text="Failures",
            font=("Segoe UI", 9), fill=MILLBROOK, anchor="nw",
        )
        fail_start_x = fail_label_x + 65
        for i in range(3):
            cx = fail_start_x + i * (circle_d + circle_gap)
            tag = f"ds_f_{i}"
            if i < failures:
                # Filled failure — brown circle with skull
                self.canvas.create_oval(
                    cx, ds_y, cx + circle_d, ds_y + circle_d,
                    fill=self.HP_BROWN, outline=MILLBROOK, width=1, tags=(tag,),
                )
                skull_size = 11 if i == 0 else 10
                self.canvas.create_text(
                    cx + circle_d // 2, ds_y + circle_d // 2,
                    text="\u2620", font=("Segoe UI", skull_size), fill=PARCHMENT_LIGHT,
                    anchor="center", tags=(tag,),
                )
            else:
                # Empty circle
                self.canvas.create_oval(
                    cx, ds_y, cx + circle_d, ds_y + circle_d,
                    fill=PARCHMENT_DARK, outline=MILLBROOK, width=2, tags=(tag,),
                )
            idx = i
            self.canvas.tag_bind(tag, "<Button-1>",
                                 lambda e, ii=idx: self._toggle_death_save("failures", ii))
            self.canvas.tag_bind(tag, "<Enter>",
                                 lambda e: self.canvas.configure(cursor="hand2"))
            self.canvas.tag_bind(tag, "<Leave>",
                                 lambda e: self.canvas.configure(cursor=""))

        self._y = ds_y + circle_d + 10

        # ── Saving Throws grid ──
        self._draw_section_label("SAVING THROWS")

        abilities = ["STR", "DEX", "CON", "INT", "WIS", "CHA"]
        save_profs = set(char.get("saving_throw_proficiencies") or [])
        prof_bonus = char.get("proficiency_bonus") or 2
        col_w = (self._cw - 50) // 3
        cell_h = 28
        grid_x = 20
        grid_y = self._y

        for i, ab in enumerate(abilities):
            col = i % 3
            row = i // 3
            cx = grid_x + col * (col_w + 5)
            cy = grid_y + row * (cell_h + 4)

            score = char.get(ABILITY_MAP[ab])
            mod = ability_modifier(score)
            is_prof = ab in save_profs
            total = mod + (prof_bonus if is_prof else 0)

            # Cell background
            self.canvas.create_rectangle(
                cx, cy, cx + col_w, cy + cell_h,
                fill=PARCHMENT_DARK, outline="", width=0,
            )

            # Proficiency left border
            if is_prof:
                self.canvas.create_line(
                    cx, cy + 2, cx, cy + cell_h - 2,
                    fill=DARK_GOLDENROD, width=3,
                )

            # Modifier value
            self.canvas.create_text(
                cx + 6, cy + cell_h // 2,
                text=fmt_mod(total),
                font=("Georgia", 11, "bold"), fill=BIRCH, anchor="w",
            )

            # Ability name
            ab_full = ABILITY_MAP[ab].capitalize()
            name_color = BIRCH if is_prof else COSTA_DEL_SOL
            self.canvas.create_text(
                cx + 36, cy + cell_h // 2,
                text=ab_full,
                font=("Georgia", 10), fill=name_color, anchor="w",
            )

        self._y = grid_y + 2 * (cell_h + 4) + 6

        # Inspiration
        inspiration = char.get("inspiration", False)
        if inspiration:
            self._draw_text(
                20, "\u2726 Inspired",
                ("Georgia", 10, "bold"), DARK_GOLDENROD,
            )

        # Divider before attacks
        self._draw_divider(DARK_GOLDENROD, pad=4)

        # Attacks table
        attacks = char.get("attacks") or []
        if isinstance(attacks, str):
            import json
            try:
                attacks = json.loads(attacks)
            except Exception:
                attacks = []

        if attacks:
            self._draw_section_label("ATTACKS")

            # Column positions and widths
            col_defs = [
                (20, 130),    # Name
                (155, 35),    # Atk
                (195, 150),   # Damage
                (350, 100),   # Range
            ]
            headers = ["Name", "Atk", "Damage", "Range"]
            for (cx, _), header in zip(col_defs, headers):
                self.canvas.create_text(
                    cx, self._y, text=header,
                    font=("Segoe UI", 8, "bold"), fill=MILLBROOK, anchor="nw",
                )
            self._y += 18

            for atk in attacks:
                vals = [
                    atk.get("name", ""),
                    atk.get("atk_bonus", ""),
                    atk.get("damage", ""),
                    atk.get("range", ""),
                ]
                row_top = self._y
                row_bottom = self._y
                for (cx, cw), val in zip(col_defs, vals):
                    item = self.canvas.create_text(
                        cx, row_top, text=val,
                        font=("Georgia", 10), fill=BIRCH, anchor="nw",
                        width=cw,
                    )
                    bbox = self.canvas.bbox(item)
                    if bbox and bbox[3] > row_bottom:
                        row_bottom = bbox[3]
                self._y = row_bottom + 4
                self.canvas.create_line(
                    20, self._y, self._cw - 20, self._y,
                    fill=PARCHMENT_DARK, width=1,
                )
                self._y += 4

    # --- Gear Tab ---

    def _render_gear(self, char):
        equipment = char.get("equipment") or {}
        if isinstance(equipment, str):
            import json
            try:
                equipment = json.loads(equipment)
            except Exception:
                equipment = {}

        # Currency
        currency = equipment.get("currency", {})
        if currency:
            self._draw_section_label("CURRENCY")
            coin_x = 20
            for coin in ["CP", "SP", "EP", "GP", "PP"]:
                val = currency.get(coin.lower(), 0)
                self.canvas.create_text(
                    coin_x, self._y, text=coin,
                    font=("Segoe UI", 9, "bold"), fill=MILLBROOK, anchor="nw",
                )
                self.canvas.create_text(
                    coin_x + 24, self._y, text=str(val),
                    font=("Georgia", 11), fill=BIRCH, anchor="nw",
                )
                coin_x += 70
            self._y += 24
            self._draw_divider(MILLBROOK, pad=4)

        # Two-column layout: Worn/Wielded | Carried/Packed
        worn = equipment.get("worn", [])
        carried = equipment.get("carried", [])

        col_w = (self._cw - 50) // 2

        if worn:
            self._draw_section_label("WORN / WIELDED")
            for item in worn:
                self._draw_text(20, f"\u2022 {item}", ("Georgia", 10), BIRCH)
                self.canvas.create_line(
                    20, self._y, 20 + col_w, self._y,
                    fill=PARCHMENT_DARK, width=1,
                )
                self._y += 2

        if carried:
            self._y += 4
            self._draw_section_label("CARRIED / PACKED")
            for item in carried:
                self._draw_text(20, f"\u2022 {item}", ("Georgia", 10), BIRCH)
                self.canvas.create_line(
                    20, self._y, 20 + col_w, self._y,
                    fill=PARCHMENT_DARK, width=1,
                )
                self._y += 2

    # --- Features Tab ---

    def _render_features(self, char):
        features = char.get("features") or []
        if isinstance(features, str):
            import json
            try:
                features = json.loads(features)
            except Exception:
                features = []

        # Group by source
        class_features = [f for f in features if f.get("source") == "class"]
        racial_traits = [f for f in features if f.get("source") == "race"]
        other_features = [f for f in features if f.get("source") not in ("class", "race")]

        if class_features:
            self._draw_section_label("CLASS FEATURES")
            for feat in class_features:
                self._draw_text(
                    20, feat.get("name", ""),
                    ("Georgia", 11, "italic"), BIRCH,
                )
                desc = feat.get("description", "")
                if desc:
                    self._draw_text(20, desc, ("Georgia", 9), COSTA_DEL_SOL)
                self._y += 6

        if racial_traits:
            self._draw_divider(MILLBROOK, pad=4)
            self._draw_section_label("RACIAL TRAITS")
            for feat in racial_traits:
                self._draw_text(
                    20, feat.get("name", ""),
                    ("Georgia", 11, "italic"), BIRCH,
                )
                desc = feat.get("description", "")
                if desc:
                    self._draw_text(20, desc, ("Georgia", 9), COSTA_DEL_SOL)
                self._y += 6

        if other_features:
            self._draw_divider(MILLBROOK, pad=4)
            self._draw_section_label("OTHER FEATURES")
            for feat in other_features:
                self._draw_text(
                    20, feat.get("name", ""),
                    ("Georgia", 11, "italic"), BIRCH,
                )
                desc = feat.get("description", "")
                if desc:
                    self._draw_text(20, desc, ("Georgia", 9), COSTA_DEL_SOL)
                self._y += 6

        # Personality section
        personality_fields = [
            ("Personality Traits", char.get("personality_traits")),
            ("Ideals", char.get("ideals")),
            ("Bonds", char.get("bonds")),
            ("Flaws", char.get("flaws")),
        ]

        has_personality = any(v for _, v in personality_fields)
        if has_personality:
            self._draw_divider(MILLBROOK, pad=4)
            self._draw_section_label("PERSONALITY")
            for label, value in personality_fields:
                if not value:
                    continue
                self._draw_text(
                    20, f"{label}:",
                    ("Georgia", 10, "bold"), MILLBROOK,
                )
                self._draw_text(20, value, ("Georgia", 10), BIRCH)
                self._y += 4

    # --- Spells Tab ---

    def _load_spell_cache(self, spells_known):
        """Batch-fetch all spell details from DB into cache."""
        if not self.conn or not spells_known:
            self._spell_cache = {}
            return
        all_names = []
        for level_spells in spells_known.values():
            if isinstance(level_spells, list):
                all_names.extend(level_spells)

        def do_fetch():
            try:
                cache = fetch_spells_by_names(self.conn, all_names)
                self.root.after(0, self._on_spells_loaded, cache)
            except Exception:
                self.root.after(0, self._on_spells_loaded, {})

        # Only fetch if cache is stale (different spell list)
        cached_names = set(self._spell_cache.keys())
        if set(all_names) != cached_names:
            threading.Thread(target=do_fetch, daemon=True).start()

    def _on_spells_loaded(self, cache):
        self._spell_cache = cache
        # Re-render if still on spells tab
        if self.active_tab == "Spells":
            self._render_tab()

    def _toggle_spell_expand(self, spell_name):
        """Toggle which spell is expanded, then re-render."""
        if self._expanded_spell == spell_name:
            self._expanded_spell = None
        else:
            self._expanded_spell = spell_name
        self._render_tab()

    ROW_BG = "#A89B72"
    ROW_HOVER = "#9E8E66"

    def _draw_spell_row(self, spell_name, components_str):
        """Draw a collapsed spell row. Returns the bottom y."""
        row_x = 20
        row_w = self._cw - 40
        row_h = 30
        ry = self._y
        tag = f"spell_{spell_name.replace(' ', '_')}"

        # Row background
        self.canvas.create_rectangle(
            row_x, ry, row_x + row_w, ry + row_h,
            fill=self.ROW_BG, outline="", width=0, tags=(tag,),
        )

        # Spell name
        self.canvas.create_text(
            row_x + 8, ry + row_h // 2,
            text=spell_name,
            font=("Georgia", 11, "bold"), fill=BIRCH, anchor="w",
            tags=(tag,),
        )

        # Right side: components + info button
        right_x = row_x + row_w - 8

        # Info button circle
        btn_r = 10
        btn_cx = right_x - btn_r
        btn_cy = ry + row_h // 2
        self.canvas.create_oval(
            btn_cx - btn_r, btn_cy - btn_r, btn_cx + btn_r, btn_cy + btn_r,
            fill=MILLBROOK, outline="", tags=(tag,),
        )
        self.canvas.create_text(
            btn_cx, btn_cy, text="i",
            font=("Georgia", 10, "bold"), fill=PARCHMENT_LIGHT, anchor="center",
            tags=(tag,),
        )

        # Component letters
        if components_str:
            comp_x = btn_cx - btn_r - 8
            self.canvas.create_text(
                comp_x, ry + row_h // 2,
                text=components_str,
                font=("Segoe UI", 9), fill=MILLBROOK, anchor="e",
                tags=(tag,),
            )

        # Click binding
        self.canvas.tag_bind(tag, "<Button-1>",
                             lambda e, n=spell_name: self._toggle_spell_expand(n))
        self.canvas.tag_bind(tag, "<Enter>", lambda e, t=tag: [
            self.canvas.itemconfigure(i, fill=self.ROW_HOVER)
            for i in self.canvas.find_withtag(t)
            if self.canvas.type(i) == "rectangle"
        ] or self.canvas.configure(cursor="hand2"))
        self.canvas.tag_bind(tag, "<Leave>", lambda e, t=tag: [
            self.canvas.itemconfigure(i, fill=self.ROW_BG)
            for i in self.canvas.find_withtag(t)
            if self.canvas.type(i) == "rectangle"
        ] or self.canvas.configure(cursor=""))

        self._y = ry + row_h + 2

    def _draw_spell_detail(self, spell_name):
        """Draw the expanded detail panel for a spell."""
        spell = self._spell_cache.get(spell_name)
        panel_x = 20
        panel_w = self._cw - 40
        panel_top = self._y

        if not spell:
            # Not found
            self._y += 4
            self.canvas.create_text(
                panel_x + panel_w // 2, self._y + 12,
                text="Spell details not found in SRD",
                font=("Georgia", 10, "italic"), fill=COSTA_DEL_SOL,
                anchor="center",
            )
            self._y += 30
            return

        # We'll draw content first, then size the background rectangle
        content_x = panel_x + 10
        content_w = panel_w - 20
        cy = panel_top + 10

        items = []  # track all items to find final height

        # School + level label
        level = spell.get("level", 0)
        school = (spell.get("school") or "").capitalize()
        if level == 0:
            level_str = f"{school} cantrip"
        else:
            ordinals = {1: "1st", 2: "2nd", 3: "3rd"}
            ord_str = ordinals.get(level, f"{level}th")
            level_str = f"{ord_str}-level {school.lower()}"
        item = self.canvas.create_text(
            content_x, cy, text=level_str,
            font=("Georgia", 9), fill=MILLBROOK, anchor="nw",
            width=content_w,
        )
        items.append(item)
        cy = self.canvas.bbox(item)[3] + 6

        # 2-column details grid
        casting_time = spell.get("casting_time") or "—"
        spell_range = spell.get("range") or "—"

        # Components — DB field already includes material desc in parens
        components = spell.get("components") or "—"

        # Duration — DB field may already say "Concentration"
        duration = spell.get("duration") or "—"
        if spell.get("concentration") and "oncentration" not in duration:
            duration = f"Concentration, {duration}"

        grid_data = [
            ("Casting time:", casting_time, "Range:", spell_range),
            ("Components:", components, "Duration:", duration),
        ]
        col2_x = content_x + content_w // 2

        for label_l, val_l, label_r, val_r in grid_data:
            # Left column
            item = self.canvas.create_text(
                content_x, cy, text=f"{label_l} {val_l}",
                font=("Georgia", 9), fill=BIRCH, anchor="nw",
                width=content_w // 2 - 4,
            )
            items.append(item)
            left_bottom = self.canvas.bbox(item)[3]
            # Right column
            item = self.canvas.create_text(
                col2_x, cy, text=f"{label_r} {val_r}",
                font=("Georgia", 9), fill=BIRCH, anchor="nw",
                width=content_w // 2 - 4,
            )
            items.append(item)
            right_bottom = self.canvas.bbox(item)[3]
            cy = max(left_bottom, right_bottom) + 4

        # Description
        desc = spell.get("description") or ""
        desc = desc.replace("\n", " ").strip()
        if desc:
            cy += 2
            item = self.canvas.create_text(
                content_x, cy, text=desc,
                font=("Georgia", 9), fill=COSTA_DEL_SOL, anchor="nw",
                width=content_w,
            )
            items.append(item)
            cy = self.canvas.bbox(item)[3] + 4

        # At higher levels
        higher = spell.get("at_higher_levels")
        if higher:
            higher = higher.replace("\n", " ").strip()
            item = self.canvas.create_text(
                content_x, cy, text=f"At Higher Levels. {higher}",
                font=("Georgia", 9), fill=COSTA_DEL_SOL, anchor="nw",
                width=content_w,
            )
            items.append(item)
            cy = self.canvas.bbox(item)[3] + 4

        panel_bottom = cy + 6

        # Draw background behind everything (lower it to back)
        bg = self.canvas.create_rectangle(
            panel_x, panel_top, panel_x + panel_w, panel_bottom,
            fill=self.ROW_BG, outline=MILLBROOK, width=1,
        )
        self.canvas.tag_lower(bg)

        self._y = panel_bottom + 2

    def _render_spells(self, char):
        import json as _json

        spells_known = char.get("spells_known")
        if isinstance(spells_known, str):
            try:
                spells_known = _json.loads(spells_known)
            except Exception:
                spells_known = None

        spell_slots = char.get("spell_slots")
        if isinstance(spell_slots, str):
            try:
                spell_slots = _json.loads(spell_slots)
            except Exception:
                spell_slots = None

        # Header
        self._draw_text(
            20, "SPELLBOOK",
            ("Segoe UI", 13, "bold"), DARK_GOLDENROD,
        )

        # Empty state
        has_spells = spells_known and any(spells_known.values())
        if not has_spells:
            self._y += 40
            self.canvas.create_text(
                self._cw // 2, self._y,
                text="The arcane mysteries are\u2026 still a mystery to you.",
                font=("Georgia", 11, "italic"), fill=COSTA_DEL_SOL,
                anchor="center", width=self._tw,
            )
            self._y += 30
            return

        # Summary line
        sc_class = char.get("spellcasting_class") or ""
        sc_ability = char.get("spellcasting_ability") or ""
        sc_dc = char.get("spell_save_dc")
        sc_atk = char.get("spell_attack_bonus")
        summary_parts = [sc_class, sc_ability]
        if sc_dc is not None:
            summary_parts.append(f"Save DC {sc_dc}")
        if sc_atk is not None:
            summary_parts.append(f"Attack {fmt_mod(sc_atk)}")
        self._draw_text(
            20, " \u00b7 ".join(p for p in summary_parts if p),
            ("Georgia", 10), MILLBROOK,
        )
        self._y += 4

        # Load spell cache if needed
        self._load_spell_cache(spells_known)

        # Build ordered level groups: cantrips first, then 1, 2, 3...
        level_order = []
        if "cantrips" in spells_known and spells_known["cantrips"]:
            level_order.append(("cantrips", "CANTRIPS", spells_known["cantrips"]))
        for lvl in sorted(
            [k for k in spells_known.keys() if k.isdigit()],
            key=lambda k: int(k),
        ):
            names = spells_known[lvl]
            if not names:
                continue
            level_order.append((lvl, f"LEVEL {lvl}", names))

        for gi, (lvl_key, lvl_label, spell_names) in enumerate(level_order):
            if gi > 0:
                self._draw_divider(DARK_GOLDENROD, pad=4)

            # Level label row
            self.canvas.create_text(
                20, self._y, text=lvl_label,
                font=("Segoe UI", 10), fill=MILLBROOK, anchor="nw",
            )

            # Slot tracking (right-aligned) for non-cantrip levels
            if lvl_key != "cantrips" and spell_slots:
                if "pact_level" in spell_slots:
                    total = spell_slots.get("pact_slots_total", 0)
                    remaining = spell_slots.get("pact_slots_remaining", 0)
                else:
                    slot_data = spell_slots.get(lvl_key, {})
                    if isinstance(slot_data, dict):
                        total = slot_data.get("total", 0)
                        remaining = slot_data.get("remaining", 0)
                    elif isinstance(slot_data, int):
                        total = slot_data
                        remaining = total
                    else:
                        total = 0
                        remaining = 0

                if total > 0:
                    # Slot text
                    slot_text_x = self._cw - 60
                    self.canvas.create_text(
                        slot_text_x, self._y + 2,
                        text=f"{remaining}/{total}",
                        font=("Georgia", 10), fill=BIRCH, anchor="nw",
                    )
                    # Slot circles
                    for si in range(total):
                        scx = slot_text_x - (total - si) * 16 - 4
                        fill = BIRCH if si < remaining else PARCHMENT_DARK
                        self.canvas.create_oval(
                            scx, self._y + 2, scx + 12, self._y + 14,
                            fill=fill, outline=MILLBROOK, width=1,
                        )

            self._y += 20

            # Spell rows
            for spell_name in spell_names:
                # Get components from cache — extract just V/S/M letters
                spell_data = self._spell_cache.get(spell_name, {})
                comp = spell_data.get("components", "")
                # Strip parenthetical material desc, keep only letter codes
                comp_clean = comp.split("(")[0].strip() if comp else ""
                comp_str = "  ".join(
                    c.strip() for c in comp_clean.replace(",", " ").split() if c.strip()
                ) if comp_clean else ""

                self._draw_spell_row(spell_name, comp_str)

                # Expanded detail panel
                if self._expanded_spell == spell_name:
                    self._draw_spell_detail(spell_name)

    # ------------------------------------------------------------------
    # Canvas events
    # ------------------------------------------------------------------

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(-1 * (event.delta // 120), "units")

    # ------------------------------------------------------------------
    # Window events
    # ------------------------------------------------------------------

    def _on_map(self, event):
        if event.widget == self.root:
            try:
                tavola_integration.report_state(
                    "character_viewer", "Character Viewer",
                    "running", self.root.winfo_id(),
                )
            except Exception:
                pass

    def _on_unmap(self, event):
        if event.widget == self.root:
            try:
                tavola_integration.report_state(
                    "character_viewer", "Character Viewer",
                    "minimized", self.root.winfo_id(),
                )
            except Exception:
                pass

    def _on_close(self):
        try:
            tavola_integration.clear_state("character_viewer")
        except Exception:
            pass
        if self.conn:
            try:
                self.conn.close()
            except Exception:
                pass
        self.root.destroy()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _draw_dot(self, color: str):
        self.conn_dot.delete("all")
        self.conn_dot.create_oval(1, 1, 9, 9, fill=color, outline=color)

    def _fade_in(self, alpha: float):
        if alpha < 1.0:
            alpha = min(alpha + 0.05, 1.0)
            self.root.attributes("-alpha", alpha)
            self.root.after(50, self._fade_in, alpha)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = CharacterViewerApp()
    app.run()
