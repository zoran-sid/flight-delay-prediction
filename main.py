"""命令行入口。

    python main.py all --sample     用合成样例跑通全流程
    python main.py all              真实数据（仓库里的 data/flights.parquet）全流程
    python main.py <阶段>           只跑一个阶段：clean / eda / features / tune / train / evaluate / explain / leadcurve / audit / ablation
    python main.py check            用契约校验已有的中间产物
    python main.py dataset          从 BTS 重新下载并生成 data/flights.parquet（平时不需要）
"""

from __future__ import annotations

import argparse
import sys

from flightdelay.config import Workspace
from flightdelay.data.dataset import build_dataset
from flightdelay.pipeline import STAGES, check, run_all, run_stage
from flightdelay.schema import ContractError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="航班延误预测流水线")
    parser.add_argument("command", choices=["dataset", "all", "check", *STAGES])
    parser.add_argument("--sample", action="store_true", help="使用合成样例，产物写入 artifacts/sample/")
    args = parser.parse_args(argv)
    ws = Workspace("sample" if args.sample else "real")

    try:
        if args.command == "dataset":
            path = build_dataset(Workspace("real"))
            print(f"dataset: {path}（{path.stat().st_size / 1e6:.1f} MB）")
        elif args.command == "all":
            run_all(ws)
        elif args.command == "check":
            print("\n".join(check(ws)))
        else:
            run_stage(args.command, ws)
    except (ContractError, FileNotFoundError, NotImplementedError) as error:
        print(f"错误：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
