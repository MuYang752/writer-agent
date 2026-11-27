# 智能写作助手（自媒体内容工厂）

课程期末大作业 · 推荐选题 1 · 四人小组

## 一、项目简介

面向校园社团宣传和个人内容创作者，系统把选题、读者、平台、语气和事实素材转成一份可编辑的中文稿。输入一份简报后可以生成标题、摘要、正文、标签与待核实事项，用户修订后下载 Markdown。

## 二、功能列表

### 必做功能

- 支持微信公众号、小红书、短视频口播三种稿件结构。
- 默认由 MS-Agent 的 LLMAgent 调用百炼 Qwen，返回结构化稿件。
- 编辑标题、摘要、正文和标签，查看篇幅及数字核对提示，下载当前编辑稿。

### 可选 / 加分功能

- 双在线后端共用一套写作层，兼容接口便于定位框架问题。
- 无密钥时可以在离线模式演示固定样例的编辑、审查与导出。

## 三、技术栈

Python 3.11、Streamlit、MS-Agent 1.3.0、DashScope OpenAI 兼容接口、OmegaConf、pytest、Git。项目从课程双后端骨架出发，保留统一接口和骨架工具层，补齐 MS-Agent 配置与写作流程。

## 四、环境准备与运行

### 4.1 环境要求

Windows 实测环境为 Python 3.11.9。安装 Python 时建议勾选启动器。macOS/Linux 可用 Python 3.11 手动启动。首次下载依赖需要网络，在线生成需能访问百炼且具有对应地域及模型权限。

### 4.2 安装

解压 ZIP，进入包含本 README 的 `writer-agent` 目录。Windows 可以双击 `start.cmd` 创建虚拟环境、安装依赖并启动。手动安装执行以下命令。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

macOS/Linux 执行 `python3.11 -m venv .venv`，再执行 `.venv/bin/python -m pip install -r requirements.txt`。

### 4.3 配置

首次在线使用时，复制 `.env.example` 为 `.env`，将自己的百炼密钥写在本地。Windows 用 `Copy-Item .env.example .env`，macOS/Linux 用 `cp .env.example .env`。已有配置可以直接复用。

| 环境变量 | 用途 |
|---|---|
| `DASHSCOPE_API_KEY` | 有模型调用权限的百炼 API Key |
| `MODEL_NAME` | 模型 ID，默认 `qwen-plus` |
| `DASHSCOPE_BASE_URL` | 服务端点，默认中国内地兼容地址。应与密钥所在地域一致 |
| `TEMPERATURE` | 生成温度，默认 `0.3` |

系统环境变量优先。另有课程骨架的 `MAX_TOOL_ROUNDS` 仅供兼容后端的通用工具接口使用，写作页面不调用该接口。

### 4.4 运行

双击 `start.cmd` 或在装好依赖后执行下列命令。macOS/Linux 将 Python 路径换成 `.venv/bin/python`。

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

浏览器地址通常为 `http://localhost:8501`。终端按 Ctrl+C 退出。现场可在装好依赖后使用手动启动方式。
Windows 的 MS-Agent 导入兼容处理已写入共用后端，网页和命令行会自动使用。

### 4.5 验证是否跑通

- **离线页面**：选择“离线 · 固定演示样例” → “载入固定示例” → 修改正文 → 下载 Markdown 并核对修改。
- **在线页面**：选择“MS-Agent · 在线生成” → “填入校园旧书交换示例” → “生成稿件” → 核对编辑区、事实清单和下载结果。
- **终端检查**：Windows 在项目目录运行 `.\.venv\Scripts\python.exe -X utf8 smoke.py --live`。macOS/Linux 将解释器换为 `.venv/bin/python`。去掉 `--live` 可运行离线验证。
- **验收记录**：Windows PowerShell 真实生成耗时 **9348.67 ms**。另一次用 `start.cmd` 启动的网页实测耗时 **10.50 秒**，已确认下载的 Markdown 保留修改后的标题。截图、导出文件和解压后测试结果见 [验收记录](docs/07_验收记录.docx)。

## 五、目录结构

| 路径 | 内容 |
|---|---|
| `app.py` | Streamlit 写作、编辑、自检与下载 |
| `agents/` | 课程骨架接口、MS-Agent 适配及 YAML 配置 |
| `writer/workflow.py` | 简报、输出校验、数字核对、篇幅与导出 |
| `tools/` | 课程工具注册表和基础工具，篇幅统计复用其中的文本工具 |
| `tests/` | 工具、写作工作流和后端契约测试 |
| `docs/` | 立项、架构、AI 披露、演示、自检、验收及离线样例的 Word 文档 |
| `smoke.py`、`start.cmd` | 命令行最小验证与 Windows 启动入口 |
| `.env.example`、`requirements.txt` | 配置模板与依赖 |

## 六、使用指南

### 6.1 怎么用

1. 选择生成方式。在线写作填写简报，或用示例按钮带入数据。
2. 点击“生成稿件”，或在离线模式下点击“载入固定示例”。
3. 编辑稿件，逐项核对自检提示，再下载 Markdown。

### 6.2 输入输出示例

选题“校园旧书交换活动”，目标读者“想给旧书找新读者的同学”，平台“微信公众号”，语气“轻松亲切”，素材“周五 16:00—18:00 / 图书馆一楼大厅 / 带一本旧书到场 / 阅读社”。可以得到标题、正文、标签和“周五对应的具体日期需确认”等待核实项。完整实跑输出见 [离线样例](docs/附录_离线验证输出.docx)。

### 6.3 已知限制

数字核对按原文中的阿拉伯数字写法匹配，不能识别全部同义表达，也无法判断事实真伪。在线稿件质量受输入素材完整度和模型影响。仅支持 Markdown 下载，无自动发布、多用户持久化或联网检索。

## 七、二次开发指南

### 7.1 怎么加一个新功能

新增平台时一起更新 `PLATFORMS` 和 `PLATFORM_GUIDE`，补充 `build_prompt` 的测试。新增编辑质检规则时在 `review` 增加局部规则，并补充正反例。

### 7.2 关键配置项

模型和地域在 `.env` 配置。MS-Agent 的最大对话轮数和输出 token 上限在 `agents/writing.yaml`。角色约束与 JSON 字段在 `writer/workflow.py`。

### 7.3 依赖说明

Streamlit 负责表单和下载，MS-Agent 执行在线生成，OmegaConf 提供框架配置，OpenAI SDK 承载兼容端点请求，pytest 统一收集测试。

## 八、测试

安装依赖后在 Windows 执行 `.\.venv\Scripts\python.exe -m pytest -q`。macOS/Linux 使用 `.venv/bin/python` 执行同样命令。页面自动化以固定模型应答检查生成、编辑和导出，真实百炼验证使用 `smoke.py --live` 或页面的默认在线模式。

## 九、AI 协作披露（摘要）

组方确定选题和组员，课程提供骨架，Codex 生成本轮的代码与文档改动。Git 提交用 `AI:` 标注。成员分工是认领方案，人工改动和签名须由本人确认。见 [AI 协作披露](docs/04_AI协作披露.docx)。

## 十、参考与致谢

- [MS-Agent 1.3.0](https://github.com/modelscope/ms-agent/tree/v1.3.0)
- [阿里云百炼模型价格](https://help.aliyun.com/zh/model-studio/model-pricing)
- [Streamlit 文档](https://docs.streamlit.io/)
- 课程《大模型应用开发》版型与双后端项目骨架 v5.0。
