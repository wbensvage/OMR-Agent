"""Fetch a pinned official PyPI wheel in verified HTTP ranges (full response stalls here)."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import ssl
import urllib.request

import certifi


def main(package='opencv-python-headless',version='4.13.0.92',suffix='cp37-abi3-win_amd64.whl'):
    context=ssl.create_default_context(cafile=certifi.where())
    with urllib.request.urlopen(f'https://pypi.org/pypi/{package}/{version}/json',context=context,timeout=30) as response:
        metadata=json.load(response)
    asset=next(a for a in metadata['urls'] if a['filename'].endswith(suffix))
    size=asset['size']; step=256*1024
    ranges=[(n,min(size-1,n+step-1)) for n in range(0,size,step)]
    def get(pair):
        start,end=pair
        for attempt in range(3):
            try:
                request=urllib.request.Request(asset['url'],headers={'Range':f'bytes={start}-{end}'})
                with urllib.request.urlopen(request,context=context,timeout=20) as response:
                    if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {start}-{end}/{size}':
                        raise ValueError('Unexpected range response')
                    data=response.read()
                if len(data)!=end-start+1:
                    raise ValueError('Truncated range')
                return data
            except Exception:
                if attempt==2: raise
    root=Path('.envs/range_wheels'); root.mkdir(exist_ok=True)
    dest=root/asset['filename']
    with dest.open('wb') as output,concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for i,data in enumerate(pool.map(get,ranges)):
            output.write(data)
            if (i+1)%20==0: print(output.tell(),size,flush=True)
    with dest.open('rb') as source: digest=hashlib.file_digest(source,'sha256').hexdigest()
    assert digest==asset['digests']['sha256'] and dest.stat().st_size==size
    (root/f'{package}_SHA256.json').write_text(json.dumps({'url':asset['url'],'sha256':digest,'file':str(dest)}),encoding='utf8')
    print(dest,flush=True)


if __name__=='__main__':
    import sys
    main(*sys.argv[1:])
