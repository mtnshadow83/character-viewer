"""Import a character from a JSON template into the Supabase database."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from character_db import connect

TEMPLATE_DIR = Path(__file__).parent / "templates"


def import_character(filepath: str):
    """Read a JSON file and insert/update a character in the database."""
    path = Path(filepath)
    if not path.exists():
        print(f"File not found: {path}")
        return

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    name = data.get("name")
    if not name:
        print("Character template must have a 'name' field.")
        return

    conn = connect()
    cur = conn.cursor()

    # Check if character already exists
    cur.execute("SELECT id, current_version FROM characters WHERE name = %s", (name,))
    existing = cur.fetchone()

    # JSON fields need explicit serialization for psycopg2
    json_fields = ["attacks", "equipment", "features", "spell_slots", "spells_known"]
    for field in json_fields:
        if field in data and not isinstance(data[field], str):
            data[field] = json.dumps(data[field])

    # Array fields
    array_fields = [
        "saving_throw_proficiencies", "skill_proficiencies", "expertise",
        "armor_proficiencies", "weapon_proficiencies", "tool_proficiencies",
        "languages",
    ]

    if existing:
        char_id, current_ver = existing
        new_version = current_ver + 1
        print(f"Character '{name}' exists (id={char_id}). Updating to v{new_version}.")

        # Build UPDATE
        columns = [k for k in data.keys() if k != "name"]
        set_clause = ", ".join(f"{col} = %s" for col in columns)
        set_clause += ", current_version = %s, updated_at = NOW()"
        values = [data[col] for col in columns]
        values.append(new_version)
        values.append(char_id)

        cur.execute(
            f"UPDATE characters SET {set_clause} WHERE id = %s",
            values,
        )
    else:
        new_version = 1
        data["current_version"] = new_version
        data["is_draft"] = False

        columns = list(data.keys())
        placeholders = ", ".join(["%s"] * len(columns))
        col_names = ", ".join(columns)
        values = [data[col] for col in columns]

        cur.execute(
            f"INSERT INTO characters ({col_names}) VALUES ({placeholders}) RETURNING id",
            values,
        )
        char_id = cur.fetchone()[0]
        print(f"Character '{name}' created (id={char_id}) as v{new_version}.")

    # Create version snapshot
    # Build full snapshot from data
    snapshot = dict(data)
    snapshot_json = json.dumps(snapshot, default=str)

    cur.execute(
        "INSERT INTO character_versions (character_id, version, snapshot, change_source, notes) "
        "VALUES (%s, %s, %s, %s, %s)",
        (char_id, new_version, snapshot_json, "manual", f"Imported from {path.name}"),
    )

    conn.commit()
    cur.close()
    conn.close()
    print(f"Version {new_version} saved. Done.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        import_character(sys.argv[1])
    else:
        # Default: import the sample template
        default = TEMPLATE_DIR / "character_template.json"
        if default.exists():
            import_character(str(default))
        else:
            print(f"Usage: python character_import.py <path_to_json>")
            print(f"  or place a template at {default}")
