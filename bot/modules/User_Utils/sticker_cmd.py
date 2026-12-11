import cmdClient
import discord
from utils.lib import prop_tabulate

from .module import utils_module as module


def find_sticker(ctx: cmdClient.Context, arg: str) -> discord.GuildSticker | None:
    """
    Search for stickers based on name and ID.
    Name matching only checks the current guild's stickers.
    ID matching checks the current guild's stickers,
    then all stickers the client can see.
    
    Parameters
    ----------
    arg : str
        The name or ID to match against the stickers available.
    
    Returns
    -------
    discord.GuildSticker | None
        Returns a GuildSticker if a sticker is found, or None if no match.
    """
    # Priority: guild exact match > guild inexact match > exact match > inexact match
    if not arg.isdigit():
        if ctx.guild:
            return discord.utils.find(lambda e: arg.lower() == e.name.lower(),
                                      ctx.guild.stickers) or \
                   discord.utils.find(lambda e: arg.lower() in e.name.lower(),
                                      ctx.guild.stickers)

    # Valid emoji ID
    if ctx.guild:
        return discord.utils.get(ctx.guild.stickers, id=int(arg)) or \
            discord.utils.get(ctx.client.stickers, id=int(arg))
    else:
        return discord.utils.get(ctx.client.stickers, id=int(arg))



def extract_stickers(msg: discord.Message) -> discord.StickerItem | None:
    """
    Extract stickers from a given Message.
    
    Parameters
    ----------
    msg: discord.Message
        The Message to extract stickers, if any, from.
    
    Returns
    -------
    discord.StickerItem | None
        The StickerItem in the message, if any.
        May be a StandardSticker or GuildSticker.
    """
    if msg.stickers:
        for sticker in msg.stickers:
            return sticker


@module.cmd("sticker",
            desc="Displays info for and enlarges stickers",
            aliases=["stickers", "se"],
            flags=["e"])
async def cmd_sticker(ctx: cmdClient.Context, flags):
    """
    Usage``:
        {prefix}sticker [-e] [message reply | attached sticker | query]
        {prefix}stickers [-e]
        {prefix}se [message reply | attached sticker | query]
    Description:
        Displays some information about the provided sticker, and sends an enlarged version.
        The sticker can be provided by attaching it to the message, or replying to a message containing a sticker.
        If used as stickers, lists all stickers in the current guild.
        If used as se or given with -e flag, only shows the enlarged image.
    Flags::
        e: Only shows the enlarged sticker, with no other information.
    Examples``:
        {prefix}sticker burntjoy
        {prefix}sticker -e 
    """
    ref: discord.MessageReference | None = ctx.msg.reference
    msg: discord.Message | None = None
    stickers: list[discord.StickerItem | discord.GuildSticker] = []
    pages: list[discord.Embed] = []
    title: str = f"Stickers in {ctx.guild.name}" if ctx.alias == "stickers" else "Sticker Info!" 

    # Only attempt to fetch stickers if stickers alias is not used.
    if ctx.alias != "stickers":
        # First check: messages and channel history
        if not ctx.args:
            # Attempt to fetch stickers from referenced message if it exists.
            if ref:
                await ctx.ch.fetch_message(ref.message_id)
                if not ref.resolved:
                    msg = ctx.msg
                else:
                    if ref.resolved.message_snapshots:
                        msg = ref.resolved.message_snapshots[0]
                    elif ref.resolved:
                        msg = ref.resolved

            # It is possible to send the command and a sticker in the same message.
            elif ctx.msg.stickers:
                msg = ctx.msg

            # No stickers found, search recent messages.
            else:
                async for m in ctx.ch.history(limit=10):
                    if m.stickers:
                        stickers.append(extract_stickers(m))

                # No stickers found after search and no args provided.
                if not stickers and not ctx.args:
                    return await ctx.error_reply("No stickers found in the last 10 messages.")

            # Extract stickers from provided message reference etc.
            if msg:
                stickers.append(extract_stickers(msg))

        # Second check: command arguments
        if ctx.args:
            sticker = find_sticker(ctx, ctx.args)
            if not sticker:
                return await ctx.error_reply("No stickers found matching that query!")
            stickers.append(sticker)

    # Sanity checking if no stickers have been found yet. If no sticker, use the guild's sticker list.  
    if not stickers:
        if not ctx.guild:
            return await ctx.error_reply("This command can only be used in a guild!")

        if not ctx.guild.stickers:
            return await ctx.error_reply("This guild has no stickers added.")
        stickers = list(ctx.guild.stickers)


    if (ctx.alias != "se") and (not flags["e"]):
        for sticker in dict.fromkeys(stickers):
            # Try to fetch sticker and provide additional info if it can be seen.
            try:
                gsticker = await ctx.client.fetch_sticker(sticker.id)
            except discord.NotFound:
                pass

            prop_list = []
            value_list = []

            prop_list.append("Name")
            value_list.append(sticker.name)

            prop_list.append("ID")
            value_list.append(sticker.id)

            prop_list.append("Format")
            value_list.append(str(sticker.format).replace("StickerFormatType.", ""))

            prop_list.append("Link")
            value_list.append(f"[Click here]({sticker.url})")


            if isinstance(gsticker, discord.GuildSticker):
                # Only show guild name if the client can see it
                if gsticker.guild:
                    prop_list.append("Guild")
                    value_list.append(gsticker.guild)

                # Handle if the emoji is a custom emoji, and try to fetch it
                if gsticker.emoji.isdigit():
                        emoji = ctx.client.get_emoji(int(gsticker.emoji))
                        if not emoji:
                            emoji = gsticker.emoji
                else:
                    # The emoji can sometimes be Unicode or just text (even standard emojis).
                    # Only add colons if the emoji is just text for consistency.
                    if not gsticker.emoji.isascii():
                        emoji = f"{gsticker.emoji}"
                    else:
                        emoji = f":{gsticker.emoji}:"

                prop_list.append("Emoji")
                value_list.append(emoji)

                if gsticker.description:
                    prop_list.append("Description")
                    value_list.append(gsticker.description)

            if isinstance(gsticker, discord.StandardSticker):
                pack = await gsticker.pack()

                prop_list.append("Pack")
                value_list.append(pack.name)

                prop_list.append("Description")
                value_list.append(gsticker.description)


            desc =  prop_tabulate(prop_list, value_list)

            embed = discord.Embed(title=title, colour=discord.Colour.light_grey(),
                                  description=desc)
            embed.set_image(url=sticker.url)
            pages.append(embed)

    # Only show the sticker images and nothing else.
    else:
        for sticker in dict.fromkeys(stickers):
            embed = discord.Embed(colour=discord.Colour.light_grey())
            embed.set_image(url=sticker.url)
            pages.append(embed)


    await ctx.offer_delete(await ctx.pager(pages))