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


def format_runtime(minutes: int) -> str:
    if not minutes:
        return "0h 00min"
    hours = minutes // 60
    mins = minutes % 60
    return f"{hours}h {mins:02d}min"


def search_multi(query: str):
    url = "https://api.themoviedb.org/3/search/multi"
    params = {
        "api_key": TMDB_API_KEY,
        "query": query,
        "include_adult": False,
    }
    r = requests.get(url, params=params, timeout=20)
    r.raise_for_status()
    data = r.json().get("results", [])

    for item in data:
        if item.get("media_type") in ["movie", "tv"]:
            return item
    return None


def get_movie_details(movie_id: int):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}"
    params = {
        "api_key": TMDB_API_KEY,
        "append_to_response": "release_dates"
    }
    r = requests.get(url, params=params, timeout=20)
    r.raise_for_status()
    return r.json()


def get_tv_details(tv_id: int):
    url = f"https://api.themoviedb.org/3/tv/{tv_id}"
    params = {
        "api_key": TMDB_API_KEY,
        "append_to_response": "content_ratings"
    }
    r = requests.get(url, params=params, timeout=20)
    r.raise_for_status()
    return r.json()


def get_movie_certification(details: dict) -> str:
    release_dates = details.get("release_dates", {}).get("results", [])
    for country in ["US", "GB", "CA"]:
        for item in release_dates:
            if item.get("iso_3166_1") == country:
                for rd in item.get("release_dates", []):
                    cert = rd.get("certification")
                    if cert:
                        return cert
    return "NR"


def get_tv_certification(details: dict) -> str:
    ratings = details.get("content_ratings", {}).get("results", [])
    for country in ["US", "GB", "CA"]:
        for item in ratings:
            if item.get("iso_3166_1") == country:
                rating = item.get("rating")
                if rating:
                    return rating
    return "NR"


def build_caption(details: dict, media_type: str) -> str:
    if media_type == "movie":
        title = details.get("title", "Unknown")
        year = (details.get("release_date") or "")[:4]
        storyline = details.get("overview") or "No storyline available."
        rating = details.get("vote_average", 0)
        vote_count = details.get("vote_count", 0)
        runtime = format_runtime(details.get("runtime", 0))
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

    return (
        f"{label}: <a href=\"{tmdb_url}\">{display_title}</a>\n"
        f"Rating ⭐️: {rating_text} / 10\n"
        f"<code>({rating_text} based on {vote_count} user ratings) | {cert} | {runtime} |</code>\n"
        f"Story Line: {storyline}"
    )


@app.on_message(filters.private & filters.text & ~filters.command(["start"]))
async def movie_info(_, message):
    query = message.text.strip()

    try:
        result = search_multi(query)
        if not result:
            await message.reply_text("No movie or TV series found.")
            return

        media_type = result["media_type"]

        if media_type == "movie":
            details = get_movie_details(result["id"])
        else:
            details = get_tv_details(result["id"])

        caption = build_caption(details, media_type)

        backdrop_path = details.get("backdrop_path")
        poster_path = details.get("poster_path")

        if backdrop_path:
            image_url = f"https://image.tmdb.org/t/p/w780{backdrop_path}"
            await message.reply_photo(
                photo=image_url,
                caption=caption,
                parse_mode=ParseMode.HTML
            )
        elif poster_path:
            image_url = f"https://image.tmdb.org/t/p/w500{poster_path}"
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

    except Exception as e:
        await message.reply_text(f"Error: {e}")


@app.on_message(filters.command("start"))
async def start(_, message):
    await message.reply_text(
        "Send me a movie or TV series name and I’ll return the landscape image with formatted info."
    )


app.run()
