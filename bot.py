import asyncio
import logging
import os
import time
import yt_dlp
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

# ലോഗിങ് സെറ്റ് ചെയ്യുക
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# എൻവയോൺമെന്റ് വേരിയബിളുകൾ
API_ID = os.environ.get("API_ID")
API_HASH = os.environ.get("API_HASH")
BOT_TOKEN = os.environ.get("BOT_TOKEN")

# വലിയ URL-കൾ സേവ് ചെയ്തു വെക്കാനുള്ള ഡിക്ഷണറി
USER_URLS = {}

# ഇവന്റ് ലൂപ്പ് സെറ്റ് ചെയ്യുന്നു
try:
    loop = asyncio.get_event_loop()
except RuntimeError:
    loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

# Pyrogram ക്ലയന്റ് initialization
app = Client(
    "jiohotstar_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN
)


# ലൈവ് പ്രോഗ്രസ് ബാർ ഹുക്ക്
def get_progress_hook(client, message):
    last_update_time = 0

    def progress_hook(d):
        nonlocal last_update_time
        if d["status"] == "downloading":
            current_time = time.time()
            if current_time - last_update_time > 3:
                percentage = d.get("_percent_str", "0%").strip()
                speed = d.get("_speed_str", "N/A").strip()
                eta = d.get("_eta_str", "N/A").strip()
                try:
                    asyncio.run_coroutine_threadsafe(
                        message.edit_text(
                            f"📥 Downloading...\n\n"
                            f"📊 Percentage: {percentage}\n"
                            f"🚀 Speed: {speed}\n"
                            f"⏱️ ETA: {eta}"
                        ),
                        client.loop
                    )
                except Exception:
                    pass
                last_update_time = current_time

    return progress_hook


# /start കമാൻഡ് (താഴെ Settings ബട്ടൺ സഹിതം)
@app.on_message(filters.command("start") & filters.private)
async def start_command(client, message):
    start_keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⚙️ Settings", callback_data="setting")
        ]
    ])
    await message.reply_text(
        "👋 Hello! Welcome to Aha TV Downloader Bot.\n\n"
        "Send any Aha TV link, and you can download it as MP3 Audio or Video!",
        reply_markup=start_keyboard
    )


# Settings ബട്ടൺ ക്ലിക്ക് ചെയ്യുമ്പോൾ പ്രവർത്തിക്കുന്ന ഹാൻഡ്‌ലർ
@app.on_callback_query(filters.regex("^setting$"))
async def settings_callback(client, callback_query: CallbackQuery):
    cookie_status = "Available (cookies.txt)" if os.path.exists("cookies.txt") else "Not Found"
    await callback_query.message.edit_text(
        f"⚙️ **Bot Settings**\n\n"
        f"• Audio Format: `MP3 (192kbps)`\n"
        f"• Cookies Status: `{cookie_status}`\n\n"
        f"Send a link to start downloading.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Back", callback_data="back_to_start")]
        ])
    )


# Back ബട്ടൺ ഹാൻഡ്‌ലർ
@app.on_callback_query(filters.regex("^back_to_start$"))
async def back_to_start_callback(client, callback_query: CallbackQuery):
    start_keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⚙️ Settings", callback_data="setting")
        ]
    ])
    await callback_query.message.edit_text(
        "👋 Hello! Welcome to Aha TV Downloader Bot.\n\n"
        "Send any Aha TV link, and you can download it as MP3 Audio or Video!",
        reply_markup=start_keyboard
    )


def _fetch_title(url):
    ydl_opts = {"quiet": True, "no_warnings": True, "skip_download": True}
    if os.path.exists("cookies.txt"):
        ydl_opts["cookiefile"] = "cookies.txt"
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        return info.get("title") or url


# https ലിങ്കുകൾ ഉൾപ്പെടെയുള്ള ലിങ്കുകൾ ഓട്ടോമാറ്റിക്കായി തിരിച്ചറിയുന്ന ഹാൻഡ്‌ലർ
@app.on_message(filters.text & filters.private & ~filters.command("start"))
async def get_link(client, message):
    url = message.text.strip()
    user_id = message.from_user.id
    url_lower = url.lower()

    supported_domains = (
        "primevideo.com",
        "jiohotstar.com",
        "hotstar.com",
        "youtube.com",
        "youtu.be"
    )

    if any(domain in url_lower for domain in supported_domains):
        USER_URLS[user_id] = url
        detect_msg = await message.reply_text(
            f"📥 Link detected! Fetching details...\n\n"
            f"🔗 **URL:** `{url}`\n\n"
            f"🔄 **Processing...**"
        )

        try:
            title = await asyncio.wait_for(asyncio.to_thread(_fetch_title, url), timeout=12)
        except Exception:
            title = url

        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("🎵 Extract MP3 Audio (Recommended)", callback_data="dl|audio|mp3")
            ],
            [
                InlineKeyboardButton("📹 720p Video", callback_data="dl|video|720"),
                InlineKeyboardButton("📹 480p Video", callback_data="dl|video|480")
            ]
        ])

        await detect_msg.edit_text(
            f"📥 **Link Detected! Please select your required format:**\n\n"
            f"🎬 **Title:** `{title}`\n"
            f"🔗 **URL:** `{url}`\n\n"
            f"🔄 **Ready for download...**",
            reply_markup=keyboard
        )
    else:
        await message.reply_text("❌ Please send a valid Aha TV link.")


def _run_yt_dlp(ydl_opts, url, media_type):
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        if media_type == "audio":
            filename = os.path.splitext(filename)[0] + ".mp3"
        return filename


# ഡൗൺലോഡ് പ്രോസസ്സ് ഹാൻഡ്‌ലർ
@app.on_callback_query(filters.regex("^dl\\|"))
async def download_media(client, callback_query: CallbackQuery):
    data_parts = callback_query.data.split("|")
    media_type = data_parts[1]  # video അല്ലെങ്കിൽ audio
    quality = data_parts[2]

    user_id = callback_query.from_user.id
    url = USER_URLS.get(user_id)

    if not url:
        await callback_query.message.edit_text("❌ Link expired. Please send the link again.")
        return

    if media_type == "audio":
        status_msg = await callback_query.message.edit_text("🎵 Extracting MP3 audio... Please wait...")
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": "downloads/%(title)s.%(ext)s",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
            "progress_hooks": [get_progress_hook(client, status_msg)],
        }
    else:
        status_msg = await callback_query.message.edit_text(f"📥 Downloading {quality}p video... Please wait...")
        ydl_opts = {
            "format": f"bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best",
            "outtmpl": "downloads/%(title)s.%(ext)s",
            "progress_hooks": [get_progress_hook(client, status_msg)],
        }

    # cookies.txt ഫയൽ ഉണ്ടെങ്കിൽ ഉപയോഗിക്കുന്നു
    if os.path.exists("cookies.txt"):
        ydl_opts["cookiefile"] = "cookies.txt"

    filename = None
    try:
        os.makedirs("downloads", exist_ok=True)
        filename = await asyncio.to_thread(_run_yt_dlp, ydl_opts, url, media_type)

        await status_msg.edit_text("📤 Uploading to Telegram...")

        if media_type == "audio":
            await client.send_audio(
                chat_id=callback_query.message.chat.id,
                audio=filename,
                caption="🎵 Here is your Aha TV MP3 Audio!"
            )
        else:
            await client.send_video(
                chat_id=callback_query.message.chat.id,
                video=filename,
                caption=f"📹 Here is your Aha TV Video ({quality}p)!"
            )

        await status_msg.delete()

    except Exception as e:
        await status_msg.edit_text(f"❌ Download failed: {str(e)}")
    finally:
        # ഫയൽ ക്ലീനപ്പ്
        if filename and os.path.exists(filename):
            os.remove(filename)


if __name__ == "__main__":
    print("Bot is running...")
    app.run()
