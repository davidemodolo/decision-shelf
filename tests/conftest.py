"""Tests never touch your data folder or the downloaded game catalogue."""

import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="collection-tests-")
os.environ["COLLECTION_DATA"] = _tmp
