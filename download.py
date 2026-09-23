"""Download UCI archive and read only explicitly named members, without extractall."""
from pathlib import Path
import hashlib
import io
import json
import urllib.request
import zipfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
URL = 'https://archive.ics.uci.edu/static/public/275/bike%2Bsharing%2Bdataset.zip'

def main():
    raw = ROOT / 'data/raw'
    manifest = ROOT / 'data/source.json'
    if manifest.exists():
        info = json.loads(manifest.read_text(encoding='utf-8'))
        for name, digest in info['files'].items():
            if hashlib.sha256((raw / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f'Raw input differs: {name}')
        print('Existing raw input verified; no download or overwrite')
        return
    if raw.exists() and any(raw.iterdir()):
        raise ValueError('Unmanifested raw inputs exist; refusing overwrite')
    with urllib.request.urlopen(URL, timeout=45) as response:
        body = response.read(5_000_001)
    if len(body) > 5_000_000:
        raise ValueError('Unexpected archive size')
    raw.mkdir(parents=True, exist_ok=True)
    hashes = {}
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        for name in ['hour.csv', 'day.csv', 'Readme.txt']:
            if archive.getinfo(name).file_size > 5_000_000:
                raise ValueError('Unexpected member size')
            data = archive.read(name)
            (raw / name).write_bytes(data)
            hashes[name] = hashlib.sha256(data).hexdigest()
    manifest.write_text(json.dumps(dict(url=URL, archive_sha256=hashlib.sha256(body).hexdigest(),
        retrieved_utc=datetime.now(timezone.utc).isoformat(), files=hashes,
        author='Hadi Fanaee-T (2013)', doi='10.24432/C5W894', license='CC BY 4.0',
        source_page='https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset'),
        ensure_ascii=False, indent=2), encoding='utf-8')
    print('Downloaded official UCI archive; preserved three source files')

if __name__ == '__main__':
    main()
