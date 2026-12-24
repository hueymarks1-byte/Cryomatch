"""Fetch licensed Wikimedia reference images during deployment; never in a visitor's browser."""
from urllib.request import Request, urlopen
from pathlib import Path
MEDIA=Path(__file__).resolve().parent/"media"
MEDIA.mkdir(exist_ok=True)
SOURCES={"industrial.jpg":"https://thumb.wikimedia.org/wikipedia/commons/thumb/c/c6/%C4%8Ci%C5%A1%C4%87enje_instalacija_suhim_ledom.jpg/960px-%C4%8Ci%C5%A1%C4%87enje_instalacija_suhim_ledom.jpg","mold.jpg":"https://upload.wikimedia.org/wikipedia/commons/d/df/Rubbermold.jpg","bakery.jpg":"https://upload.wikimedia.org/wikipedia/commons/a/ad/Bakerycleaning.jpg"}
for name,url in SOURCES.items():
    try:
        request=Request(url,headers={"User-Agent":"CryoMatchDemo/1.0 (licensed image reference; https://github.com/hueymarks1-byte/Cryomatch)"})
        with urlopen(request,timeout=12) as res:
            data=res.read(2000001)
        if not data.startswith(b"\xff\xd8") or not data.endswith(b"\xff\xd9") or len(data)>2000000:
            raise ValueError("Unexpected image format or size")
        (MEDIA/name).write_bytes(data)
        print("Photo ready:",name,len(data),flush=True)
    except Exception as exc:
        print("Photo unavailable:",name,type(exc).__name__,flush=True)
