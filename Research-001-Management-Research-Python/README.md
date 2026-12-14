# 管理学研究 Python 环境

环境使用 CPython 3.12 和独立的 `.venv`。`requirements.txt` 固定直接依赖及其传递依赖版本，`requirements.in` 记录直接依赖。验证脚本根据合成企业面板和两份中文文本生成结果，可在安装后直接运行。

## Windows

本任务目录已建好 `.venv`，在目录内可直接复核。

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -X utf8 verify_environment.py
```

换电脑或另行检出仓库时，用该电脑的 CPython 3.12 创建 `.venv`。如果 `python --version` 已显示 3.12，可以执行下面的命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 verify_environment.py
```

## Codex 云端环境

在 Codex 的「云端 → 创建环境」中勾选 `dxzxukang99-bit/mim`，点击「开始设置」。可将下面这段发给设置聊天。

> 将环境命名为「管理学研究 Python」，访问权限设为仅本人。使用 CPython 3.12。从 `dxzxukang99-bit/mim` 的 `codex/management-research-python` 分支取得 `Research-001-Management-Research-Python` 目录。把目录中的 `setup.sh` 配置为安装脚本并运行。它应创建 `.venv`、安装锁定依赖、运行 `pip check` 和 `verify_environment.py`。在设置报告中列出实际的 Python 版本、验证结果和所用中文字体。保留当前仓库的默认分支，等待我在界面发布环境。

仓库如果默认检出 `main`，可从仓库根目录以下面的方式取出安装目录。合并相关变更后，直接运行最后一行即可。

```bash
git fetch origin refs/heads/codex/management-research-python
git restore --source=FETCH_HEAD --worktree -- Research-001-Management-Research-Python
bash Research-001-Management-Research-Python/setup.sh
```

安装脚本优先使用 `python3.12`，也可通过已安装的 `uv` 获取 CPython 3.12，或通过 `PYTHON_BIN` 指定已有的 3.12。生成结果位于任务目录下的 `outputs/verification/`。在界面看到验证通过后，发布环境即可供新云端任务选用。[Codex 云端环境文档](https://learn.chatgpt.com/docs/environments/cloud-environments)

## 试跑后可以查看什么

| 环节 | 验证内容与产物 |
| --- | --- |
| 文献处理 | 抽取中文 PDF 文本层与 Word 正文段落及表格，`文本摘录.csv` 保留来源和位置编号。扫描件需先 OCR。 |
| 计量分析 | 在合成企业面板上运行合并 OLS（HC3 标准误）和企业、时间双向固定效应（按企业聚类），将系数和置信区间写入 `分析表.xlsx`。 |
| 质性研究 | 用中文关键词表定位访谈片段，并保留命中词和原文供人工复核。脚本还检查字符 n-gram TF-IDF 相似度与来源、编码的二部图。 |
| 科研绘图 | 导出带中文标题、变量名和置信区间的 `回归系数.png`（300 dpi）和 `回归系数.pdf`（矢量）。 |
| 报告输出 | 写入后重新打开 `研究报告.docx`、`分析表.xlsx` 和 `研究简报.pptx`，检查标题、表头、中文内容及图表生成流程。 |

## 处理自己的材料

将获准处理的本地材料放入 `data/`。编码表为 UTF-8 CSV，包含 `code,keyword` 两列，同一编码可占多行。每次运行按 PDF 页、DOCX 段落或表格行给出候选编码，建议在核对原文语境后再定码。

```powershell
.\.venv\Scripts\python.exe -X utf8 research_tools.py extract data/文献.pdf data/访谈.docx -o outputs/文本摘录.csv
.\.venv\Scripts\python.exe -X utf8 research_tools.py code outputs/文本摘录.csv data/编码表.csv -o outputs/待复核编码.csv
```

在 Linux 下使用 `.venv/bin/python`。绘图中可复用 `configure_chinese_plots()`，调用时传入将出现在图上的标题和标签以检查字形覆盖。默认尝试系统中文字体，再使用 PyMuPDF 自带字体。也可把 `RESEARCH_CJK_FONT` 设为自选字体文件的路径。
