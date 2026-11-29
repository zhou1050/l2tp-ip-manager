"""Run the legacy interpreter regression with Python 3.6 or newer."""
from pathlib import Path
import re
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
source = (root / 'sh.sh').read_text(encoding='utf-8')
for marker in ('PYPLAN', 'PYSESSION', 'PYSTOP', 'PYACCOUNTS'):
    body = re.search(r"<<'" + marker + r"'\n(.*?)\n" + marker, source, re.S).group(1)
    compile(body, marker, 'exec')

from test_egress import PlannerTests

result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PlannerTests))
sys.exit(not result.wasSuccessful())
