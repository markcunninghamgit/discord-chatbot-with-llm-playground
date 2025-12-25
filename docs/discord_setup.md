# Discord Developer Portal — Quick setup

This page shows the minimal steps to create a Discord application, enable the bot, grant it the permissions the project needs, and generate an OAuth2 invite link. Follow these steps when screen-sharing — do not paste secrets into shared screens.

1) Create application and bot

- Open the Discord Developer Portal: https://discord.com/developers/applications
- Click "New Application", give it a name, and create it.
- In the left sidebar choose "Bot" then click "Add Bot".
- Copy the bot token and store it locally in `secrets.json` as `discordToken` (do NOT commit this file).

Example `secrets.json` entry (per-backend):

```json
{
  "discordToken": "YOUR_BOT_TOKEN",
  "backends": {
    "openwebui": { "apiKey": "YOUR_OPENWEBUI_API_KEY" },
    "ollama": { "apiKey": "OPTIONAL_OLLAMA_KEY" }
  }
}
```

2) Enable privileged intents

- Under the "Bot" page, enable the "Message Content Intent" (this is required to read the content of messages the bot is mentioned in). Also enable any other intents your bot needs.

3) Required OAuth2 scopes and permissions

Scopes used by this project:
- `bot` — adds the bot to a guild
- `applications.commands` — for slash commands (optional, recommended if you add commands later)

Minimal permissions required for mention-based text bot:
- View Channels — allows the bot to see channels (permission value: `1024`)
- Send Messages — allows the bot to send messages (`2048`)
- Read Message History — allows reading previous messages (`65536`)

These three permissions sum to `68608` (1024 + 2048 + 65536). If you need embeds, attachments, or reactions, add those permissions as needed via the permission calculator in the Developer Portal.

4) OAuth2 invite link example

Replace `YOUR_CLIENT_ID` with your application's client ID and optionally replace `68608` with a different permissions integer if you included extra permissions.

```
https://discord.com/oauth2/authorize?scope=bot%20applications.commands&permissions=68608&client_id=YOUR_CLIENT_ID
```

Alternative: use the portal's "OAuth2 -> URL Generator" to select scopes and permissions visually and copy the generated URL.

5) Add the bot to a server

- Visit the invite URL in a browser, select a server where you have Manage Server privileges, and authorize the bot. The bot will appear online once it connects.

6) Store credentials and configuration

- Put non-secret settings into `config.json` (see `config.json.example`).
- Put secrets into `secrets.json` and ensure `secrets.json` is listed in `.gitignore`.

7) Testing locally

- Start the bot locally:

```bash
source .venv/bin/activate
./run_bot.sh
```

If you need to re-generate the token, use the "Regenerate" button on the Bot page and update your `secrets.json` immediately.

Notes
- The `client_id` is shown on the "OAuth2 -> General" page.
- The `client_secret` is used for OAuth flows requiring it (not needed for the simple invite URL).
- Always avoid sharing `secrets.json` or pasting token values in public chats or screen shares.
