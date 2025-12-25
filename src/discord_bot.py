import asyncio
import logging
import re
from typing import Dict, List
from src.services.dispatcher import RequestDispatcher

import discord
from discord import app_commands


logger = logging.getLogger("discord_bot")



class DiscordAIBridge(discord.Client):
    def __init__(self, cfg, ai_client, **options):
        """Bridge between Discord and a generic AI backend client.

        `ai_client` must implement `create_chat_completion(model, messages)` and
        optionally `close()`.
        """
        super().__init__(**options)
        self.cfg = cfg
        self.ai_client = ai_client
        self.channel_histories: Dict[int, List[dict]] = {}
        self.max_history_messages = 20
        self.tree = app_commands.CommandTree(self)
        self._commands_registered = False
        # Create a local RequestDispatcher to gate AI calls
        try:
            self.dispatcher = RequestDispatcher(cfg)
        except Exception:
            self.dispatcher = None

    def _replace_plain_id_mentions(self, text: str) -> str:
        """Replace occurrences of '@<digits>' (17-19 digits) with Discord mention
        tokens '<@digits>' except when inside code blocks (```) or inline code (`...`).
        This avoids turning code samples into mentions.
        """
        if not text:
            return text

        id_regex = re.compile(r"@(?P<id>\d{17,19})")

        # Split by triple-backtick code blocks and only process outside those blocks
        parts = re.split(r'(```.*?```)', text, flags=re.DOTALL)
        for i in range(0, len(parts)):
            # even indices are outside triple-backtick blocks
            if i % 2 == 0:
                # Also avoid inline code by splitting on single backticks
                inline_parts = re.split(r'(`[^`]*`)', parts[i])
                for j in range(0, len(inline_parts)):
                    if j % 2 == 0:
                        inline_parts[j] = id_regex.sub(r'<@\g<id>>', inline_parts[j])
                parts[i] = ''.join(inline_parts)

        return ''.join(parts)

    def _replace_plain_mentions(self, text: str, guild: discord.Guild = None) -> str:
        """Replace plain numeric @IDs and simple @usernames with proper Discord mention
        tokens (<@id>). Username replacements only occur when a matching member is
        present in `guild`. Code blocks and inline code are preserved.
        """
        # First convert numeric @ids safely
        text = self._replace_plain_id_mentions(text)
        if not text or guild is None:
            return text

        name_regex = re.compile(r"@(?P<name>[A-Za-z0-9_\-]{2,32})")

        parts = re.split(r'(```.*?```)', text, flags=re.DOTALL)
        for i in range(0, len(parts)):
            if i % 2 == 0:
                inline_parts = re.split(r'(`[^`]*`)', parts[i])
                for j in range(0, len(inline_parts)):
                    if j % 2 == 0:
                        def _repl(m: re.Match) -> str:
                            name = m.group('name')
                            try:
                                for mem in guild.members:
                                    if (getattr(mem, 'display_name', '').lower() == name.lower()) or (getattr(mem, 'name', '').lower() == name.lower()):
                                        return f"<@{mem.id}>"
                            except Exception:
                                return m.group(0)
                            return m.group(0)

                        inline_parts[j] = name_regex.sub(_repl, inline_parts[j])
                parts[i] = ''.join(inline_parts)

        return ''.join(parts)

    async def on_ready(self):
        logger.info("Logged in as %s (id=%s)", self.user, self.user.id)
        # Register and sync slash commands once on ready
        if not self._commands_registered:
            try:
                self._register_commands()
                # Sync commands to every guild the bot is a member of
                if self.guilds:
                    for g in self.guilds:
                        try:
                            guild_obj = discord.Object(id=int(g.id))
                            await self.tree.sync(guild=guild_obj)
                            logger.info("Synced commands to guild %s", g.id)
                        except Exception:
                            logger.exception("Failed to sync commands to guild %s", g.id)
                else:
                    await self.tree.sync()
                    logger.info("Synced global commands")
            except Exception:
                logger.exception("Failed to register/sync app commands")
            self._commands_registered = True

    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        # Only respond when explicitly mentioned
        if self.user not in message.mentions:
            return

        # Prepare content and normalize mentions
        content = message.content
        # remove the explicit mention of the bot
        mention_str1 = f"<@!{self.user.id}>"
        mention_str2 = f"<@{self.user.id}>"
        content = content.replace(mention_str1, "").replace(mention_str2, "").strip()

        # replace other mention tokens with readable display names
        try:
            for m in message.mentions:
                if m.id == self.user.id:
                    continue
                disp = getattr(m, "display_name", None) or getattr(m, "name", None) or str(m.id)
                content = content.replace(f"<@!{m.id}>", f"@{disp}")
                content = content.replace(f"<@{m.id}>", f"@{disp}")
        except Exception:
            logger.exception("Failed to normalize mentions in message content")

        if not content:
            await message.channel.send("Yes? wtf do you want? try including a message next time")
            await asyncio.sleep(2)
            await message.channel.send("bitch i was sleeping... ")
            return

        channel_id = message.channel.id
        history = self.channel_histories.setdefault(channel_id, [])

        # Build messages for the configured backend
        messages = []
        messages.append({"role": "system", "content": self.cfg.system_prompt})

        # If this message is a reply to another message, attempt to include the referenced message
        try:
            ref = message.reference
            if ref and getattr(ref, "message_id", None):
                ref_msg = None
                resolved = getattr(ref, "resolved", None)
                if resolved:
                    ref_msg = resolved
                else:
                    try:
                        ref_msg = await message.channel.fetch_message(ref.message_id)
                    except Exception:
                        logger.exception("Failed to fetch referenced message %s", ref.message_id)
                        ref_msg = None

                if ref_msg:
                    role = "assistant" if (ref_msg.author.bot and ref_msg.author == self.user) else "user"
                    ref_content = ref_msg.content or ""
                    try:
                        for m in getattr(ref_msg, "mentions", []):
                            disp = getattr(m, "display_name", None) or getattr(m, "name", None) or str(m.id)
                            ref_content = ref_content.replace(f"<@!{m.id}>", f"@{disp}")
                            ref_content = ref_content.replace(f"<@{m.id}>", f"@{disp}")
                    except Exception:
                        logger.exception("Failed to normalize mentions in referenced message")
                    author_name = getattr(ref_msg.author, "display_name", None) or getattr(ref_msg.author, "name", None)
                    messages.append({"role": role, "content": f"[{author_name}] {ref_content}"})
        except Exception:
            logger.exception("Error while retrieving referenced message for context")

        # Append recent history
        for h in history[-self.max_history_messages:]:
            messages.append(h)

        # Append the current user's message with display name metadata
        user_name = getattr(message.author, "display_name", None) or getattr(message.author, "name", None)
        messages.append({"role": "user", "content": f"[{user_name}] {content}"})

        # Send the request asynchronously so we don't block the event loop handling other events
        asyncio.create_task(self._handle_ai_request(message, messages))

    def _register_commands(self):
        choices = [
            app_commands.Choice(name="default", value="default"),
            app_commands.Choice(name="nohistory", value="nohistory"),
            app_commands.Choice(name="channel", value="channel"),
            app_commands.Choice(name="user", value="user"),
        ]

        @self.tree.command(name="ask", description="Ask the AI with optional history modes")
        @app_commands.describe(prompt="Prompt to send to the AI", mode="History mode", count="Number of messages for history")
        @app_commands.choices(mode=choices)
        async def ask(interaction: discord.Interaction, prompt: str, mode: str = "default", count: int = 8):
            await interaction.response.defer()

            messages = [{"role": "system", "content": self.cfg.system_prompt}]

            try:
                if mode == "nohistory":
                    pass
                elif mode == "channel":
                    fetch_n = max(1, min(count, 200))
                    ctx_msgs = []
                    async for m in interaction.channel.history(limit=fetch_n, before=None, oldest_first=False):
                        role = "assistant" if m.author.bot else "user"
                        ctx_msgs.append({"role": role, "content": m.content or ""})
                    for h in reversed(ctx_msgs):
                        messages.append(h)
                elif mode == "user":
                    fetch_n = max(1, min(count, 200))
                    ctx_msgs = []
                    async for m in interaction.channel.history(limit=200, before=None, oldest_first=False):
                        if m.author == interaction.user and not m.author.bot:
                            ctx_msgs.append({"role": "user", "content": m.content or ""})
                            if len(ctx_msgs) >= fetch_n:
                                break
                    for h in reversed(ctx_msgs):
                        messages.append(h)
                else:
                    channel_id = interaction.channel.id
                    history = self.channel_histories.setdefault(channel_id, [])
                    for h in history[-self.max_history_messages:]:
                        messages.append(h)

                messages.append({"role": "user", "content": prompt})

                # Use dispatcher for slash-command too if available
                try:
                    if self.dispatcher:
                        async def _coro():
                            return await self.ai_client.create_chat_completion(self.cfg.get_backend_cfg(self.cfg.ai_system).get("model", "qwen2.5:14b"), messages)

                        fut = self.dispatcher.submit(interaction.user.id, self.cfg.ai_system, _coro)
                        resp = await fut
                    else:
                        resp = await self.ai_client.create_chat_completion(self.cfg.get_backend_cfg(self.cfg.ai_system).get("model", "qwen2.5:14b"), messages)
                except Exception as e:
                    if getattr(e, '__class__', None).__name__ == 'RequestRejected':
                        await interaction.followup.send("Your request was rejected due to rate/queue limits. Try again later.")
                        return
                    raise
                choice = resp.get("choices", [{}])[0]
                assistant_message = choice.get("message", {}).get("content")
                # Normalize plain numeric ID mentions or @usernames produced by the model
                try:
                    assistant_message = self._replace_plain_mentions(assistant_message, guild=interaction.guild)
                except Exception:
                    logger.exception("Failed to normalize ID mentions in /ask response")
                if not assistant_message:
                    await interaction.followup.send("No response from model")
                    return

                channel_id = interaction.channel.id
                history = self.channel_histories.setdefault(channel_id, [])
                history.append({"role": "user", "content": prompt})
                history.append({"role": "assistant", "content": assistant_message})

                async def _split_and_send_followup(text: str, limit: int = 2000):
                    if not text:
                        return
                    reserve_for_header = 10
                    effective_limit = limit - reserve_for_header
                    lines = text.splitlines(keepends=True)
                    chunks = []
                    cur = ""
                    for line in lines:
                        if len(cur) + len(line) <= effective_limit:
                            cur += line
                        else:
                            if cur:
                                chunks.append(cur)
                            if len(line) > effective_limit:
                                start = 0
                                while start < len(line):
                                    part = line[start : start + effective_limit]
                                    chunks.append(part)
                                    start += effective_limit
                                cur = ""
                            else:
                                cur = line
                    if cur:
                        chunks.append(cur)

                    total = len(chunks)
                    for idx, chunk in enumerate(chunks):
                        if total > 1:
                            header = f"{idx+1}/{total}\n"
                            to_send = header + chunk
                        else:
                            to_send = chunk
                        if len(to_send) > limit:
                            to_send = to_send[:limit]
                        await interaction.followup.send(to_send)

                await _split_and_send_followup(assistant_message)

            except Exception:
                logger.exception("/ask command failed")
                try:
                    await interaction.followup.send("Error while processing request; check logs.")
                except Exception:
                    logger.exception("Failed to send followup for /ask")

    async def _handle_ai_request(self, message: discord.Message, messages_payload: List[dict]):
        try:
            backend_cfg = self.cfg.get_backend_cfg(self.cfg.ai_system)
            model = backend_cfg.get("model", "qwen2.5:14b")

            # Use dispatcher if available to enforce rate limits and queuing
            try:
                if self.dispatcher:
                    async def _coro():
                        return await self.ai_client.create_chat_completion(model, messages_payload)

                    fut = self.dispatcher.submit(message.author.id, self.cfg.ai_system, _coro)
                    resp = await fut
                else:
                    resp = await self.ai_client.create_chat_completion(model, messages_payload)
            except Exception as e:
                # Map RequestRejected to user-visible message
                if isinstance(e, Exception) and getattr(e, '__class__', None).__name__ == 'RequestRejected':
                    await message.channel.send("Your request was rejected due to rate/queue limits. Try again later.")
                    return
                raise

            # OpenWebUI/OpenAI-compatible returns choices[0].message.content
            choice = resp.get("choices", [{}])[0]
            assistant_message = choice.get("message", {}).get("content")

            # Convert plain numeric @IDs or @usernames into proper Discord mentions before storing/sending
            try:
                assistant_message = self._replace_plain_mentions(assistant_message, guild=getattr(message, 'guild', None))
            except Exception:
                logger.exception("Failed to normalize ID mentions in assistant response")

            if not assistant_message:
                logger.error("No assistant content in response: %s", resp)
                await message.channel.send("Sorry, I couldn't get a response from the model.")
                return

            # Store user and assistant in history
            channel_id = message.channel.id
            history = self.channel_histories.setdefault(channel_id, [])
            history.append({"role": "user", "content": messages_payload[-1]["content"]})
            history.append({"role": "assistant", "content": assistant_message})

            # Send the assistant's reply (split into multiple Discord messages if too long)
            async def _split_and_send(text: str, channel: discord.abc.Messageable, limit: int = 2000):
                if not text:
                    return

                # Reserve a small amount for chunk headers like "1/4\n"
                reserve_for_header = 10
                effective_limit = limit - reserve_for_header

                lines = text.splitlines(keepends=True)
                chunks: List[str] = []
                cur = ""
                for line in lines:
                    if len(cur) + len(line) <= effective_limit:
                        cur += line
                    else:
                        if cur:
                            chunks.append(cur)
                        # If a single line is larger than effective_limit, force-split it
                        if len(line) > effective_limit:
                            start = 0
                            while start < len(line):
                                part = line[start : start + effective_limit]
                                chunks.append(part)
                                start += effective_limit
                            cur = ""
                        else:
                            cur = line
                if cur:
                    chunks.append(cur)

                total = len(chunks)
                for idx, chunk in enumerate(chunks):
                    if total > 1:
                        header = f"{idx+1}/{total}\n"
                        to_send = header + chunk
                    else:
                        to_send = chunk

                    # final safety truncate in case header overflowed reservation
                    if len(to_send) > limit:
                        to_send = to_send[:limit]

                    await channel.send(to_send)

            await _split_and_send(assistant_message, message.channel)

        except Exception:
            logger.exception("Error while processing AI request")
            try:
                await message.channel.send("An error occurred while contacting the model. Check logs.")
            except Exception:
                logger.exception("Failed to send error message to Discord channel")
