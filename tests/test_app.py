"""Exercise the Streamlit page with a deterministic model reply."""

import asyncio
import json
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from agents import MsAgentAgent
from writer.workflow import DEMO_DRAFT

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_online_page_edit_and_export():
    reply = json.dumps(asdict(DEMO_DRAFT), ensure_ascii=False)
    # AppTest's script runner only stores and closes its loop for this sync page.
    event_loop = Mock(spec=asyncio.AbstractEventLoop)
    event_loop.is_closed.return_value = False
    test_loop = SimpleNamespace(new_event_loop=Mock(return_value=event_loop))
    with (patch.object(MsAgentAgent, "chat", return_value=reply) as model,
          patch("streamlit.testing.v1.local_script_runner.asyncio", test_loop),
          patch.object(st, "download_button", wraps=st.download_button) as download):
        page = AppTest.from_file(str(APP)).run()
        assert page.radio[0].value == "MS-Agent · 在线生成"
        page.button[0].click().run()
        assert page.text_input(key="topic").value == "校园旧书交换活动"
        page.button[1].click().run()
        assert not page.exception
        assert not page.error
        model.assert_called_once()
        assert "校园旧书交换活动" in model.call_args.args[0]
        assert page.text_input(key="draft_title").value == DEMO_DRAFT.title

        edited = "旧书交换请带一本书到场。预计 300 人这一信息需要核实。"
        page.text_area(key="draft_body").set_value(edited).run()
        assert not page.exception
        assert any("300" in line.value for line in page.text)
        assert page.get("download_button")
        label, content, filename = download.call_args.args
        assert label == "下载 Markdown"
        assert filename == "writing-draft.md"
        assert edited in content
        assert "MS-Agent · 在线生成" in content
        model.assert_called_once()
