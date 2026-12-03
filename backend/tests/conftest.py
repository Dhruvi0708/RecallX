import pytest


@pytest.fixture(autouse=True)
def stop_local_watchers_after_test():
    yield
    from recallx_api.main import watcher

    watcher.stop()
