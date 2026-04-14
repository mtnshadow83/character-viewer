# Character Viewer — Design Specification

*Version: 1.0 — April 13, 2026*
*Author: Umbroody + Claude (Opus 4.6)*
*Project: SRDbot / Compendium*

---

## 1. Purpose and Scope

Character Viewer is a desktop tool in the Compendium suite for viewing, importing, and building D&D 5e player characters. It connects to the SRDbot Supabase database, displays character data in a styled tabbed interface, and supports multiple characters via dropdown selection.

The tool has three modes, delivered across three phases:

- **Viewer** — Read-only display of character data from the database. Tabbed layout with persistent combat header. Version history browsing.
- **Importer** — Parse external character sheets (fillable PDFs, then image files) into structured data. Present parsed results in the viewer for human review before committing to the database.
- **Builder** — Guided character creation flow. Pulls race, class, subclass, background, and skill data from the SRD knowledge base. Standard array for ability score assignment. Draft autosave with a validation gate before publishing.

**What it is not:** This is not a VTT. It does not track initiative order, manage encounters, or handle combat automation. It is a reference and record-keeping tool — the digital equivalent of the character sheet binder you bring to the table.

---

## 2. User Stories

### Viewer (v1)

**US-V01: View my character at the table.**
As a player, I want to open the Character Viewer, select my character from a dropdown, and see their full mechanical profile (ability scores, saving throws, skills, combat stats, attacks, equipment, features) in a clean tabbed layout so I can reference it during play without flipping through papers.

**US-V02: Always-on-top combat reference.**
As a player, I want the viewer window to float on top of my browser/VTT so I can glance at AC, HP, initiative, and speed without alt-tabbing.

**US-V03: Persistent combat header.**
As a player, I want AC, HP, initiative, speed, and proficiency bonus visible at all times regardless of which tab I'm on, because those are the numbers I check every round.

**US-V04: Switch between characters.**
As a DM or player managing multiple characters, I want a dropdown to switch between loaded characters without restarting the app.

**US-V05: Browse version history.**
As a player, I want to select a previous version of my character (v1, v2, v3...) from a dropdown to see what changed between sessions — for example, before and after a level-up.

**US-V06: Connect to the database.**
As a user, I want the app to connect to Supabase on launch using credentials from Windows Credential Manager (same pattern as Bestiary), with a visible connection indicator and manual connect/disconnect toggle.

### Importer (v2)

**US-I01: Import a fillable PDF character sheet.**
As a player, I want to select a fillable PDF character sheet file, have the app parse the form fields into structured data, and present the result in the viewer layout for my review before saving.

**US-I02: Import an image of a character sheet.**
As a player, I want to select a PNG or JPG photo/scan of a character sheet and have the app extract the data (via OCR or LLM vision), present it in the viewer for my review, and let me correct any parsing errors before saving.

**US-I03: Review before save.**
As a player, I want to see the parsed character data rendered in the full viewer layout with a prominent "Save to DB" button. I should be able to review every field before committing. Saving creates a new version (v1) in the database.

**US-I04: Re-import and update.**
As a player, I want to import an updated version of an existing character. The app should detect the character already exists (by name match or explicit selection) and save as a new version (v2, v3, etc.) rather than creating a duplicate.

### Builder (v3)

**US-B01: Start a new character with the standard array.**
As a player, I want to begin character creation by assigning the standard array values (15, 14, 13, 12, 10, 8) to my six ability scores, with the interface showing which values remain unassigned.

**US-B02: Select race with SRD data.**
As a player, I want to pick a race from a dropdown populated by the SRD knowledge base. Selecting a race should display the racial traits summary and apply any ability score bonuses to my assignment.

**US-B03: Select class with SRD data.**
As a player, I want to pick a class from a dropdown populated by the SRD knowledge base. Selecting a class should display starting proficiencies (armor, weapons, tools, saving throws), hit die, and skill choices available to that class.

**US-B04: Select background.**
As a player, I want to pick a background from the SRD. Selecting it should display and apply skill proficiencies, tool proficiencies, languages, equipment, and the background feature.

**US-B05: Draft autosave.**
As a player, I want my in-progress character build to auto-save as a draft every 5-10 minutes so I can close the app and return to it later without losing work.

**US-B06: Publish gate.**
As a player, I want a clear distinction between a draft (work-in-progress, not yet valid) and a published character (complete, validated, saved as v1). The app should prevent publishing an incomplete character — missing ability scores, no class selected, etc.

**US-B07: SRD-linked skill selection.**
As a player, I want the skill selection step to show only the skills available to my chosen class (and background), pulled from the SRD data, so I can't accidentally pick a skill my class doesn't offer.

### Cross-Cutting

**US-X01: Auditable version history at the DB level.**
As a user, I want every save (from any mode — manual import, PDF import, image import, builder publish) to create a versioned record in the database with a timestamp, so I can audit when changes were made.

**US-X02: Version comparison (future).**
As a user, I want to eventually be able to compare two versions side-by-side to see what changed (e.g., after a level-up: new HP, new features, changed spell slots). This is beyond MVP but the data model should support it.

**US-X03: Multiple view modes (v1.1+).**
As a user, I want a view mode toggle (Tabbed / Card / Dashboard) so I can switch between layouts depending on context: tabbed for quick reference, card for printing/full review, dashboard for in-combat density.

---

## 3. Design Decisions

These decisions were made deliberately. They should not be revisited without good reason.

**Supabase for storage, not local files.**
Characters live in the same Supabase instance as the monsters and chunks tables. This means a network connection is required to use the tool, but it also means character data is shared across devices and backed by a real database with versioning, constraints, and audit trails. Local JSON was rejected because it fragments the data layer and makes version history harder.

**Versioning from day one.**
The `character_versions` table stores every save as a complete snapshot. This is slightly more storage than a diff-based approach, but dramatically simpler to implement and query. Loading version N means "SELECT * WHERE character_id = X AND version = N" — no reconstruction needed. The storage cost is negligible for character-scale data.

**Read-only viewer first.**
v1 is deliberately read-only. Characters are seeded via a JSON import script or direct SQL insert. This keeps the app simple (display only, like Bestiary v1) and lets us validate the data model and UI before adding write paths. The importer and builder add write capability in later phases.

**Tabbed layout as the primary view.**
Chosen over card (requires scrolling during combat) and dashboard (too dense for a first build, hard to extend). Tabs let each data section breathe while keeping combat-critical numbers in a persistent header. Card and dashboard modes reuse the same components in different layouts — they're v1.1 additions, not separate apps.

**Always-on-top by default.**
The tool exists to be glanced at during play. It must float over the browser, VTT, or notes window. Same `wm_attributes('-topmost', True)` pattern as Tavola and Bestiary.

**PDF import before image import.**
Fillable PDFs have named form fields — structured extraction is reliable and fast. Image parsing (photos of handwritten sheets, scanned printouts) requires OCR or LLM vision calls, which are slower, more expensive, and less accurate. PDF first, images second.

**LLM-assisted image parsing.**
For image imports, the character sheet image will be sent to a vision-capable model (Claude or similar) with a structured extraction prompt. The LLM returns JSON matching the character schema. This is presented for human review before save — the LLM is an extraction tool, not an authority.

**Builder pulls from SRD chunks, not a hardcoded rules engine.**
Race traits, class features, backgrounds, and skill lists come from the existing SRD chunks table via targeted queries. This means the builder automatically benefits from any SRD data improvements (better chunks, corrected cross-refs) without code changes. It also means the builder won't work without a database connection — acceptable, since it needs one to save anyway.

**Standard array only for v1 builder.**
Point buy and rolled stats are deferred. Standard array is the simplest to implement (fixed set of values, drag-and-drop assignment) and the most common method at tables that want balanced characters. Point buy is a v3.1 addition.

---

## 4. Color Palette

Shared with Bestiary and the Compendium suite. Drawn from the Greyhawk Reimagined concept art.

| Name | Hex | Usage |
|---|---|---|
| Hillary | `#B0A784` | Warm parchment background for content area |
| Birch | `#3A3424` | Dark window background, primary text on parchment |
| Millbrook | `#5B4730` | Accent borders, section dividers, stat labels |
| Costa Del Sol | `#665633` | Secondary text, muted labels, subheadings |
| DarkGoldenrod | `#B8860B` | Interactive highlights, active tab indicator, HP accent |
| Parchment Dark | `#A89B72` | Inset boxes (score boxes, skill row alternation) |
| Parchment Light | `#D4C5A0` | Header text, character name, combat stat values |
| Muted Gold | `#998B6E` | Tertiary text, inactive tab labels, status bar |

---

## 5. UI Layout — Tabbed View (v1)

### Window Properties

- **Size:** 520 × 650, non-resizable
- **Position:** Centered on screen at launch
- **Always on top:** Yes (`wm_attributes('-topmost', True)`)
- **Background:** Birch (`#3A3424`)
- **Title bar:** "Character Viewer"
- **Fade-in:** Opacity 0.0 to 1.0 over ~1 second

### Structure

```
┌─────────────────────────────────────────────────────┐
│ Character Viewer [Compendium] ● srdbot-dev          │
│                        [ Theron Ashwick ▾ ] [Discon] │
├─────────────────────────────────────────────────────┤
│  THERON ASHWICK                AC  Init  Spd  HP   │
│  Half-Elf Warlock 7 · CN      14   +2   30  45/52  │
├─────────────────────────────────────────────────────┤
│  Stats │ Skills │ Combat │ Gear │ Features          │
│  ═══════                                            │
│                                                     │
│  ┌─────────────────────────────────────────────┐    │
│  │           Tab content area                  │    │
│  │           (parchment background)            │    │
│  │                                             │    │
│  │                                             │    │
│  │                                             │    │
│  └─────────────────────────────────────────────┘    │
│                                                     │
├─────────────────────────────────────────────────────┤
│ Source: SRD 5.1 · Greyhawk    Warlock 7 · 23,000 XP│
└─────────────────────────────────────────────────────┘
```

### Top Bar

Same pattern as Bestiary: app name, Compendium badge, server connection pill with green/red dot, character dropdown (replaces monster dropdown), disconnect button.

### Persistent Combat Header

Always visible. Background: darker parchment (`#4A3D2A`). Bottom border: 2px DarkGoldenrod.

Left side: Character name (18px, Parchment Light, all caps), subline (12px, Muted Gold — race, class, level, background, alignment).

Right side: Five combat stat blocks in a horizontal row. Each block: label (10px, Muted Gold, uppercase) over value (18px, Parchment Light). HP value uses DarkGoldenrod accent.

### Tab Bar

Background: Birch. Bottom border: 1px Millbrook. Five tabs: Stats, Skills, Combat, Gear, Features.

Active tab: DarkGoldenrod text with 2px DarkGoldenrod bottom border. Inactive tabs: Muted Gold text, no bottom border. Hover: Parchment Light text.

### Tab Content Area

Background: Hillary parchment. Padding: 16px. Content varies by tab (see Section 6).

### Status Bar

Background: Birch. Left: source attribution and campaign name. Right: class summary and XP.

---

## 6. Tab Content Specifications

### Stats Tab

- **Ability scores:** 6-column grid. Each cell: Parchment Dark background, 1px Millbrook border, rounded corners. Label (11px, Millbrook), score (22px, Birch), modifier (13px, Costa Del Sol). Primary casting stat highlighted with DarkGoldenrod border and value color.
- **Saving throws:** 3-column grid below a DarkGoldenrod gradient divider. Each entry: ability abbreviation + modifier. Proficient saves: Birch text, bold, with ● prefix. Non-proficient: Costa Del Sol text.
- **Proficiencies & languages:** Labeled list. Label (Millbrook, bold) followed by value (Birch). Categories: Armor, Weapons, Tools, Languages.

### Skills Tab

- **Skills list:** 2-column grid, all 18 skills. Each row: skill name + ability abbreviation (11px, Muted Gold) on the left, modifier on the right. Proficient skills: Birch text, bold, with ● prefix. Non-proficient: Costa Del Sol. Row dividers: 1px Parchment Dark.
- **Passive scores:** Below the grid. "Passive Perception: X · Passive Investigation: Y" in Millbrook with values in Birch bold.

### Combat Tab

- **Hit points:** 2-column grid. Left box: Current/Max HP (DarkGoldenrod value / Costa Del Sol max). Right box: Temporary HP. Both boxes: Parchment Dark background, Millbrook border.
- **Hit dice and death saves:** Inline row. Hit dice as "X/Y dZ". Death saves as two groups of three circles (filled = Millbrook, empty = Millbrook border only).
- **Attacks table:** Full-width table. Columns: Name (bold), Atk Bonus, Damage/Type, Range. Millbrook header border, Parchment Dark row dividers.
- **Spell slots (if applicable):** Pact slots or per-level slots shown as filled/empty circles. Filled = DarkGoldenrod, empty = Millbrook border.

### Gear Tab

- **Currency:** Horizontal row of coin values (CP, SP, EP, GP, PP). Label in Millbrook bold, value in Birch.
- **Equipment:** 2-column layout. Left: Worn/Wielded. Right: Carried/Packed. Each item on its own line with Parchment Dark bottom border.

### Features Tab

- **Class features:** Each feature: italic name (14px, Birch) over short description (12px, Costa Del Sol). Separated by 10px spacing.
- **Racial traits:** Same format, under a separate section label.
- **Personality:** Traits, Ideals, Bonds, Flaws as labeled text blocks. Label in Millbrook bold, value in Birch.

---

## 7. Data Model

### characters Table

The primary character record. One row per character. Stores the current/latest state.

```sql
CREATE TABLE public.characters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    player_name TEXT,
    race TEXT,
    class TEXT,
    subclass TEXT,
    level INTEGER DEFAULT 1,
    background TEXT,
    alignment TEXT,
    experience_points INTEGER DEFAULT 0,

    -- Ability scores (raw values)
    strength INTEGER NOT NULL,
    dexterity INTEGER NOT NULL,
    constitution INTEGER NOT NULL,
    intelligence INTEGER NOT NULL,
    wisdom INTEGER NOT NULL,
    charisma INTEGER NOT NULL,

    -- Combat stats
    armor_class INTEGER,
    initiative_bonus INTEGER,
    speed INTEGER DEFAULT 30,
    hit_point_max INTEGER,
    hit_point_current INTEGER,
    hit_point_temp INTEGER DEFAULT 0,
    hit_dice_total TEXT,            -- e.g. "7d8"
    hit_dice_remaining TEXT,        -- e.g. "5d8"

    -- Proficiency
    proficiency_bonus INTEGER DEFAULT 2,
    saving_throw_proficiencies TEXT[],    -- e.g. ARRAY['WIS','CHA']
    skill_proficiencies TEXT[],          -- e.g. ARRAY['Arcana','Deception','Intimidation','Persuasion']
    expertise TEXT[],                     -- double proficiency skills

    -- Attacks (JSONB array)
    attacks JSONB DEFAULT '[]',
    -- Format: [{"name":"Eldritch Blast","atk_bonus":"+7","damage":"1d10+4 force","range":"120 ft."}]

    -- Equipment (JSONB)
    equipment JSONB DEFAULT '{}',
    -- Format: {"worn":["Leather armor","Dagger (2)"],"carried":["Dungeoneer's pack"],"currency":{"cp":15,"sp":42,"ep":0,"gp":230,"pp":5}}

    -- Features and traits (JSONB array)
    features JSONB DEFAULT '[]',
    -- Format: [{"name":"Dark One's Blessing","source":"class","description":"When you reduce..."}]

    -- Proficiency details (text lists)
    armor_proficiencies TEXT[],
    weapon_proficiencies TEXT[],
    tool_proficiencies TEXT[],
    languages TEXT[],

    -- Personality
    personality_traits TEXT,
    ideals TEXT,
    bonds TEXT,
    flaws TEXT,

    -- Spellcasting (nullable — non-casters have no spellcasting)
    spellcasting_class TEXT,
    spellcasting_ability TEXT,
    spell_save_dc INTEGER,
    spell_attack_bonus INTEGER,
    spell_slots JSONB,               -- {"1":4,"2":3,"3":3,"4":1} or {"pact_level":4,"pact_slots_total":2,"pact_slots_remaining":1}
    spells_known JSONB,              -- {"cantrips":["Eldritch Blast","Minor Illusion"],"1":["Hex","Charm Person"]}

    -- Metadata
    current_version INTEGER DEFAULT 1,
    campaign TEXT DEFAULT 'Greyhawk Reimagined',
    source TEXT DEFAULT 'SRD 5.1',
    is_draft BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_characters_name ON public.characters (name);
CREATE INDEX idx_characters_campaign ON public.characters (campaign);

ALTER TABLE public.characters DISABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.characters TO srdbot_ops;
```

### character_versions Table

Every save creates a snapshot here. The `characters` table always reflects the latest version. This table is the audit trail.

```sql
CREATE TABLE public.character_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    character_id UUID NOT NULL REFERENCES public.characters(id) ON DELETE CASCADE,
    version INTEGER NOT NULL,
    snapshot JSONB NOT NULL,          -- full character record as JSON
    change_source TEXT,               -- 'manual', 'pdf_import', 'image_import', 'builder', 'edit'
    notes TEXT,                       -- optional: "Level up to 8", "Post-session update"
    created_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE(character_id, version)
);

CREATE INDEX idx_charversions_character ON public.character_versions (character_id);
CREATE INDEX idx_charversions_version ON public.character_versions (character_id, version);

ALTER TABLE public.character_versions DISABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.character_versions TO srdbot_ops;
```

### Version Workflow

1. **First save** (any source): INSERT into `characters` with `current_version = 1`. INSERT into `character_versions` with `version = 1` and full snapshot.
2. **Subsequent save**: UPDATE `characters` with new data, increment `current_version`. INSERT into `character_versions` with the new version number and full snapshot.
3. **Viewing history**: Query `character_versions WHERE character_id = X ORDER BY version DESC`. The viewer dropdown shows "v1", "v2", "v3" with timestamps.
4. **Loading a historical version**: Parse the `snapshot` JSONB and render it in the viewer. The persistent header shows "(v2 — April 10, 2026)" to indicate you're not viewing the current version.

---

## 8. Phase Roadmap

### v1 — Viewer (Build Now)

**Scope:**
- Tabbed character viewer (Stats, Skills, Combat, Gear, Features)
- Persistent combat header (AC, HP, Init, Speed, Prof)
- Character dropdown (multi-character selection)
- Version history dropdown (v1, v2, v3 with timestamps)
- Supabase connection via keyring (same pattern as Bestiary)
- Always-on-top window
- Tavola integration (state reporting for dock)
- Status bar with source attribution

**Data seeding:** JSON import script (`character_import.py`) that reads a template file and pushes to Supabase. One sample character (Theron Ashwick) as test data.

**Deliverables:**
- `character_viewer.py` — main app
- `character_db.py` — database connection and queries
- `character_import.py` — JSON template importer
- `character_viewer_icon.ico` — app icon
- `create_shortcut.py` — desktop shortcut
- Database migration SQL for `characters` and `character_versions` tables

### v1.1 — View Mode Toggle

**Scope:**
- Add a view mode toggle to the top bar: Tabbed | Card | Dashboard
- Card mode: all tab panels stacked vertically in a single scrollable pane
- Dashboard mode: 3-column dense layout (scores+saves | skills+combat stats | attacks+features)
- Same data, same components, three arrangements

### v2 — Importer

**Scope:**
- File picker dialog (PDF filter, then image filter)
- PDF parser: extract named form fields from fillable 5e character sheet PDFs, map to schema
- Image parser: send character sheet image to vision-capable LLM with structured extraction prompt, parse JSON response
- Review mode: render parsed data in the viewer with a yellow "UNSAVED" banner and a "Save to DB" button
- Existing character detection: if name matches, offer "Save as new version" vs. "Create new character"
- Creates versioned entry on save

**Dependencies:**
- `pypdf` or `PyMuPDF` for PDF form field extraction
- Anthropic API key for LLM vision extraction (image path)
- Character sheet field mapping (PDF field names → schema columns)

### v3 — Builder

**Scope:**
- New Character wizard flow (multi-step or tabbed)
- Step 1: Name, race (dropdown from SRD chunks), ability score assignment (standard array drag-and-drop)
- Step 2: Class selection (dropdown from SRD chunks), subclass, skill proficiency picks (filtered to class list)
- Step 3: Background selection, equipment assignment
- Step 4: Review and publish
- Draft autosave every 5-10 minutes (saved to `characters` table with `is_draft = TRUE`)
- Publish gate: validates all required fields are filled, class/race are valid SRD entries, ability scores sum correctly
- On publish: `is_draft = FALSE`, version 1 created in `character_versions`

**Dependencies:**
- SRD chunks table populated with race, class, background, and equipment data
- Targeted queries: "all chunks WHERE type = 'ancestry'" for race dropdown, etc.

---

## 9. Compendium Integration

### Tavola State Reporting

Same file-based IPC as Bestiary, Quille, and Dice Roller:

```python
import tavola_integration

# After window creation:
tavola_integration.report_state("character_viewer", "Character Viewer", "running", root.winfo_id())

# On minimize:
tavola_integration.report_state("character_viewer", "Character Viewer", "minimized", root.winfo_id())

# On close:
tavola_integration.clear_state("character_viewer")
```

Tavola config entry:
```json
{
  "app_id": "character_viewer",
  "display_name": "Character Viewer",
  "icon_path": "C:\\Users\\ctgau\\dev\\srd-knowbot\\character-viewer\\character_viewer_icon.ico",
  "launch_cmd": "pythonw C:\\Users\\ctgau\\dev\\srd-knowbot\\character-viewer\\character_viewer.py",
  "accent_color": "#B8860B",
  "order": 4
}
```

### Project Structure

```
C:\Users\ctgau\dev\srd-knowbot\character-viewer\
├── character_viewer.py          Main app (tkinter UI)
├── character_viewer_icon.ico    App icon (generated with Pillow)
├── character_db.py              Database connection + queries
├── character_import.py          JSON template → Supabase importer
├── tavola_integration.py        Tavola dock IPC (copy from shared)
├── create_shortcut.py           One-time script to create desktop .lnk
├── templates/
│   └── character_template.json  Blank character template for manual entry
└── requirements.txt             psycopg2-binary, keyring, Pillow
```

### Credential Storage

Same keyring pattern as Bestiary. Credentials stored in Windows Credential Manager under the `supabase-srdbot-dev` prefix:

- `supabase-srdbot-dev/ops_host`
- `supabase-srdbot-dev/ops_port`
- `supabase-srdbot-dev/ops_dbname`
- `supabase-srdbot-dev/ops_user`
- `supabase-srdbot-dev/ops_password`

---

## 10. Open Questions

- **Character sheet PDF field mapping:** The standard 5e fillable PDF has specific field names (e.g., `CharacterName`, `STR`, `DEXmod`). These need to be inventoried and mapped to schema columns before the v2 importer can be built. The PDF uploaded to the project is the reference sheet for this mapping.
- **Image import accuracy:** LLM vision extraction of handwritten character sheets is inherently noisy. The review-before-save flow is the mitigation, but we should expect 70-80% field accuracy on handwritten sheets and 90%+ on printed/typed sheets. Testing will determine whether additional parsing heuristics are needed.
- **SRD data completeness for builder:** The builder assumes race, class, background, and equipment chunks exist in the SRD database with enough structure to populate dropdowns and auto-fill features. The current chunk schema may need additional metadata (e.g., a `selectable_options` field on class chunks listing available skills) to support this cleanly.
- **Multi-class support:** The current schema has a single `class` and `subclass` field. Multi-classed characters need an array or JSONB structure. Deferred to v3.1.
- **Spell management:** The spells tab is deferred from v1. When added, it should display known spells grouped by level, with prepared/unprepared toggles for prepared casters. Clicking a spell name should eventually pull the spell description from the SRD `spells` table.

---

## 11. Dependencies

```
psycopg2-binary    # Supabase connection (already installed)
keyring            # Windows Credential Manager (already installed)
Pillow             # Icon generation (already installed)
pywin32            # Desktop shortcut + Tavola integration (already installed)
```

No new installs needed. All dependencies are already present from previous Compendium builds.

Verify:
```powershell
pip list | Select-String "psycopg2|keyring|Pillow|pywin32"
```
