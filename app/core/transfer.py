"""LinkDesk 1.2: per-task transfer reporting, including yt-dlp worker threads."""
import asyncio
from contextvars import ContextVar
from threading import Event

_abort = ContextVar("abort", default=None)
current = ContextVar("transfer", default=None)


def report(done, total=None, stage="下载"):
    callback = current.get()
    if callback:
        callback(done, total, stage)


def ydl_progress(data):
    from yt_dlp.utils import DownloadCancelled
    callback = current.get()
    abort = _abort.get()
    if (abort and abort.is_set()) or (callback and callback.stopping):
        raise DownloadCancelled("Cancelled")
    report(data.get("downloaded_bytes", 0),
           data.get("total_bytes") or data.get("total_bytes_estimate"),
           "处理" if data.get("status") == "finished" else "下载")


async def worker(function, *args):
    # Keep the account gate until blocking code exits and releases its files.
    abort = Event()
    token = _abort.set(abort)
    try:
        task = asyncio.create_task(asyncio.to_thread(function, *args))
    finally:
        _abort.reset(token)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        abort.set()
        await asyncio.gather(task, return_exceptions=True)
        raise
