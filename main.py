"""命令行入口。

    python main.py all --sample     用合成样例跑通全流程
    python main.py download         下载真实数据到 data/raw/
    python main.py all              真实数据全流程
    python main.py <阶段>           只跑一个阶段：clean / eda / features / tune / train / evaluate / explain
    python main.py check            用契约校验已有的中间产物
"""

from __future__ import annotations

import argparse
import sys

from flightdelay.config import MONTHS, Workspace
from flightdelay.data.download import download_month
from flightdelay.pipeline import STAGES, check, run_all, run_stage
from flightdelay.schema import ContractError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="航班延误预测流水线")
    parser.add_argument("command", choices=["download", "all", "check", *STAGES])
    parser.add_argument("--sample", action="store_true", help="使用合成样例，产物写入 artifacts/sample/")
    parser.add_argument("--month", action="append", help="download 用：月份，如 2025_6；可重复")
    args = parser.parse_args(argv)
    ws = Workspace("sample" if args.sample else "real")

    try:
        if args.command == "download":
            for month in args.month or MONTHS:
                path = download_month(month, ws.raw_dir)
                print(f"download: {path}（{path.stat().st_size / 1e6:.1f} MB）")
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
