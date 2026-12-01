# Discord Response Bot

## Run

Install the packages in `requirements.txt`, set `TOKEN` and any optional webhook
or service keys in `.env`, then start the bot with `python main.py`.
On first startup, saved auto-responses are imported from the adjacent
`bot2/data.json` (or the archived JSON fallback) into the SQLite database.
Matching is based on the whole message after lowercasing and accent
normalization. Unsafe archived replies are omitted during import.

When launched in an interactive terminal, the bot asks whether to send an
activation message and whether to include a changelog. Changelog lines are
posted to `STATUS_WEBHOOK`; type `endl` when the list is complete.

## Bot activity template

Edit `activity_template.json` to change the bot's global presence, then restart
the bot. Customize `status`, `type`, `name`, `details`, `state`, and (for
streaming activities) `url`. The file also has large and small image asset
keys and their hover text.

Activity image values must be asset keys uploaded under the application's
Rich Presence assets in the Discord Developer Portal; image URLs are not
accepted. Discord may not display Rich Presence artwork on a standard bot
presence. See the [Discord Rich Presence documentation](https://docs.discord.com/developers/platform/rich-presence)
for details.

## Server configuration

Settings are stored by Discord server ID. Administrators with Manage Server can
use `/featureconfig` to enable or disable auto-responses, automod, radio,
logging, status messages, passphrase verification, word counting, and reaction
roles. Use `/commandconfig` to enable individual commands or restrict supported
commands to configured staff roles; use `/staffrole` to manage those roles.

Use `/setinfo` to customize a server's `/info` title, description, color,
author, fields, footer, image, and thumbnail. `/responseconfig` adds or removes
exact-message auto-response triggers for that server. `/logconfig` and
`/statusconfig` configure the channels and event types used by those features.
Each server can have different values, and settings are retained if the bot
leaves and later rejoins.

## Project layout

- `main.py` loads the command and event modules and runs the bot.
- `core.py` holds shared setup, configuration, database access, and helpers.
- `activity_template.json` contains the editable bot presence template.
- `commands/` contains the commands, including the original message based
  Wordle game.
- `events/` contains Discord event handlers.
- `ui/` contains interactive views and modals.
- `data/` contains the Wordle word lists and the bot database.
- `old dc bot version/` contains archived versions of the original bot.
