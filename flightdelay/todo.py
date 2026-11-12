"""“待完成”函数的统一写法。维护：ZC。

骨架里还没实现的函数调用 pending(...)。流水线用 attempt(...) 调用它们：没实现就打印一行提示并跳过，
所以骨架始终能跑通；实现之后，对应的产出和验收测试自动生效，不需要再改别处。
"""

from __future__ import annotations


def pending(owner: str, task: str):
    """在尚未实现的函数体里调用。"""
    raise NotImplementedError(f"待完成（{owner}）：{task}")


_reported: set[str] = set()


def report(error: NotImplementedError) -> None:
    """打印一条“待完成”提示；同一条在一次运行中只打印一次。"""
    if str(error) not in _reported:
        _reported.add(str(error))
        print(f"  - {error}")


def attempt(function, *args, **kwargs):
    """调用 function；它还没实现时打印提示并返回 None。"""
    try:
        return function(*args, **kwargs)
    except NotImplementedError as error:
        report(error)
        return None
