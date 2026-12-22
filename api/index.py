import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent.parent))
os.environ.setdefault("JUEGOS_DB","/tmp/juegos.db")
import app; app.DB=Path("/tmp/juegos.db"); handler=app.H
