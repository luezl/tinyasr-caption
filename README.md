# 同传字幕 · 日语会议实时中文字幕

基于 [tinyasr](https://github.com/dkaraush/tinyasr) 的**完全离线** Windows 同传字幕程序：捕获会议里对方的声音 → 实时识别日语 → 直接翻译成简体中文 → 以美观的置顶字幕浮窗显示。

- 语音识别：tinyasr（Rust，INT4 量化模型，~43 MB）
- 翻译：PLaMo 3 Translate 0.8B（Preferred Networks 的翻译专用小模型，GGUF Q4_K_M 量化约 0.57 GB，llama.cpp 本地 CPU 推理），支持 IT 术语表与上下文；未安装该模型时自动退回 opus-mt-ja-zh（CTranslate2 int8，~80 MB）
- 界面：PySide6 半透明圆角字幕浮窗 + 深色控制台
- 全部在本地 CPU 上运行，不需要联网、不需要显卡

## 快速开始

1. 双击项目根目录的 **`启动同传字幕.bat`**（或 `start_subtitles.bat`，两者等效；无控制台窗口，稍等 1~2 秒出现控制台和字幕浮窗）。
2. 在控制台里确认：
   - **对方声音**：默认选中「系统声音 · 扬声器（默认）」。开会时保持会议软件的声音从默认扬声器/耳机播放，程序就能通过系统回环捕获对方说的话。
   - **我方声音**（可选）：选一个麦克风即可同时识别自己说的话，默认「关闭（只翻译对方）」。
   - **语言**：对方默认「日语」（翻译成中文）；若对方说中文，切到「中文」则只识别不翻译。
3. 点 **「开始翻译」**，状态变为「正在翻译」后直接说话即可。
4. 字幕浮窗置顶显示：上方小字是日语识别原文，下方大字是中文翻译。

## 字幕窗口操作

| 操作 | 效果 |
| --- | --- |
| 左键拖动浮窗 | 移动位置（可拖到屏幕任意位置，如会议窗口上方） |
| 双击浮窗 | 回到默认位置（屏幕底部居中） |
| 右键浮窗 | 复制当前字幕 / 增大、减小字号 / 打开控制台 / 隐藏字幕 / 退出 |
| 控制台「字号码」「不透明度」滑块 | 实时调节浮窗样式 |
| 字幕显示方式 | 固定为「说完再译」：识别保持实时流式，但字幕不逐词刷新——对方说话过程中保持上一句不动，等对方说完（停顿约 1.2 秒）后再把这一整段日文原文和中文译文一起显示；字幕右上角显示状态：`● 等待中`（等待对方说话）/ `● 聆听中…`（对方正在说）/ `● 翻译中…` |
| 控制台「锁定字幕」 | 鼠标穿透（点击会直接穿过浮窗落到下方窗口，不再挡住会议操作）；在控制台再点一次解锁 |
| 控制台「显示/隐藏字幕」 | 临时隐藏或恢复浮窗 |
| 控制台「字幕记录」 | 双语历史记录，可滚动查看，可一键「复制全部」 |

## 性能参考（普通 x86_64 台式机 CPU，无 GPU；不同配置会有差异）

| 项目 | 结果 |
| --- | --- |
| 日语语音识别 | 约 2 倍实时（RTF≈0.43，3~4 线程） |
| 日→中翻译 | 每句约 1.0 秒（4 线程）/ 1.4 秒（2 线程），PLaMo 0.8B，CPU 推理；llama-server 启动约 1.8 秒 |
| 内存占用 | 运行时约 0.4 GB + 翻译模型约 1 GB |
| 模型体积 | 识别 43 MB + 翻译 570 MB + llama.cpp 约 30 MB（另有 opus-mt 回退模型 80 MB） |
| 字幕延迟 | 对方说完停顿约 1.2 秒后判定断句，整段翻译约 1~1.5 秒后日文+中文整段一起显示 |

低配机器：程序会自动把识别与翻译线程数降到 2（8 核以下），4 核 i5 笔记本也能跑，翻译约 1.5~2.5 秒/句；没有 GPU 也能运行。

## 部署方法（从零搭建）

仓库只提交源码与脚本；`runtime/`（Python 运行时）和 `models/`（模型）体积较大，已被 `.gitignore` 忽略，需要按下面步骤在本地生成。准备条件：Windows 10/11 x64、约 1.5 GB 可用磁盘、能访问 GitHub 与 HuggingFace（或 hf-mirror.com）的网络、[uv](https://docs.astral.sh/uv/)（以及 Windows 10 1803+ 自带的 `curl.exe`）。

### 一键部署（推荐）

```bat
git clone git@github.com:luezl/tinyasr-caption.git
cd tinyasr-caption
deploy.bat
```

`deploy.bat` 会自动完成下面「手动部署」的 2~5 步：准备 `runtime/`（独立 Python 3.12 + PySide6/ctranslate2/sentencepiece/numpy/soundcard）；下载 `models/` 下的识别文件（`tinyasr.dll` 取自本仓库 `vendor/` 的预编译版，`ja.tzf`、`zh.tzf`、`silero_vad.onnx` 取自 dkaraush/tinyasr 仓库并解压）；下载 llama.cpp（`runtime/llama/`）与 PLaMo 3 Translate 0.8B 翻译模型（`models/plamo-0.8b/`，HuggingFace 失败时自动切到 hf-mirror.com）；最后校验依赖。每一步都会检测产物是否已存在，可重复运行、断点续装。全程无需 Rust 工具链。

### 手动部署（分步）

### 1. 获取代码

```bat
git clone git@github.com:luezl/tinyasr-caption.git
cd tinyasr-caption
```

### 2. 准备运行时 `runtime/`

```bat
uv python install 3.12
mkdir runtime
xcopy /E /I "%APPDATA%\uv\python\cpython-3.12-windows-x86_64-none" runtime\python
uv venv runtime\venv --python runtime\python\python.exe
uv pip install --python runtime\venv\Scripts\python.exe PySide6-Essentials ctranslate2 sentencepiece numpy soundcard
```

`runtime\python` 是一份独立解释器，运行时不依赖系统里的 Python（目录名以 `uv python list` 显示的实际路径为准；也可以直接 `uv venv runtime\venv --python 3.12` 后安装同样的包）。

### 3. 准备语音识别文件 `models/`

`models\tinyasr.dll` 直接用仓库自带的预编译版（`vendor\tinyasr.dll`，由 tinyasr 的 `cargo build --release --features c-api` 构建，Apache-2.0）：

```bat
mkdir models
copy vendor\tinyasr.dll models\tinyasr.dll
```

三个模型文件从 dkaraush/tinyasr 仓库的 `models/` 目录下载（是 `.gz` 压缩包，解压即得）：

```bat
curl.exe -fL -o models\ja.tzf.gz https://raw.githubusercontent.com/dkaraush/tinyasr/main/models/ja.tzf.gz
curl.exe -fL -o models\zh.tzf.gz https://raw.githubusercontent.com/dkaraush/tinyasr/main/models/zh.tzf.gz
curl.exe -fL -o models\silero_vad.onnx.gz https://raw.githubusercontent.com/dkaraush/tinyasr/main/models/silero_vad.onnx.gz
tar -xzf models\ja.tzf.gz -C models
tar -xzf models\zh.tzf.gz -C models
tar -xzf models\silero_vad.onnx.gz -C models
del models\*.gz
```

- `ja.tzf`：日语识别模型
- `zh.tzf`：简体中文识别模型（用于「我方声音」）
- `silero_vad.onnx`：Silero VAD

（想自己编译 `tinyasr.dll` 也可以：需要 Rust edition 2024，`git clone https://github.com/dkaraush/tinyasr && cargo build --release --features c-api`，产物在 `target\release\tinyasr.dll`。）

### 4. 准备翻译模型（llama.cpp + PLaMo 3 Translate 0.8B）

```bat
curl.exe -fL -o runtime\llama.zip https://github.com/ggml-org/llama.cpp/releases/download/b13844/llama-b13844-bin-win-cpu-x64.zip
powershell -NoProfile -Command "Expand-Archive -Force -Path 'runtime\llama.zip' -DestinationPath 'runtime\llama'"
del runtime\llama.zip
mkdir models\plamo-0.8b
curl.exe -fL -C - -o models\plamo-0.8b\plamo-3-translate-0.8b-Q4_K_M.gguf https://huggingface.co/pfnet/plamo-3-translate-0.8b-GGUF/resolve/main/plamo-3-translate-0.8b-Q4_K_M.gguf
```

- `runtime\llama\llama-server.exe` 及同目录的 DLL：llama.cpp 官方 Windows CPU 预编译版（MIT），程序会自动在后台启动它。
- `models\plamo-0.8b\plamo-3-translate-0.8b-Q4_K_M.gguf`：PLaMo 3 Translate 0.8B 的 Q4_K_M 量化版（573 MB，SHA-256 `70891ec7…bc9ec6`）；HuggingFace 访问慢时改用 `https://hf-mirror.com/pfnet/plamo-3-translate-0.8b-GGUF/resolve/main/plamo-3-translate-0.8b-Q4_K_M.gguf`。

术语表在根目录 `glossary.txt`，每行一条 `日文原文 => 中文译法`（`#` 开头为注释），翻译时按表强制统一术语；修改后重启程序生效。

可选回退引擎（未安装 PLaMo 模型时使用）：`tools\convert_mt.py` 会把 `shun89/opus-mt-ja-zh` 转换成 CTranslate2 int8 模型放到 `models\mt-ja-zh\`（转换时保留 `<pad>` 词表行，需 torch/transformers，见脚本内说明）。

### 5. 验证并启动

```bat
runtime\venv\Scripts\python.exe -m app.main --demo --seconds 20
```

用自带的示例日语音频跑约 20 秒，看到字幕浮窗整段显示日文+中文即部署成功；之后双击 `启动同传字幕.bat` 正常使用。

## 目录结构

```
app/                 程序源码
  main.py            入口（参数解析、启动窗口）
  engine.py          音频采集 → 识别 → 断句 → 翻译队列 的流水线
  asr.py             tinyasr.dll 的 ctypes 绑定
  translator.py      翻译后端：PLaMo 0.8B（llama-server HTTP）/ opus-mt 回退
  ui.py              字幕浮窗 + 控制台
  config.py          路径与参数
models/              模型文件
  ja.tzf / zh.tzf    识别模型（日语 / 中文）
  silero_vad.onnx    VAD
  tinyasr.dll        语音识别库
  plamo-0.8b/        PLaMo 3 Translate 0.8B 量化模型（llama.cpp）
  mt-ja-zh/          可选回退翻译模型（CTranslate2 int8）
runtime/             自带运行时（Python 3.12 + PySide6/ctranslate2/sentencepiece/numpy/soundcard）
  llama/             llama.cpp 的 llama-server（运行翻译模型）
glossary.txt         IT 术语表（日文 => 中文，翻译时强制统一术语）
assets/demo_ja.wav   演示音频
tools/convert_mt.py  把 opus-mt-ja-zh 转换成 CTranslate2 int8 的部署脚本
vendor/              预编译的 tinyasr.dll 及其 Apache-2.0 许可证（供一键部署下载）
deploy.bat           一键部署脚本（准备 runtime/ 与 models/）
启动同传字幕.bat     双击启动（start_subtitles.bat 为同内容的英文文件名备份）
```

命令行（调试用）：

```bat
runtime\venv\Scripts\python.exe -m app.main                    :: 正常启动
runtime\venv\Scripts\python.exe -m app.main --demo --seconds 20 :: 用示例日语音频演示 20 秒
runtime\venv\Scripts\python.exe -m app.main --auto              :: 启动后自动开始
```

## 工作原理

1. **采集**：`soundcard` 通过 WASAPI 采集默认扬声器的回环声音（系统正在播放的一切，包含会议软件里对方的声音）或麦克风，重采样为 16 kHz 单声道。
2. **识别**：每 320 ms 推送一段音频到 tinyasr 流式会话（`partial` 事件实时产出识别文本，`beam=4` 全上下文解码）。如果识别结果连续 1.2 秒没有新进展，就判定对方说完了一段，把这一整段日文一次性送去翻译（超长段落按句读/长度切分），译文返回后连同原文一起发布到字幕（`说完再译`）；识别中途修改文字时，旧的待译内容会被取消，不会重复翻译。纯标点碎片会被过滤，不会成为独立句子。
3. **翻译**：后台队列逐句翻译。默认用 PLaMo 3 Translate 0.8B（程序启动时拉起 `runtime\llama\llama-server.exe`，通过本机 HTTP 发送 PFML3 翻译请求，并把 `glossary.txt` 的术语一起传给模型）；结果回填到对应句子，界面只展示已经翻译完的整段内容。PLaMo 模型或 llama-server 缺失时会退回 CTranslate2 的 opus-mt-ja-zh。
4. **显示**：控制台每 90 ms 拉取最新状态刷新浮窗、右上角状态（等待中 / 聆听中 / 翻译中）与历史记录；历史记录在用户手动上翻时保持滚动位置，回到底部时自动跟随最新内容。

## 说明

- 仅支持 Windows 10/11 x86_64。
- 翻译质量受识别文本影响：人名、专有名词或口音重时可能不准确，但流程稳定。
- 想让公司内部术语/产品名翻译准确，直接在 `glossary.txt` 里加一行 `原文 => 译法` 即可。
- 本程序当前只内置日语→中文翻译；中文语音直接显示识别原文。
- 字幕记录最多保留最近 80 条，可随时「复制全部」。

## 许可证

- **本项目代码**：MIT License。可自由使用、修改与分发，请保留版权与许可声明。
- **tinyasr**（`vendor/tinyasr.dll`、`models/ja.tzf`、`models/zh.tzf`、`models/silero_vad.onnx` 及流式 C API）：[dkaraush/tinyasr](https://github.com/dkaraush/tinyasr)，Apache License 2.0；许可证全文见 `vendor/tinyasr-LICENSE.txt`。
- **日→中翻译模型**（`models/plamo-0.8b`）：[pfnet/plamo-3-translate-0.8b-GGUF](https://huggingface.co/pfnet/plamo-3-translate-0.8b-GGUF)，PLaMo Community License（个人与非商业用途免费；商业用途条款见 [许可说明](https://plamo.preferredai.jp/info/plamo-community-license-en)）。
- **llama.cpp**（`runtime/llama`）：[ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp)，MIT License。
- **可选回退翻译模型**（`models/mt-ja-zh`）：基于 [shun89/opus-mt-ja-zh](https://huggingface.co/shun89/opus-mt-ja-zh)（Apache License 2.0），经 CTranslate2 转换并做 int8 量化。
- **第三方运行库**（随 `runtime/venv` 分发）：PySide6（LGPLv3）、CTranslate2（MIT）、SentencePiece（Apache-2.0）、NumPy（BSD-3-Clause）、soundcard（BSD-3-Clause），各自许可证见对应包内。
- 仓库通过 `.gitignore` 忽略体积较大的 `runtime/` 与 `models/`，获取与生成方式见上文。
