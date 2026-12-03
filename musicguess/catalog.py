
import asyncio
import aiohttp

from .db import add_track

SEARCH_TERMS = [
    "pop hits",
    "top hits",
    "русские популярные песни",
    "Russian pop",
    "K-pop hits",
    "Korean pop",
    "rock hits",
    "hip hop hits",
    "dance hits",
    "90s hits",
    "2000s hits",
    "indie pop",
    "Latin hits",
    "soundtrack hits",
    "Taylor Swift",
    "The Weeknd",
    "Billie Eilish",
    "Imagine Dragons",
]

async def import_itunes_tracks():
    timeout = aiohttp.ClientTimeout(
        total=60,
        connect=20,
        sock_read=40,
    )

    headers = {
        "User-Agent": "MusicGuess/1.0"
    }

    added = 0

    async with aiohttp.ClientSession(
        timeout=timeout,
        headers=headers
    ) as session:

        for term in SEARCH_TERMS:
            params = {
                "term": term,
                "media": "music",
                "entity": "song",
                "limit": 50,
                "country": "us",
            }

            for attempt in range(3):
                try:
                    async with session.get(
                        "https://itunes.apple.com/search",
                        params=params
                    ) as response:

                        response.raise_for_status()
                        data = await response.json()

                    found = 0

                    for item in data.get("results", []):
                        preview = item.get("previewUrl")
                        title = item.get("trackName")
                        artist = item.get("artistName")

                        if preview and title and artist:
                            inserted = await add_track(
                                title,
                                artist,
                                preview_url=preview
                            )
                            added += int(bool(inserted))
                            found += 1

                    print(
                        f"MusicGuess: {term}: "
                        f"found {found} previews"
                    )
                    break

                except Exception as exc:
                    print(
                        f"iTunes error for {term!r}, "
                        f"attempt {attempt + 1}: {exc}"
                    )

                    if attempt < 2:
                        await asyncio.sleep(3)

    print(f"MusicGuess: total new tracks added: {added}")
    return added
