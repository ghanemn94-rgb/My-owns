import os

import pytest

from padel import config

os.environ["PADEL_FILM_VOICE"] = "0"       # الاختبارات ما تنزّل نموذج الصوت. اختبار الصوت يستخدم صوت وهمي


@pytest.fixture(autouse=True)
def _tmp_data(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
