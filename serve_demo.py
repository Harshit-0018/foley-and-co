"""Local listening room with byte range support for audio seeking."""
from pathlib import Path
from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles
import uvicorn

if __name__=='__main__':
    site=StaticFiles(directory=Path(__file__).parent/'demo',html=True)
    uvicorn.run(Starlette(routes=[Mount("/",app=site)]),host='127.0.0.1',port=8989)
