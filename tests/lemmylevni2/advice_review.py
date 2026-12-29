"""The advice extensions must reverse byte-for-byte and reject an extra byte."""
import runpy
from pathlib import Path

here = Path(__file__).resolve().parent
review = runpy.run_path(str(here/'timing_review217.py'))
for name, patch in review['REVIEW_TRIAL223'].items():
    data = (here.parents[1]/name).read_bytes().replace(b'\r\n', b'\n')
    assert review['oid'](review['undo'](name,data,patch)) == patch[0]
    assert review['oid'](review['reverse'](name,data)) == review['REVIEW'][name][0]
    offset = len(data)//2
    changed = data[:offset] + bytes([data[offset] ^ 1]) + data[offset+1:]
    try:
        review['reverse'](name,changed)
    except ValueError as error:
        assert 'Unreviewed' in str(error)
    else:
        raise AssertionError(name)
print('PASS inverse and single-byte rejection',len(review['REVIEW_TRIAL223']))
