"""Local, user-bound queue records. Never serialize headers or parser objects."""
import hashlib
import json
import msvcrt
import os
import re
import uuid
from time import time_ns
from accounts import protect


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def store(path, data):
    blob = protect(json.dumps(data, ensure_ascii=False).encode(), 'queue/'+path.stem)
    tmp = path.with_name(uuid.uuid4().hex+'.tmp')
    try:
        with tmp.open('xb') as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def read(path):
    if path.stat().st_size > 1024*1024:
        raise ValueError('恢复记录过大')
    return json.loads(protect(path.read_bytes(), 'queue/'+path.stem, True))


class Recovery:
    def __init__(self, state):
        self.root = state/'recovery-v1'
        self.records = {}
        self.warning = ''
        self.lock = None
        try:
            self.root.mkdir(exist_ok=True)
            self.lock = (self.root/'owner.lock').open('a+b')
            # Lock a byte beyond EOF so diagnostic scans can still read the empty file.
            self.lock.seek(1024*1024)
            msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            self.close()
            self.warning = '恢复目录被占用或不可写，本窗口不保存断点。'
            return
        for path in self.root.glob('*.dpapi'):
            if not re.fullmatch('[0-9a-f]{64}', path.stem):
                continue
            try:
                row = read(path)
                if (not isinstance(row,dict)
                        or not all(isinstance(row.get(k),str) for k in ('url','title','platform','kind'))
                        or not isinstance(row.get('order'),int)
                        or not isinstance(row.get('index'),int)
                        or self.key(row) != path.stem):
                    raise ValueError()
                self.records[path.stem] = row
            except (OSError, ValueError, KeyError, TypeError):
                self.warning = '部分恢复记录不可读，已跳过。'

    def close(self):
        if self.lock:
            self.lock.close()
            self.lock = None

    @staticmethod
    def key(row):
        return digest(json.dumps([row['url'], row['index'], row['kind']]))

    def enqueue(self, engine, items):
        keys = []
        for uid, index in items:
            meta = engine.results[uid][0]
            row = dict(url=meta['url'], title=meta['title'], platform=meta['platform'],
                       index=index, kind=meta['items'][index]['kind'], order=time_ns())
            key = self.key(row)
            keys.append(key)
            if self.lock:
                try:
                    store(self.root/(key+'.dpapi'), row)
                    self.records[key] = row
                except OSError:
                    self.warning = '未能保存部分恢复记录，请检查磁盘空间。'
        return keys

    def forget(self, key):
        if key not in self.records:
            return
        try:
            for path in self.root.glob(key+'-*'):
                if re.fullmatch(key+r'-[0-9a-f]{64}\.(?:chunk|meta)',path.name) and path.is_file():
                    path.unlink(missing_ok=True)
            (self.root/(key+'.dpapi')).unlink(missing_ok=True)
            del self.records[key]
        except OSError:
            self.warning = '部分恢复文件被占用，稍后可再次清除。'

    def summary(self):
        rows = []
        sizes = {}
        for path in self.root.glob('*.chunk') if self.records else ():
            key = path.name.partition('-')[0]
            try:
                sizes[key] = sizes.get(key, 0) + path.stat().st_size
            except OSError:
                continue
        for key, row in sorted(self.records.items(), key=lambda kv:kv[1]['order']):
            size = sizes.get(key, 0)
            rows.append(dict(id=key, title=row['title'], platform=row['platform'],
                             index=row['index'], kind=row['kind'], size=size))
        return dict(rows=rows, warning=self.warning)

    def partial(self, key, url):
        if key not in self.records:
            return None
        return self.root/(key+'-'+digest(url)+'.chunk')
