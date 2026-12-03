import asyncio, hashlib
from pathlib import Path
import aiohttp

async def clip_file(url, seconds):
    folder = Path("data/clips")
    folder.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1((url + str(seconds)).encode()).hexdigest()
    output = folder / (key + ".mp3")
    if output.exists(): return str(output)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40)) as session:
        async with session.get(url) as response:
            response.raise_for_status()
            raw_data = await response.read()
    raw = folder / (key + ".m4a")
    raw.write_bytes(raw_data)
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-t", str(seconds),
        "-vn", "-acodec", "libmp3lame", "-b:a", "96k", str(output),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    _, err = await proc.communicate()
    raw.unlink(missing_ok=True)
    if proc.returncode:
        raise RuntimeError(err.decode(errors="ignore")[-300:])
    return str(output)
