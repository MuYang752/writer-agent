"""Streamlit 写作界面。"""

from dataclasses import replace
from time import perf_counter

import streamlit as st

from agents import AgentConfig, AgentError, build_agent, load_dotenv
from writer.workflow import (
    DEMO_BRIEF, DEMO_DRAFT, PLATFORMS, SYSTEM_PROMPT, TONES, Brief,
    body_size, generate, review, to_markdown,
)

st.set_page_config(page_title="智能写作助手", layout="centered")
st.title("智能写作助手")
st.caption("自媒体内容工厂 · 从简报到可编辑稿件")
load_dotenv()

MODES = {
    "MS-Agent · 在线生成": "ms_agent",
    "兼容接口 · 在线备用": "openai_compat",
    "离线 · 固定演示样例": "offline",
}
EDIT_FIELDS = ("draft_title", "draft_summary", "draft_body", "draft_tags")
mode = st.radio("生成方式", list(MODES))
backend = MODES[mode]

if st.button("填入校园旧书交换示例"):
    for key in ("topic", "audience", "platform", "tone", "facts"):
        st.session_state[key] = getattr(DEMO_BRIEF, key)

with st.form("brief"):
    st.subheader("写作简报")
    topic = st.text_input("选题", max_chars=100, key="topic")
    audience = st.text_input("目标读者", max_chars=80, key="audience")
    first, second = st.columns(2)
    platform = first.selectbox("发布平台", PLATFORMS, key="platform")
    tone = second.selectbox("语气", TONES, key="tone")
    facts = st.text_area("事实素材", max_chars=2400, key="facts",
                         placeholder="可填写时间、地点、参与方式等已确认信息。")
    label = "载入固定示例" if backend == "offline" else "生成稿件"
    submitted = st.form_submit_button(label, type="primary")

if backend == "offline":
    st.caption("离线模式始终载入旧书交换示例，适用于演示编辑、自检和导出。")

if submitted:
    started = perf_counter()
    try:
        if backend == "offline":
            brief, draft = DEMO_BRIEF, DEMO_DRAFT
        else:
            brief = Brief(topic, audience, platform, tone, facts)
            agent = build_agent(backend, AgentConfig(system_prompt=SYSTEM_PROMPT))
            with st.spinner("正在生成稿件…"):
                draft = generate(brief, agent.chat)
        st.session_state.result = (brief, draft, mode, perf_counter() - started)
        for field in EDIT_FIELDS:
            st.session_state.pop(field, None)
    except (AgentError, ValueError) as exc:
        st.error(str(exc))
        if "result" in st.session_state:
            st.caption("下方仍显示上次成功的稿件。")

if "result" in st.session_state:
    brief, draft, source, elapsed = st.session_state.result
    st.divider()
    st.subheader("编辑稿件")
    st.caption(f"{brief.topic} · {brief.platform} · {source} · {elapsed:.2f} 秒")
    title = st.text_input("标题", draft.title, max_chars=100, key="draft_title")
    summary = st.text_area("摘要", draft.summary, max_chars=360, key="draft_summary")
    body = st.text_area("正文", draft.body, height=245, max_chars=4000, key="draft_body")
    tags_text = st.text_input("标签（用逗号分隔）", "，".join(draft.tags),
                              max_chars=164, key="draft_tags")
    tags = tuple(dict.fromkeys(item.strip() for item in tags_text.replace("，", ",").split(",")
                               if item.strip()))
    edited = replace(draft, title=title.strip(), summary=summary.strip(),
                     body=body.strip(), tags=tags)
    st.caption(f"正文字符数（不含空格） {body_size(edited.body)}")
    st.subheader("发布前自检")
    notes = review(brief, edited)
    for note in notes:
        st.text(note)
    if not notes:
        st.caption("请人工核对稿件中的具体事实。")
    if len(tags) > 5 or any(len(tag) > 32 for tag in tags):
        st.info("导出支持最多 5 个标签，每项最多 32 字符。")
    elif title.strip() and body.strip():
        markdown = to_markdown(brief, edited, source)
        st.download_button("下载 Markdown", markdown, "writing-draft.md",
                           mime="text/markdown; charset=utf-8")
    else:
        st.info("填写标题和正文后可下载。")
