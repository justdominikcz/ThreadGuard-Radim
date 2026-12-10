THREADGUARD - RENDER

Deploy:
1. Connect this repository to Render as a Web Service.
2. Build command: pip install -r requirements.txt
3. Start command: python bot.py
4. Environment:
   DISCORD_TOKEN = your Discord bot token (Secret)
   GUILD_ID = your server ID, or 0 for all servers
   SCAN_INTERVAL_SECONDS = 180
5. Health endpoint: /health

Discord permissions:
- View Channels
- Read Message History
- Manage Threads
Private threads also require the bot to have appropriate access.

Behaviour:
- Existing open threads remain open; the bot does not post messages.
- Scans archived public and private threads in channels it can access.
- Reopens archived threads and unlocks locked threads when permissions allow.
- Detects newly archived/locked threads through Discord events.
- Re-scans after startup and periodically to catch threads archived while offline.

Important Render Free limitation:
Render Free Web Services sleep after a period without inbound HTTP traffic.
A Discord Gateway connection does not prevent sleeping. The health endpoint
does not guarantee 24/7 uptime. For dependable always-on operation, use a
paid Render Background Worker or another always-on service. Do not rely on
keep-alive pings to bypass hosting plan limits.

Discord/API limitations:
The bot cannot access private threads it is not allowed to see. Discord
permissions, API rate limits, outages and Render downtime can delay reopening.
No bot can guarantee every thread remains open at every instant.

Security:
Never commit your real bot token to GitHub. Put it in Render Environment
Variables. Reset it immediately if exposed.
