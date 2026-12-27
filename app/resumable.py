"""HTTP range transfers for LinkDesk desktop jobs with stable validators."""
import re
import aiofiles
from aiohttp import ClientError, ClientResponseError
from core import transfer
from core.exception import SizeLimitException, ZeroSizeException
from recovery import digest, read, store
from time import monotonic


async def blocks(stream):
    # Publish the initial prefix immediately for progress and restart. Combine
    # small socket reads afterwards to reduce thread switches on fast links.
    pending = bytearray()
    received = 0
    last = monotonic()
    async for block in stream.iter_chunked(512*1024):
        received += len(block)
        if not pending and (received <= 128*1024 or len(block) >= 256*1024):
            yield block
            last = monotonic()
            continue
        pending.extend(block)
        if len(pending) >= 512*1024 or monotonic()-last >= .12:
            yield pending
            pending = bytearray()
            last = monotonic()
    if pending:
        yield pending


async def fetch(client, url, headers, destination, chunk, limit):
    info = chunk.with_suffix('.meta')
    offset = 0
    try:
        saved = read(info)
        length = chunk.stat().st_size
        if 0 < length < saved['total'] <= limit:
            offset = length
    except (OSError, ValueError, KeyError, TypeError):
        pass
    base = {k:v for k,v in headers.items() if k.lower() != 'accept-encoding'}
    base['Accept-Encoding'] = 'identity'
    for _ in range(2):
        request = base.copy()
        if offset:
            request.update({'Range': f'bytes={offset}-', 'If-Range': saved['etag']})
        async with client.get(url, headers=request, allow_redirects=True) as response:
            identity = response.headers.get('Content-Encoding', 'identity').lower() == 'identity'
            etag = response.headers.get('ETag', '')
            endpoint = digest(str(response.url))
            total = response.content_length if identity else None
            if offset and response.status in (206, 412, 416):
                total = saved['total']
                expected = f'bytes {offset}-{total-1}/{total}'
                if not (response.status == 206 and identity and etag == saved['etag']
                        and endpoint == saved['endpoint']
                        and response.headers.get('Content-Range') == expected
                        and response.content_length in (None, total-offset)):
                    offset = 0
                    info.unlink(missing_ok=True)
                    chunk.unlink(missing_ok=True)
                    continue
            else:
                try:
                    response.raise_for_status()
                except ClientResponseError as exc:
                    if exc.status in (401,403,412,429):
                        raise ValueError(f'站点限制访问 ({exc.status})，请检查登录状态或稍后重试。') from None
                    raise
                if response.status != 200 or 'Content-Range' in response.headers:
                    raise ClientError('Unexpected partial response')
                offset = 0
                info.unlink(missing_ok=True)
                chunk.unlink(missing_ok=True)
            if total == 0:
                raise ZeroSizeException
            if total and total > limit:
                raise SizeLimitException
            stable = total and re.fullmatch(r'"[^"\r\n]+"', etag)
            if stable and not offset:
                try:
                    store(info, dict(etag=etag, endpoint=endpoint, total=total))
                except OSError:
                    stable = False
            target = chunk if stable else destination
            count = offset
            transfer.report(count, total, '续传' if offset else '下载')
            async with aiofiles.open(target, 'ab' if offset else 'wb', buffering=0) as output:
                async for block in blocks(response.content):
                    count += len(block)
                    if count > limit:
                        raise SizeLimitException
                    if total and count > total:
                        raise ClientError('Invalid response size')
                    if await output.write(block) != len(block):
                        raise OSError("Incomplete local write")
                    transfer.report(count, total, '续传' if offset else '下载')
            if target.stat().st_size != count or (total and count != total):
                raise ClientError('Incomplete transfer')
            if stable:
                chunk.replace(destination)
                info.unlink(missing_ok=True)
            return response.headers.get('Content-Type')
    raise ClientError('Invalid HTTP range')
