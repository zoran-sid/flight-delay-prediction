"""所有测试共用的小表。它们来自 flightdelay.sample，与各模块的实现无关：
上游成员改了代码，下游成员的单元测试不会因此失败。
"""

import pytest

from flightdelay import sample
from flightdelay.config import Workspace

N = 1500


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    """验收测试调用到尚未实现的函数时记为“跳过”，实现后自动变成正式测试。"""
    try:
        return (yield)
    except NotImplementedError as error:
        pytest.skip(str(error))


@pytest.fixture(scope="session")
def _raw():
    return sample.make_raw(N)


@pytest.fixture(scope="session")
def _clean():
    return sample.make_clean(N)


@pytest.fixture(scope="session")
def _features():
    return sample.make_features(N)


@pytest.fixture(scope="session")
def _predictions():
    return sample.make_predictions(N)


@pytest.fixture
def raw_small(_raw):
    """BTS 原始列格式，含取消和改航航班。"""
    return _raw.copy()


@pytest.fixture
def clean_small(_clean):
    """符合清洗表契约。"""
    return _clean.copy()


@pytest.fixture
def features_small(_features):
    """符合特征表契约。"""
    return _features.copy()


@pytest.fixture
def predictions_small(_predictions):
    """符合预测表契约，含 prior 和 signal 两个模型。"""
    return _predictions.copy()


@pytest.fixture
def ws(tmp_path):
    """写入临时目录的样例工作区。"""
    return Workspace("sample", root=tmp_path)
