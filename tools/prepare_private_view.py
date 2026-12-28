"""Offline v17 Worker build and separate in-memory range index for a verified ZIP."""
import base64
import gzip
import hashlib
import json
import mimetypes
from pathlib import Path
from zipfile import ZIP_STORED

AREA = 'assets/cardradar-photo-osaka-nihonbashi.js'
BASE = '587d8f90ce9a3092ec2049a6ed5c928287b485020a91a57a4ae28c520b39a750'


def check(ok):
    if not ok:
        raise ValueError('private view unavailable')


def build(root):
    """Never pass overlay files to the source builder. Reject even one changed byte."""
    files = {}
    h = hashlib.sha256()
    for p in sorted(root.rglob('*')):
        check(not p.is_symlink())
        if p.is_file():
            key = p.relative_to(root).as_posix()
            files[key] = p.read_bytes()
            h.update(key.encode()+b'\0'+hashlib.sha256(files[key]).digest())
    check(h.hexdigest() == BASE)
    source = b'\n'.join(b for k,b in files.items() if k.endswith(('.js','.html','.css','.json')))
    bundle = {}
    for key, content in files.items():
        if key.endswith('.png') and Path(key).name.encode() not in source:
            continue
        if key.endswith(('.html','manual-posts-integration.js')):
            content = content.replace(b'?v=174d8fd6f130d30b6324', b'?v=private-view-1')
        mime = mimetypes.guess_type(key)[0] or 'application/octet-stream'
        bundle[key] = [mime,base64.b64encode(gzip.compress(content,mtime=0)).decode()]
    template = Path(__file__).with_name('private_view.mjs').read_text()
    return template.replace('/*V17*/{}',json.dumps(bundle, separators=(',',':')),1)


def ranges(archive, verified):
    """Use only after verify_private_overlay.verify. Return metadata to server secret, never log."""
    size = archive.fp.seek(0,2)
    check(0 < size <= 110*1024**2)

    def span(key):
        info = archive.getinfo('overlay/'+key)
        check(info.compress_type == ZIP_STORED and not info.flag_bits)
        with archive.open(info) as entry:
            offset = archive.fp.tell()
            body = entry.read()
        check(body == (verified/key).read_bytes())
        archive.fp.seek(offset)
        check(archive.fp.read(len(body)) == body)
        digest = hashlib.sha256(body)
        if key.endswith('.jpg'):
            check(key == 'assets/selected_'+digest.hexdigest()+'.jpg' and len(body)<=8*1024**2)
        return [offset,len(body),base64.b64encode(digest.digest()).decode()]

    photos = [span('assets/'+p.name) for p in sorted((verified/'assets').glob('selected_*.jpg'))]
    check(len(photos)==12 and sum(i[1] for i in photos)<=96*1024**2)
    pilot = (verified/'assets/cardradar-photo-pilot.js').read_text()
    check('selected_' not in pilot.split('// Join only complete, adjacent 2x2 rectangles.')[0])
    return dict(size=size,area=span(AREA),images=photos,
                details=[span('stores/'+s+'.html') for s in ('kuro','gotcha','amtaf')])
