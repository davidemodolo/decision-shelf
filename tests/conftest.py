"""Tests never touch your data folder or the downloaded game catalogue."""

import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="collection-tests-")
os.environ["COLLECTION_DATA"] = _tmp
os.environ["COLLECTION_DB"] = os.path.join(_tmp, "collection.db")
os.environ["COLLECTION_CATALOG"] = os.path.join(_tmp, "no-catalog.db")
