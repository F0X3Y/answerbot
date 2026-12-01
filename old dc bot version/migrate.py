import json
import sqlite3

# -------------------------
# CONNECT DB
# -------------------------

conn = sqlite3.connect("bot.db")
cursor = conn.cursor()

# -------------------------
# CREATE TABLE
# -------------------------

cursor.execute("""
CREATE TABLE IF NOT EXISTS guild_config (
    guild_id INTEGER PRIMARY KEY,

    radio_settings TEXT,
    staff_roles TEXT,

    status_channel_settings TEXT,
    log_settings TEXT,
    passphrase_settings TEXT,
    command_settings TEXT,

    response_settings TEXT
)
""")

conn.commit()

# -------------------------
# LOAD JSON
# -------------------------

with open("data.json", "r", encoding="utf-8") as f:
    data = json.load(f)

# -------------------------
# MIGRATE DATA
# -------------------------

count = 0

for guild_id, config in data.items():

    cursor.execute("""
    INSERT INTO guild_config (
        guild_id,
        radio_settings,
        staff_roles,
        status_channel_settings,
        log_settings,
        passphrase_settings,
        command_settings,
        response_settings
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(guild_id) DO UPDATE SET
        radio_settings=excluded.radio_settings,
        staff_roles=excluded.staff_roles,
        status_channel_settings=excluded.status_channel_settings,
        log_settings=excluded.log_settings,
        passphrase_settings=excluded.passphrase_settings,
        command_settings=excluded.command_settings,
        response_settings=excluded.response_settings
    """, (
        int(guild_id),

        json.dumps(config.get("radioSettings", {})),
        json.dumps(config.get("staffRoles", [])),
        json.dumps(config.get("statusChannelSettings", {})),
        json.dumps(config.get("logSettings", {})),
        json.dumps(config.get("passPhraseSettings", {})),
        json.dumps(config.get("commandSettings", {})),
        json.dumps(config.get("responseSettings", {}))
    ))

    count += 1

# -------------------------
# SAVE + CLOSE
# -------------------------

conn.commit()
conn.close()

print(f"Migration done ✔ | {count} guild migrated")
