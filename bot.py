import discord
from discord.ext import commands
import os
import datetime



GUILD_ID = 1469892713292894243
PANEL_CHANNEL_ID = 1469905253381177437
LOG_CHANNEL_ID = 1475311996193734819

# ===============================
# 🎫 TICKET CONFIG
# ===============================

TICKET_TYPES = {
    "support": {
        "label": "🟢 General Support",
        "description": "General assistance",
        "category_id": 1469914710249046137,
        "roles": [1469897081111183506],
        "color": discord.Color.green()
    },
    "partnership": {
        "label": "🔵 Partnership",
        "description": "Alliance requests",
        "category_id": 1471649150025076859,
        "roles": [1469895522167947376],
        "color": discord.Color.blurple()
    },
    "ia": {
        "label": "🔴 Internal Affairs",
        "description": "Reports & investigations",
        "category_id": 1471649006668091432,
        "roles": [1469896418528596030],
        "color": discord.Color.red()
    }
}

intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

claimed_tickets = {}  # channel_id: staff_id

# ===============================
# 🎫 CREATE TICKET
# ===============================

async def create_ticket(interaction: discord.Interaction, ticket_type: str):

    guild = interaction.guild
    user = interaction.user
    config = TICKET_TYPES[ticket_type]

    for channel in guild.text_channels:
        if channel.name == f"{ticket_type}-{user.id}":
            await interaction.response.send_message(
                f"You already have a ticket: {channel.mention}",
                ephemeral=True
            )
            return

    category = guild.get_channel(config["category_id"])
    if not category:
        await interaction.response.send_message("Category not found.", ephemeral=True)
        return

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(read_messages=False),
        user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
        guild.me: discord.PermissionOverwrite(read_messages=True)
    }

    role_mentions = []
    for role_id in config["roles"]:
        role = guild.get_role(role_id)
        if role:
            overwrites[role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)
            role_mentions.append(role.mention)

    channel = await guild.create_text_channel(
        name=f"{ticket_type}-{user.id}",
        category=category,
        overwrites=overwrites
    )

    embed = discord.Embed(
        title=config["label"],
        description=f"{user.mention}, your ticket is now open.\n\nA staff member will claim this ticket shortly.",
        color=config["color"]
    )

    await channel.send(" ".join(role_mentions))
    await channel.send(embed=embed, view=TicketControlView())

    await interaction.response.send_message(
        f"Ticket created: {channel.mention}",
        ephemeral=True
    )

# ===============================
# 🔽 DROPDOWN PANEL
# ===============================

class TicketDropdown(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label=data["label"],
                description=data["description"],
                value=key
            )
            for key, data in TICKET_TYPES.items()
        ]

        super().__init__(
            placeholder="Select ticket category...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="ticket_dropdown"
        )

    async def callback(self, interaction: discord.Interaction):
        await create_ticket(interaction, self.values[0])


class TicketPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketDropdown())

# ===============================
# 🎟 CLAIM + CLOSE SYSTEM
# ===============================

class TicketControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="🛠 Claim",
        style=discord.ButtonStyle.secondary,
        custom_id="claim_ticket"
    )
    async def claim_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):

        if interaction.channel.id in claimed_tickets:
            await interaction.response.send_message(
                "This ticket is already claimed.",
                ephemeral=True
            )
            return

        claimed_tickets[interaction.channel.id] = interaction.user.id

        await interaction.response.send_message(
            f"Ticket claimed by {interaction.user.mention}",
            ephemeral=False
        )

    @discord.ui.button(
        label="🔒 Close",
        style=discord.ButtonStyle.danger,
        custom_id="close_ticket"
    )
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):

        channel = interaction.channel

        if interaction.channel.id not in claimed_tickets:
            await interaction.response.send_message(
                "Ticket must be claimed before closing.",
                ephemeral=True
            )
            return

        if claimed_tickets[channel.id] != interaction.user.id:
            await interaction.response.send_message(
                "Only the staff member who claimed this ticket can close it.",
                ephemeral=True
            )
            return

        await interaction.response.send_message(
            "Generating transcript...",
            ephemeral=True
        )

        await generate_html_transcript(channel)

        await channel.delete()

# ===============================
# 📄 HTML TRANSCRIPT SYSTEM
# ===============================

async def generate_html_transcript(channel):

    if not os.path.exists("transcripts"):
        os.makedirs("transcripts")

    filename = f"transcripts/{channel.name}.html"

    messages = []
    async for msg in channel.history(limit=None, oldest_first=True):
        timestamp = msg.created_at.strftime("%Y-%m-%d %H:%M")
        content = msg.content.replace("<", "&lt;").replace(">", "&gt;")
        messages.append(f"""
        <div class="message">
            <span class="author">{msg.author}</span>
            <span class="time">{timestamp}</span>
            <div class="content">{content}</div>
        </div>
        """)

    html_content = f"""
    <html>
    <head>
        <style>
            body {{
                background-color: #2c2f33;
                color: white;
                font-family: Arial;
            }}
            .message {{
                margin-bottom: 15px;
                padding: 10px;
                background-color: #23272a;
                border-radius: 8px;
            }}
            .author {{
                font-weight: bold;
                color: #7289da;
            }}
            .time {{
                font-size: 0.8em;
                color: gray;
                margin-left: 10px;
            }}
            .content {{
                margin-top: 5px;
            }}
        </style>
    </head>
    <body>
        <h2>Transcript: {channel.name}</h2>
        {''.join(messages)}
    </body>
    </html>
    """

    with open(filename, "w", encoding="utf-8") as f:
        f.write(html_content)

    log_channel = bot.get_channel(LOG_CHANNEL_ID)

    if log_channel:
        await log_channel.send(
            content=f"Transcript for {channel.name}",
            file=discord.File(filename)
        )

# ===============================
# 🚀 AUTO PANEL ON START
# ===============================

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} - bot.py:272")

    bot.add_view(TicketPanel())
    bot.add_view(TicketControlView())

    channel = bot.get_channel(PANEL_CHANNEL_ID)

    if channel:
        embed = discord.Embed(
            title="🎫 Support Ticket Center",
            description=(
                "Select a category below to open a ticket.\n\n"
                "• General Support\n"
                "• Partnership\n"
                "• Internal Affairs\n"
                "• If you are opening a partnership ticket, it is required to have 100+ members and 2 reps. If you have any other questions feel free to make a ticket.\n\n"
                "Our team will assist you shortly."
            ),
            color=discord.Color.gold()
        )
        embed.set_footer(text="Professional Ticket System")

        await channel.purge(limit=5)
        await channel.send(embed=embed, view=TicketPanel())
# ===============================
# 🔄 LOAD COGS + SYNC COMMANDS
# ===============================

@bot.event
async def setup_hook():
    print("Loading cogs... - bot.py:302")

    extensions = [
        "cogs.moderation",
        "cogs.warnings",
        "cogs.promotion",
        "cogs.session",
        "cogs.staff",
        "cogs.ticket",
    ]

    for ext in extensions:
        try:
            await bot.load_extension(ext)
            print(f"Loaded {ext} - bot.py:316")
        except Exception as e:
            print(f"Failed to load {ext}: {e} - bot.py:318")

    try:
        synced = await bot.tree.sync(guild=discord.Object(id=GUILD_ID))
        print(f"Synced {len(synced)} commands. - bot.py:322")
    except Exception as e:
        print(f"Sync failed: {e} - bot.py:324")
bot.run(os.getenv("TOKEN"))