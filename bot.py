import html
import requests
from pyrogram import Client, filters
from pyrogram.enums import ParseMode

API_ID = 28874393
API_HASH = "b75001191909efeabb3355ebb78323b7"
BOT_TOKEN = "2143562935:AAF96SiBaBFC6peCISBf2h5_FUwmDAgqb50"
TMDB_API_KEY = "520cf9142629dde02d14dc20cb738091"

app = Client(
    "movie_info_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN
)

TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p"
BACKDROP_SIZE = "w780"
POSTER_SIZE = "w500"


def tmdb_get(endpoint: str, params: dict | None = None) -> dict:
    url = f"https://api.themoviedb.org/3/{endpoint}"
    final_params = {
        "api_key": TMDB_API_KEY,
        "language": "en-US"
    }
    if params:
        final_params.update(params)

    response = requests.get(url, params=final_params, timeout=20)
    response.raise_for_status()
    return response.json()


def search_multi(query: str) -> dict | None:
    data = tmdb_get(
        "search/multi",
        {
            "query": query,
            "include_adult": False
        }
    )

    for item in data.get("results", []):
        if item.get("media_type") in ["movie", "tv"]:
            return item
    return None


def get_movie_details(movie_id: int) -> dict:
    return tmdb_get(
        f"movie/{movie_id}",
        {"append_to_response": "release_dates"}
    )


def get_tv_details(tv_id: int) -> dict:
    return tmdb_get(
        f"tv/{tv_id}",
        {"append_to_response": "content_ratings"}
    )


def get_images(media_type: str, media_id: int) -> dict:
    return tmdb_get(
        f"{media_type}/{media_id}/images",
        {
            "include_image_language": "en,null"
        }
    )


def format_runtime(minutes: int | None) -> str:
    if not minutes or minutes <= 0:
        return "0h 00min"
    hours = minutes // 60
    mins = minutes % 60
    return f"{hours}h {mins:02d}min"


def get_movie_certification(details: dict) -> str:
    release_dates = details.get("release_dates", {}).get("results", [])

    for country in ["US", "GB", "CA"]:
        for item in release_dates:
            if item.get("iso_3166_1") == country:
                for rd in item.get("release_dates", []):
                    cert = (rd.get("certification") or "").strip()
                    if cert:
                        return cert
    return "NR"


def get_tv_certification(details: dict) -> str:
    ratings = details.get("content_ratings", {}).get("results", [])

    for country in ["US", "GB", "CA"]:
        for item in ratings:
            if item.get("iso_3166_1") == country:
                rating = (item.get("rating") or "").strip()
                if rating:
                    return rating
    return "NR"


def choose_best_backdrop(images: dict) -> str | None:
    backdrops = images.get("backdrops", [])
    if not backdrops:
        return None

    english_backdrops = [img for img in backdrops if img.get("iso_639_1") == "en"]
    null_language_backdrops = [img for img in backdrops if img.get("iso_639_1") is None]

    def sort_key(img: dict):
        return (
            img.get("vote_average", 0),
            img.get("vote_count", 0),
            img.get("width", 0)
        )

    if english_backdrops:
        best = sorted(english_backdrops, key=sort_key, reverse=True)[0]
        return best.get("file_path")

    if null_language_backdrops:
        best = sorted(null_language_backdrops, key=sort_key, reverse=True)[0]
        return best.get("file_path")

    best = sorted(backdrops, key=sort_key, reverse=True)[0]
    return best.get("file_path")


def build_image_url(file_path: str, size: str) -> str:
    return f"{TMDB_IMAGE_BASE}/{size}{file_path}"


def build_caption(details: dict, media_type: str, download_link: str) -> str:
    if media_type == "movie":
        title = details.get("title", "Unknown")
        year = (details.get("release_date") or "")[:4]
        storyline = details.get("overview") or "No storyline available."
        rating = details.get("vote_average", 0)
        vote_count = details.get("vote_count", 0)
        runtime = format_runtime(details.get("runtime"))
        cert = get_movie_certification(details)
        tmdb_url = f"https://www.themoviedb.org/movie/{details['id']}"
        label = "Movie"
    else:
        title = details.get("name", "Unknown")
        year = (details.get("first_air_date") or "")[:4]
        storyline = details.get("overview") or "No storyline available."
        rating = details.get("vote_average", 0)
        vote_count = details.get("vote_count", 0)
        episode_run_time = details.get("episode_run_time", [])
        runtime = format_runtime(episode_run_time[0] if episode_run_time else 0)
        cert = get_tv_certification(details)
        tmdb_url = f"https://www.themoviedb.org/tv/{details['id']}"
        label = "TV Series"

    rating_text = f"{rating:.1f}" if rating else "N/A"
    display_title = f"{title} {year}".strip()

    safe_title = html.escape(display_title)
    safe_storyline = html.escape(storyline)
    safe_download_link = html.escape(download_link, quote=True)

    return (
        f"{label}: <a href=\"{tmdb_url}\">{safe_title}</a>\n"
        f"Rating ⭐️: {rating_text} / 10\n"
        f"<code>({rating_text} based on {vote_count} user ratings) | {cert} | {runtime} |</code>\n"
        f"Story Line: {safe_storyline}\n\n"
        f"<b><a href=\"{safe_download_link}\">➡️CLICK HERE TO DOWNLOAD ⬅️</a></b>"
    )


@app.on_message(filters.command("start") & filters.private)
async def start_handler(_, message):
    await message.reply_text(
        "Send in this format:\n\nMovie Name - https://your-download-link.com"
    )


@app.on_message(filters.private & filters.text & ~filters.command(["start"]))
async def movie_handler(_, message):
    text = (message.text or "").strip()

    if " - " not in text:
        await message.reply_text(
            "Use this format:\n\nMovie Name - https://your-download-link.com"
        )
        return

    query, download_link = text.split(" - ", 1)
    query = query.strip()
    download_link = download_link.strip()

    if not query:
        await message.reply_text("Movie or TV series name is missing.")
        return

    if not (download_link.startswith("http://") or download_link.startswith("https://")):
        await message.reply_text(
            "Your download link must start with http:// or https://\n\n"
            "Example:\nInvincible - https://example.com/file"
        )
        return

    try:
        result = search_multi(query)

        if not result:
            await message.reply_text("No movie or TV series found.")
            return

        media_type = result.get("media_type")
        media_id = result.get("id")

        if media_type == "movie":
            details = get_movie_details(media_id)
        elif media_type == "tv":
            details = get_tv_details(media_id)
        else:
            await message.reply_text("Unsupported media type found.")
            return

        caption = build_caption(details, media_type, download_link)

        image_url = None

        try:
            images = get_images(media_type, media_id)
            backdrop_path = choose_best_backdrop(images)
            if backdrop_path:
                image_url = build_image_url(backdrop_path, BACKDROP_SIZE)
        except Exception:
            image_url = None

        if not image_url:
            fallback_backdrop = details.get("backdrop_path")
            if fallback_backdrop:
                image_url = build_image_url(fallback_backdrop, BACKDROP_SIZE)

        if not image_url:
            poster_path = details.get("poster_path")
            if poster_path:
                image_url = build_image_url(poster_path, POSTER_SIZE)

        if image_url:
            await message.reply_photo(
                photo=image_url,
                caption=caption,
                parse_mode=ParseMode.HTML
            )
        else:
            await message.reply_text(
                caption,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True
            )

    except requests.HTTPError as e:
        await message.reply_text(f"TMDb request failed: {e}")
    except Exception as e:
        await message.reply_text(f"Error: {e}")


if __name__ == "__main__":
    print("Bot is running...")
    app.run()
