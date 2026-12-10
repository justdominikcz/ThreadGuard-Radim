import os
import asyncio
import logging
import discord
from discord.ext import commands, tasks
from aiohttp import web

TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
GUILD_ID = int(os.getenv("GUILD_ID", "0"))
INTERVAL = max(60, int(os.getenv("SCAN_INTERVAL_SECONDS", "180")))
PORT = int(os.getenv("PORT", "10000"))
DELAY = float(os.getenv("REQUEST_DELAY_SECONDS", "0.15"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("ThreadGuard")

intents = discord.Intents.default()
intents.guilds = True

class ThreadGuard(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)
        self.last_scan = "Not yet scanned"
        self.reopened = 0
        self.lock = asyncio.Lock()
        self.runner = None

    async def setup_hook(self):
        self.scanner.start()

    def target(self, guild):
        return GUILD_ID == 0 or guild.id == GUILD_ID

    async def reopen(self, thread, source):
        if not thread.archived and not thread.locked:
            return False
        try:
            await thread.edit(archived=False, locked=False,
                              reason=f"ThreadGuard automatic reopen: {source}")
            self.reopened += 1
            log.info("REOPENED | %s | %s", thread.name, thread.id)
            return True
        except discord.Forbidden:
            log.warning("FORBIDDEN | %s (%s): check Manage Threads and private-thread access",
                        thread.name, thread.id)
        except discord.NotFound:
            log.info("THREAD GONE | %s", thread.id)
        except discord.HTTPException as e:
            log.warning("DISCORD API ERROR | %s | %s", thread.id, e)
        return False

    async def scan_channel(self, channel):
        method = getattr(channel, "archived_threads", None)
        if not callable(method):
            return 0, 0
        found = opened = 0
        for private in (False, True):
            try:
                async for thread in channel.archived_threads(
                    limit=None, private=private, joined=False
                ):
                    found += 1
                    if await self.reopen(thread, "periodic scan"):
                        opened += 1
                    if DELAY:
                        await asyncio.sleep(DELAY)
            except discord.Forbidden:
                log.warning("NO ACCESS | channel=%s | private=%s", channel.id, private)
            except discord.HTTPException as e:
                log.warning("SCAN ERROR | channel=%s | private=%s | %s",
                            channel.id, private, e)
            except (AttributeError, TypeError):
                break
        return found, opened

    async def scan_guild(self, guild):
        found = opened = 0
        for channel in guild.channels:
            f, o = await self.scan_channel(channel)
            found += f
            opened += o
        log.info("SCAN COMPLETE | %s | archived=%s | reopened=%s",
                 guild.name, found, opened)

    @tasks.loop(seconds=INTERVAL)
    async def scanner(self):
        if self.lock.locked():
            return
        async with self.lock:
            for guild in self.guilds:
                if self.target(guild):
                    await self.scan_guild(guild)
            self.last_scan = discord.utils.utcnow().isoformat()

    @scanner.before_loop
    async def before_scanner(self):
        await self.wait_until_ready()

    async def on_ready(self):
        log.info("ONLINE as %s | guilds=%s", self.user, len(self.guilds))

    async def on_thread_create(self, thread):
        if self.target(thread.guild):
            log.info("NEW THREAD | %s | %s", thread.name, thread.id)
            if thread.archived or thread.locked:
                await self.reopen(thread, "new thread event")

    async def on_thread_update(self, before, after):
        if self.target(after.guild) and (after.archived or after.locked):
            await self.reopen(after, "archive/lock event")

    async def start_health_server(self):
        async def health(_):
            return web.json_response({
                "status": "ok",
                "bot_connected": self.is_ready(),
                "guild_count": len(self.guilds),
                "last_scan": self.last_scan,
                "reopened_since_start": self.reopened
            })
        app = web.Application()
        app.router.add_get("/", health)
        app.router.add_get("/health", health)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        await web.TCPSite(self.runner, "0.0.0.0", PORT).start()
        log.info("Health server listening on %s", PORT)

    async def close(self):
        if self.runner:
            await self.runner.cleanup()
        await super().close()

async def main():
    if not TOKEN:
        raise RuntimeError("Set DISCORD_TOKEN in Render Environment Variables.")
    bot = ThreadGuard()
    await bot.start_health_server()
    try:
        await bot.start(TOKEN)
    finally:
        await bot.close()

if __name__ == "__main__":
    asyncio.run(main())
