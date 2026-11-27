"""无需模型账号的业务和后端契约测试。"""

import json
import sys
import unittest
from dataclasses import asdict, replace
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from agents import AgentConfig, AgentError, build_agent
from writer.workflow import (
    DEMO_BRIEF, DEMO_DRAFT, body_size, build_prompt, generate, parse_draft,
    review, to_markdown,
)


class WorkflowTests(unittest.TestCase):
    def test_brief_validation(self):
        with self.assertRaises(ValueError):
            replace(DEMO_BRIEF, topic="  ")
        with self.assertRaises(ValueError):
            replace(DEMO_BRIEF, facts="文" * 2401)
        with self.assertRaises(ValueError):
            replace(DEMO_BRIEF, platform="其他")

    def test_platform_prompt_serializes_user_data(self):
        brief = replace(DEMO_BRIEF, platform="短视频口播", facts='"A"\nB')
        prompt = build_prompt(brief)
        self.assertIn("开场钩子", prompt)
        self.assertEqual(json.loads(prompt.splitlines()[-1]), asdict(brief))

    def test_successful_generation_and_fenced_json(self):
        raw = json.dumps(asdict(DEMO_DRAFT), ensure_ascii=False)
        self.assertEqual(generate(DEMO_BRIEF, lambda _: raw), DEMO_DRAFT)
        self.assertEqual(parse_draft("```json\n" + raw + "\n```"), DEMO_DRAFT)

    def test_malformed_drafts_are_rejected(self):
        for raw in ("bad", "null", "[]", "{}", json.dumps({**asdict(DEMO_DRAFT), "tags": "误"})):
            with self.subTest(raw=raw), self.assertRaises(AgentError):
                parse_draft(raw)

    def test_unseen_number_only_is_flagged(self):
        draft = replace(DEMO_DRAFT, body="活动 16:00 开始，预计 300 人。")
        notes = review(DEMO_BRIEF, draft)
        self.assertIn("300", notes[-1])
        self.assertNotIn("16:00", notes[-1])

    def test_without_facts_requires_human_review(self):
        brief = replace(DEMO_BRIEF, facts="")
        draft = replace(DEMO_DRAFT, body="欢迎参加。", verify=())
        self.assertIn("没有提供事实素材", review(brief, draft)[0])

    def test_export_uses_current_edit_and_includes_checks(self):
        edited = replace(DEMO_DRAFT, body="仅发布已确认的信息。")
        output = to_markdown(DEMO_BRIEF, edited, "离线")
        self.assertIn(edited.body, output)
        self.assertIn("发布前自检", output)
        self.assertIn("离线", output)
        self.assertEqual(body_size("旧 书"), 2)
        self.assertEqual(body_size(""), 0)
        with self.assertRaises(ValueError):
            to_markdown(DEMO_BRIEF, replace(edited, title=""), "离线")

    def test_known_sdk_call_contract_and_last_assistant_message(self):
        calls = {}

        class StubClient:
            def with_options(self, **options):
                calls["options"] = options
                return self

            def close(self):
                calls["closed"] = True

        class StubAgent:
            def __init__(self, **kwargs):
                import os

                assert hasattr(os, "environb")
                calls.update(kwargs)
                self.llm = None

            def _prepare_llm(self):
                self.llm = SimpleNamespace(client=StubClient())

            async def run(self, prompt):
                self._prepare_llm()
                calls["prompt"] = prompt
                return [SimpleNamespace(role="user", content=prompt),
                        SimpleNamespace(role="assistant", content="正文"),
                        SimpleNamespace(role="tool", content="工具输出")]

        framework = ModuleType("ms_agent")
        framework.LLMAgent = StubAgent
        config_module = ModuleType("omegaconf")
        config_module.OmegaConf = SimpleNamespace(create=lambda config: config)

        def run_stub(coroutine):
            try:
                coroutine.send(None)
            except StopIteration as done:
                return done.value
            finally:
                coroutine.close()
            raise AssertionError("Test stub unexpectedly awaited I/O")

        with (patch.dict(sys.modules, {"ms_agent": framework, "omegaconf": config_module}),
              patch("asyncio.run", side_effect=run_stub)):
            agent = build_agent("ms_agent", AgentConfig(api_key="unit-test-only"))
            self.assertEqual(agent.chat("简报"), "正文")
        self.assertTrue(calls["closed"])
        self.assertEqual(calls["options"], {"timeout": 15.0, "max_retries": 0})
        self.assertEqual(calls["task"], "subtask")
        self.assertFalse(calls["load_cache"])
        self.assertTrue(calls["config_dir_or_id"].endswith("writing.yaml"))
        self.assertEqual(calls["config"]["llm"]["openai_api_key"], "unit-test-only")

    def test_online_backends_report_missing_key(self):
        for backend in ("ms_agent", "openai_compat"):
            with self.subTest(backend=backend), self.assertRaisesRegex(AgentError, "DASHSCOPE_API_KEY"):
                build_agent(backend, AgentConfig(api_key="")).chat("正文")
