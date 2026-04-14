"""Create characters and character_versions tables in Supabase."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from character_db import connect

MIGRATION_SQL = """
CREATE TABLE IF NOT EXISTS public.characters (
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

    strength INTEGER NOT NULL,
    dexterity INTEGER NOT NULL,
    constitution INTEGER NOT NULL,
    intelligence INTEGER NOT NULL,
    wisdom INTEGER NOT NULL,
    charisma INTEGER NOT NULL,

    armor_class INTEGER,
    initiative_bonus INTEGER,
    speed INTEGER DEFAULT 30,
    hit_point_max INTEGER,
    hit_point_current INTEGER,
    hit_point_temp INTEGER DEFAULT 0,
    hit_dice_total TEXT,
    hit_dice_remaining TEXT,

    proficiency_bonus INTEGER DEFAULT 2,
    saving_throw_proficiencies TEXT[],
    skill_proficiencies TEXT[],
    expertise TEXT[],

    attacks JSONB DEFAULT '[]',
    equipment JSONB DEFAULT '{}',
    features JSONB DEFAULT '[]',

    armor_proficiencies TEXT[],
    weapon_proficiencies TEXT[],
    tool_proficiencies TEXT[],
    languages TEXT[],

    personality_traits TEXT,
    ideals TEXT,
    bonds TEXT,
    flaws TEXT,

    spellcasting_class TEXT,
    spellcasting_ability TEXT,
    spell_save_dc INTEGER,
    spell_attack_bonus INTEGER,
    spell_slots JSONB,
    spells_known JSONB,

    current_version INTEGER DEFAULT 1,
    campaign TEXT DEFAULT 'Greyhawk Reimagined',
    source TEXT DEFAULT 'SRD 5.1',
    is_draft BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_characters_name ON public.characters (name);
CREATE INDEX IF NOT EXISTS idx_characters_campaign ON public.characters (campaign);

CREATE TABLE IF NOT EXISTS public.character_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    character_id UUID NOT NULL REFERENCES public.characters(id) ON DELETE CASCADE,
    version INTEGER NOT NULL,
    snapshot JSONB NOT NULL,
    change_source TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE(character_id, version)
);

CREATE INDEX IF NOT EXISTS idx_charversions_character ON public.character_versions (character_id);
CREATE INDEX IF NOT EXISTS idx_charversions_version ON public.character_versions (character_id, version);
"""


def run_migration():
    conn = connect()
    cur = conn.cursor()
    cur.execute(MIGRATION_SQL)
    conn.commit()
    cur.close()
    conn.close()
    print("Migration complete — tables created.")


if __name__ == "__main__":
    run_migration()
