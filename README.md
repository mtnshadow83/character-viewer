# Character Viewer

A desktop character sheet viewer for D&D 5e, built with Python and tkinter. Part of the **Compendium** suite.

Character Viewer connects to a Supabase PostgreSQL database, displays character data in a styled tabbed interface, and supports multiple characters with version history browsing. It's designed to float on top of your browser or VTT as a quick-reference tool during play.

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Features

- **Tabbed character sheet** — Stats, Skills, Combat, Gear, Features, and Spells (casters only)
- **Persistent combat header** — AC, HP, Initiative, Speed, and Proficiency Bonus visible on every tab
- **Interactive combat tracking** — Click to adjust HP, Temp HP, and death saves with instant DB persistence
- **Expandable spellbook** — Click any spell to see full SRD details (school, casting time, range, components, duration, description) pulled from the database
- **Version history** — Browse previous versions of a character (v1, v2, v3) via dropdown
- **Multi-character support** — Switch between characters without restarting
- **Always-on-top** — Floats over your browser, VTT, or notes window
- **Supabase-backed** — All data lives in PostgreSQL, shared across devices

## Screenshots

*Coming soon*

---

## Quick Start

### Prerequisites

- Python 3.12+
- Windows 10/11
- Supabase project with credentials stored in Windows Credential Manager

### Install Dependencies

```bash
pip install psycopg2-binary keyring Pillow pywin32
```

All four are likely already installed if you're running other Compendium tools.

### Store Credentials

Character Viewer reads database credentials from Windows Credential Manager via `keyring`. Set these once:

```python
import keyring
keyring.set_password("supabase", "ops_host", "<your-session-pooler-host>")
keyring.set_password("supabase", "ops_port", "<port>")
keyring.set_password("supabase", "ops_password", "<password>")
```

### Create Tables

Run `sql/001_create_tables.sql` in the Supabase Dashboard SQL Editor. The `srdbot_ops` role cannot create tables directly.

### Generate Icon

```bash
python character_viewer_icon_gen.py
```

### Launch

```bash
python character_viewer.py
```

Or create a desktop shortcut (no console window):

```bash
python create_shortcut.py
```

### Seed Data

Import a character from a JSON template:

```bash
python character_import.py templates/character_template.json
```

---

## Project Structure

```
character-viewer/
├── character_viewer.py          # Main application
├── character_db.py              # Database connection + queries
├── character_import.py          # JSON -> Supabase importer
├── tavola_integration.py        # Compendium dock IPC
├── character_viewer_icon_gen.py # Icon generator (Pillow)
├── character_viewer_icon.ico    # Generated app icon
├── create_shortcut.py           # Windows desktop shortcut creator
├── migrate.py                   # Table creation (requires admin role)
├── requirements.txt             # Python dependencies
├── templates/
│   └── character_template.json  # Sample character (Theron Ashwick)
├── sql/
│   └── 001_create_tables.sql    # DDL for characters + character_versions
├── specs/
│   └── character-viewer-design-spec-v1.md
└── docs/
```

## Architecture

**Single-class tkinter app.** `CharacterViewerApp` holds all state and UI. No framework, no web stack — just Python standard library + psycopg2 for Supabase.

**Background threading.** All database queries run in daemon threads. Results post back to the main thread via `root.after(0, callback)`. The UI never blocks on network calls.

**Canvas rendering.** Tab content is drawn on a scrollable `tk.Canvas` using coordinate-based layout. Each tab renderer method tracks a `self._y` cursor that advances as elements are drawn.

**Spell caching.** All spell details for the current character are fetched in a single batch query on Spells tab load and cached in a dict. Expanding/collapsing spell rows is instant with no additional DB calls.

---

## Tabs

| Tab | Content |
|-----|---------|
| **Stats** | Ability scores (6-column grid), saving throws, proficiencies, languages |
| **Skills** | All 18 skills in 2-column layout, passive perception/investigation |
| **Combat** | HP/Temp HP with +/- arrows, hit dice, death saves (toggleable), saving throws grid, attacks table |
| **Gear** | Currency row, worn/wielded items, carried/packed items |
| **Features** | Class features, racial traits, personality (traits/ideals/bonds/flaws) |
| **Spells** | Expandable spellbook with SRD lookup, spell slot tracking (appears for casters only) |

---

## Database

Two tables in `public` schema:

- **characters** (56 columns) — One row per character, always reflects latest state
- **character_versions** — Full JSONB snapshot on every save, for audit and history

See `sql/001_create_tables.sql` for the complete schema.

### Writable Fields

The viewer is primarily read-only. These fields can be updated interactively during play:

- `hit_point_current` — HP arrows
- `hit_point_temp` — Temp HP arrows
- `death_save_successes` — Success circle toggles
- `death_save_failures` — Failure circle toggles
- `inspiration` — Inspiration toggle

All writes go through a whitelist-guarded `update_character_field()` function.

---

## Color Palette

Shared across the Compendium suite. Drawn from Greyhawk Reimagined concept art.

| Color | Hex | Role |
|-------|-----|------|
| Hillary | `#B0A784` | Parchment background |
| Birch | `#3A3424` | Window bg, primary text |
| Millbrook | `#5B4730` | Borders, labels |
| Costa Del Sol | `#665633` | Secondary text |
| DarkGoldenrod | `#B8860B` | Active tab, dividers |
| Parchment Dark | `#A89B72` | Inset boxes, spell rows |
| Parchment Light | `#D4C5A0` | Header text |
| Muted Gold | `#998B6E` | Inactive tabs, status bar |
| Forest Green | `#6B8E5A` | HP values, casting stat |
| SaddleBrown | `#8B4513` | Death save failures |

---

## Roadmap

| Version | Scope | Status |
|---------|-------|--------|
| **v1** | Viewer — tabbed display, version history, interactive combat, spellbook | Current |
| **v1.1** | View mode toggle (Tabbed / Card / Dashboard) | Planned |
| **v2** | Importer — PDF form extraction, LLM vision for image sheets | Planned |
| **v3** | Builder — guided character creation with SRD data | Planned |

---

## Compendium Suite

Character Viewer is one tool in the Compendium — a collection of D&D 5e desktop utilities sharing a database, color palette, and dock system:

- **Bestiary** — Monster and spell stat block viewer
- **Character Viewer** — Player character sheet viewer
- **Quille** — Session notes and campaign journal
- **Dice Roller** — Physical dice simulator with snap layout
- **Tavola** — Dock/launcher that manages the suite

---

## License

MIT
