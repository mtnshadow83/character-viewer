"""Database connection and queries for Character Viewer."""

import json
import keyring
import psycopg2


def connect():
    """Connect to Supabase using srdbot_ops role via session pooler."""
    conn = psycopg2.connect(
        host=keyring.get_password("supabase", "ops_host"),
        port=int(keyring.get_password("supabase", "ops_port")),
        dbname="postgres",
        user="srdbot_ops.nhcogsceebodqxetbeir",
        password=keyring.get_password("supabase", "ops_password"),
    )
    return conn


def fetch_character_names(conn):
    """Return list of (id, name) tuples, sorted alphabetically."""
    cur = conn.cursor()
    cur.execute(
        "SELECT id, name FROM characters WHERE is_draft = FALSE ORDER BY name"
    )
    return cur.fetchall()


def fetch_character(conn, character_id):
    """Return full character record as a dict."""
    cur = conn.cursor()
    cur.execute("SELECT * FROM characters WHERE id = %s", (character_id,))
    colnames = [desc[0] for desc in cur.description]
    row = cur.fetchone()
    if row:
        return dict(zip(colnames, row))
    return None


def fetch_character_versions(conn, character_id):
    """Return list of (version, created_at, change_source, notes) for a character."""
    cur = conn.cursor()
    cur.execute(
        "SELECT version, created_at, change_source, notes "
        "FROM character_versions "
        "WHERE character_id = %s ORDER BY version DESC",
        (character_id,),
    )
    return cur.fetchall()


def fetch_character_version_snapshot(conn, character_id, version):
    """Return a character snapshot dict from version history."""
    cur = conn.cursor()
    cur.execute(
        "SELECT snapshot FROM character_versions "
        "WHERE character_id = %s AND version = %s",
        (character_id, version),
    )
    row = cur.fetchone()
    if row:
        snapshot = row[0]
        if isinstance(snapshot, str):
            return json.loads(snapshot)
        return snapshot
    return None


def fetch_character_count(conn):
    """Return character count."""
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM characters WHERE is_draft = FALSE")
    return cur.fetchone()[0]


def fetch_spells_by_names(conn, spell_names):
    """Return dict of {name: spell_dict} for all matching spells in one query."""
    if not spell_names:
        return {}
    cur = conn.cursor()
    cur.execute(
        "SELECT name, school, level, casting_time, range, components, "
        "material_description, duration, concentration, description, "
        "at_higher_levels "
        "FROM spells WHERE name = ANY(%s)",
        (list(spell_names),),
    )
    colnames = [desc[0] for desc in cur.description]
    result = {}
    for row in cur.fetchall():
        d = dict(zip(colnames, row))
        result[d["name"]] = d
    cur.close()
    return result


def update_character_field(conn, character_id, field, value):
    """Update a single field on a character record."""
    allowed = {
        "hit_point_current", "hit_point_temp",
        "death_save_successes", "death_save_failures",
        "inspiration",
    }
    if field not in allowed:
        raise ValueError(f"Field '{field}' not in allowed update set")
    cur = conn.cursor()
    cur.execute(
        f"UPDATE characters SET {field} = %s, updated_at = NOW() WHERE id = %s",
        (value, character_id),
    )
    conn.commit()
    cur.close()
