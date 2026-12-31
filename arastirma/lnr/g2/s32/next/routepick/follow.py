"""Apply the same twelve development captures to the last two training series."""
from . import routes
import gzip,sys
from pathlib import Path

def compare():
    old=routes.NAMES
    try:
        routes.NAMES=('r17','r32','r37','r38','r39','r40','r41')
        return dict(routes.run(),follow=routes.sha(__file__))
    finally:
        routes.NAMES=old

if __name__=='__main__':
    with Path(sys.argv[1]).open('xb') as f:
        f.write(gzip.compress(routes.encode(compare()),mtime=0))
