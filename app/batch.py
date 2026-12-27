"""One foreground queue per desktop window. Poll by event offset."""
import asyncio
import time
import uuid
import engine
from core.transfer import current


class Batch:
    def __init__(self, service, kind, payload):
        self.service = service
        self.kind = kind
        self.restore = []
        if kind == 'restore':
            self.restore = [service.recovery.records[k] for k in payload]
            self.items = list(dict.fromkeys(row['url'] for row in self.restore))
        else:
            self.items = payload if kind == 'download' else engine.links(payload[:60000])
        if not self.items:
            raise ValueError('请粘贴完整链接或 BV 号。')
        if kind != 'download' and len(self.items) > 20:
            raise ValueError('一次最多解析 20 个链接，请分批粘贴。')
        self.id = uuid.uuid4().hex
        self.events = []
        self.progress = {}
        self.stopping = False
        self.error = ''
        self.waiting = False
        self.resume = asyncio.Event()
        self.resume.set()
        self.skipped = set()
        self.index = -1
        self.child = None
        self.task = asyncio.create_task(self.run())

    def snapshot(self, offset):
        return dict(events=self.events[offset:], total=len(self.items), done=self.task.done(),
                    paused=not self.resume.is_set(), progress=self.progress, stopping=self.stopping, error=self.error)

    def control(self, action, index=None):
        if self.stopping or self.task.done():
            return False
        if action == 'pause':
            self.resume.clear()
        elif action == 'resume':
            self.resume.set()
        elif action == 'skip' and self.index < index < len(self.items):
            self.skipped.add(index)
            if all(i in self.skipped for i in range(self.index+1,len(self.items))):
                self.resume.set()
        else:
            return False
        return True

    def cancel(self):
        if not self.stopping and not self.task.done():
            self.stopping = True
            self.resume.set()
            if self.waiting:
                self.task.cancel()
            elif self.child:
                self.child.cancel()

    def __call__(self, done, total, stage):
        elapsed = max(.01, time.monotonic() - self.started)
        if stage == '续传' and self.progress.get('stage') != stage:
            self.base = done
        if stage != '续传':
            self.base = 0
        self.progress = dict(index=self.index, transferred=done or 0, total=total or 0,
                             stage=stage, speed=int(max(0,(done or 0)-self.base)/elapsed))

    async def run(self):
        s = self.service
        a = s.accounts
        try:
            self.waiting = True
            async with a.gate:
                self.waiting = False
                if self.stopping:
                    return
                if a.task and not a.task.done():
                    raise ValueError('请先完成或取消扫码。')
                if self.kind == 'download':
                    keys = s.recovery.enqueue(s,self.items)
                    for i, pair in enumerate(self.items):
                        self.key = keys[i]
                        await self.resume.wait()
                        if self.stopping:
                            break
                        if i in self.skipped:
                            s.recovery.forget(self.key)
                            self.events.append([i,dict(skipped=True)])
                            continue
                        self.index, self.started = i, time.monotonic()
                        self(0, None, '准备')
                        token = current.set(self)
                        try:
                            self.child = asyncio.create_task(s.save(*pair))
                            row = await self.child
                            s.recovery.forget(self.key)
                        except Exception as exc:
                            row = dict(error=engine.describe(exc))
                        finally:
                            current.reset(token)
                        self.events.append([i, row])
                        self.progress = {}
                else:
                    def emit(i, row):
                        if self.restore and 'items' in row:
                            for item in row['items']:
                                item['restore'] = any(
                                    r['url']==row['url'] and r['index']==item['id']
                                    and r['kind']==item['kind'] and r['platform']==row['platform']
                                    for r in self.restore)
                        self.events.append([i, row])
                    self.child = asyncio.create_task(s.parse_batch(
                        self.items, self.kind in ('parse','restore'), emit))
                    await self.child
        except asyncio.CancelledError:
            self.stopping = True
        except Exception as exc:
            self.error = engine.describe(exc)
        finally:
            if self.kind != 'download' and self.stopping:
                seen = {i for i, _ in self.events}
                for i, url in enumerate(self.items):
                    if i not in seen:
                        self.events.append([i, dict(url=url, error='已取消', cancelled=True)])
            self.progress = {}
