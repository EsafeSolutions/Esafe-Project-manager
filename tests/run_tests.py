"""Supports normal and Windows embeddable Python without installing dependencies."""
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
if (root / '.tools' / 'vendor').exists():
    sys.path.insert(0, str(root / '.tools' / 'vendor'))
suite = unittest.defaultTestLoader.discover(str(root / "tests"), pattern="test_*.py")
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(not result.wasSuccessful())
