# 古籍翻阅

Vue 3 古籍阅读器，收录仓库所附版本的《论语》20 篇 512 章句和《道德经》81 章。每条正文附白话释义、文意示意，以及带出处的典故或语境。支持白话检索、原文相似度、繁体翻页和简体对照。

## 本地运行

Windows 下双击仓库根目录的 [启动网页.bat](../启动网页.bat)。脚本会准备依赖、构建网页，并在服务就绪后打开浏览器。关闭启动窗口或按 Ctrl+C 可停止本次启动的服务。

也可以从仓库根目录在 PowerShell 手动启动。需要 Node.js 20.19+ 或 22.12+、pnpm 11、uv 和 Python 3.12。

```powershell
Set-Location web
uv sync --locked --python 3.12
pnpm install --frozen-lockfile
pnpm build
uv run --locked uvicorn server:app --host 127.0.0.1 --port 8000
```

打开 [本地阅读器](http://127.0.0.1:8000)。uv 会在 `web/.venv` 安装依赖；安装结束后，阅读和检索均在本机完成。

开发时在第一个 PowerShell 执行 `$env:CLASSICS_WEB_DEV='1'`，再运行 `uv run --locked uvicorn server:app --host 127.0.0.1 --port 8000`。在另一个终端运行 `pnpm dev` 并打开 Vite 打印的地址。Vite 会将 API 请求代理给本机 Python 服务。

## 引经据典与连接语评分

「引经据典」用 BGE 选出引文，保留用户原话和所引古文。连接语由预训练的中文 RoBERTa-wwm-ext INT8 排序。模型同时读取输入和引文，逐个遮住连接语里的词元，取填回这些词元的平均对数概率。展开「连接语评分」可比较前三名并切换接法。 [模型权重](https://huggingface.co/onnx-community/chinese-roberta-wwm-ext-ONNX/tree/73482df8efce718393544578cf4a6ce1b30fdf89)

首次计算连接语会下载约 104 MB 的权重到 `.index/connector-roberta/`。也可以在 `web` 目录先运行 `uv run --locked python -m connectives` 下载。输入文本始终在本机处理，权重就绪后可离线使用。模型暂不可用时，网页会注明本次使用通用接法。

## 数据与验证

「文物寻览」从国立故宫博物院开放馆藏中选取陶瓷、玉器、铜器各 16 件。每件保留馆藏编号、官方说明节选、来源及原图地址。项目把官方公开图像转为最长边 600 px 的 WebP，卡片提供馆藏链接和 CC BY 4.0 署名。风格标签和外观观察由项目整理。 [馆藏开放规则](https://digitalarchive.npm.gov.tw/opendata)

文物检索复用本地 BGE，用余弦相似度比较输入与藏品文字。明确的风格词在对应风格组内排序，泛浏览请求轮换展示四组精选。缩略图和描述随项目打包，`pnpm index` 会生成本地文物向量缓存。

`pnpm corpus` 将仓库正文和两书的注解合并为网页数据。繁简转换用于字形展示，章段编号沿用数字底本。`pnpm index` 沿用仓库的 BGE 模型，分别对原文和白话资料（本页释义、原有检索提示）生成索引。缓存保存在 `.index/`，数据或模型变动后会重新生成。搜索优先纳入原文匹配，再按相关性补足最多 8 条候选。列表按输入与原文最相近分片的余弦相似度降序排列。语义检索不可用时，网页仍可按原文字词匹配。

两书正文、检索资料和模型放在 [data](data)。正文底本信息见 [catalog.json](data/catalog.json)，语义模型采用固定修订的 Xenova 量化版，繁简字形使用 OpenCC.js。第三方许可证见 [data/licenses](data/licenses)。[BGE 原版](https://huggingface.co/BAAI/bge-small-zh-v1.5) · [Xenova 量化版](https://huggingface.co/Xenova/bge-small-zh-v1.5/tree/75c43b069aac4d136ba6bc1122f995fedcfd2781) · [OpenCC.js](https://github.com/nk2028/opencc-js)

「版本与来源」列有正文版本和许可证。页面使用大都会艺术博物馆公版藏品 [《夏山图》](https://www.metmuseum.org/art/collection/search/39915)，版式参考 [「皕宋——故宫宋版图书观止」](https://theme.npm.edu.tw/exh114/TwoHundredTreasures/)。

《论语》释义沿用并整理项目的现代汉语检索释义。古注按原文对齐朱熹 [《四书章句集注》](https://zh.wikisource.org/wiki/四書章句集註/論語集注卷一) 和何晏、邢昺 [《论语注疏》](https://zh.wikisource.org/zh-hans/論語註疏/卷13)。古注摘录保留出处，按网页字形整理。《道德经》参照 [王弼本《道德经》](https://zh.wikisource.org/zh-hans/道德經_(王弼本)) 撰写逐章释义。有相关典故时附该典故的原始文献链接。对照版本出现异文时，网页正文保留仓库底本。

```powershell
pnpm test
pnpm build
uv run --locked python -m unittest
```
