-- Character Viewer — Table Creation
-- Run this in the Supabase SQL Editor (Dashboard > SQL Editor)

-- Table 1: characters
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

    -- Ability scores
    strength INTEGER NOT NULL,
    dexterity INTEGER NOT NULL,
    constitution INTEGER NOT NULL,
    intelligence INTEGER NOT NULL,
    wisdom INTEGER NOT NULL,
    charisma INTEGER NOT NULL,

    -- Combat
    armor_class INTEGER,
    initiative_bonus INTEGER,
    speed INTEGER DEFAULT 30,
    hit_point_max INTEGER,
    hit_point_current INTEGER,
    hit_point_temp INTEGER DEFAULT 0,
    hit_dice_total TEXT,
    hit_dice_remaining TEXT,
    death_save_successes INTEGER DEFAULT 0,
    death_save_failures INTEGER DEFAULT 0,
    inspiration BOOLEAN DEFAULT FALSE,

    -- Proficiency
    proficiency_bonus INTEGER DEFAULT 2,
    saving_throw_proficiencies TEXT[],
    skill_proficiencies TEXT[],
    expertise TEXT[],
    passive_perception INTEGER,
    passive_investigation INTEGER,

    -- Structured data (JSONB)
    attacks JSONB DEFAULT '[]',
    equipment JSONB DEFAULT '{}',
    features JSONB DEFAULT '[]',

    -- Proficiency details
    armor_proficiencies TEXT[],
    weapon_proficiencies TEXT[],
    tool_proficiencies TEXT[],
    languages TEXT[],

    -- Personality
    personality_traits TEXT,
    ideals TEXT,
    bonds TEXT,
    flaws TEXT,

    -- Spellcasting
    spellcasting_class TEXT,
    spellcasting_ability TEXT,
    spell_save_dc INTEGER,
    spell_attack_bonus INTEGER,
    spell_slots JSONB,
    spells_known JSONB,

    -- Metadata
    current_version INTEGER DEFAULT 1,
    campaign TEXT DEFAULT 'Greyhawk Reimagined',
    source TEXT DEFAULT 'SRD 5.1',
    is_draft BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_characters_name ON public.characters (name);
CREATE INDEX IF NOT EXISTS idx_characters_campaign ON public.characters (campaign);
CREATE INDEX IF NOT EXISTS idx_characters_draft ON public.characters (is_draft);

-- Table 2: character_versions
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
CREATE INDEX IF NOT EXISTS idx_charversions_lookup ON public.character_versions (character_id, version);

-- Permissions for srdbot_ops
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.characters TO srdbot_ops;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.character_versions TO srdbot_ops;
