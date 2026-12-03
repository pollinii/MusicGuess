import aiohttp
from .db import add_track

# Search different styles and languages automatically. iTunes returns only
# tracks for which a short preview is currently available.
SEARCH_TERMS = [
    "global pop hits", "русские популярные песни", "Russian pop hits",
    "K-pop hits", "rock classics", "hip hop hits",
    "dance hits", "90s hits", "2000s pop", "indie pop",
    "Latin hits", "soundtrack hits"
]

async def import_itunes_tracks():
    timeout = aiohttp.ClientTimeout(total=25)
    added = 0
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for term in SEARCH_TERMS:
            params = {"term": term, "media": "music", "entity": "song", "limit": 50}
            try:
                async with session.get("https://itunes.apple.com/search", params=params) as response:
                    response.raise_for_status()
                    data = await response.json()
                for item in data.get("results", []):
                    preview = item.get("previewUrl")
                    title = item.get("trackName")
                    artist = item.get("artistName")
                    if preview and title and artist:
                        inserted = await add_track(title, artist, preview_url=preview)
                        added += int(bool(inserted))
            except Exception as exc:
                # One failed search should not prevent the remaining genres loading.
                print(f"iTunes catalogue search failed for {term!r}: {exc}")
    return added
