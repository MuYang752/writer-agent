"""可重复运行的离线及在线最小验证。"""

import argparse
import sys
from time import perf_counter

from agents import AgentConfig, AgentError, build_agent, load_dotenv
from writer.workflow import DEMO_BRIEF, SYSTEM_PROMPT, generate, offline_smoke, to_markdown


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="使用 MS-Agent 和 DashScope")
    args = parser.parse_args()
    if args.live:
        load_dotenv()
        started = perf_counter()
        try:
            agent = build_agent("ms_agent", AgentConfig(system_prompt=SYSTEM_PROMPT))
            export = to_markdown(DEMO_BRIEF, generate(DEMO_BRIEF, agent.chat), "MS-Agent")
        except (AgentError, ValueError) as exc:
            print(f"在线验证失败：{exc}", file=sys.stderr)
            return 1
        elapsed = perf_counter() - started
    else:
        export, elapsed = offline_smoke()
    print(export)
    mode = "在线" if args.live else "离线"
    print(f"验证通过（{mode}） · {elapsed * 1000:.2f} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
