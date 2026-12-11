# 幻灯片翻译

每讲的 `en.yaml` 按页列出原文。`template.html` 保存排版和资源引用，`inline.json` 保存链接、强调和公式等行内占位符对应的原始标记。

## 浏览中文课件

从项目根目录运行 `python tools/slides_i18n.py compose --locale zh-Hans`，然后在浏览器打开[中文课件入口](../build/zh-Hans/index.html)。可以用课程目录切换讲次，也可以从下表单独打开一讲。分享整套课件时请保留 `build/zh-Hans/` 的目录结构。如果只分享一讲，保留该讲的 `index.html` 和同级的 `assets/` 即可。

| 中文 HTML | 中文译稿 | 读图补注 |
| --- | --- | --- |
| [第 1 讲 · 这门课讲什么](../build/zh-Hans/lecture01/index.html) | [YAML](lecture01/zh-Hans.yaml) | [按页读图](lecture01/figures.zh-Hans.md) |
| [第 2 讲 · 阅读为什么重要](../build/zh-Hans/lecture02/index.html) | [YAML](lecture02/zh-Hans.yaml) | [按页读图](lecture02/figures.zh-Hans.md) |
| [第 3 讲 · 凭感觉，还是按规格？](../build/zh-Hans/lecture03/index.html) | [YAML](lecture03/zh-Hans.yaml) | [按页读图](lecture03/figures.zh-Hans.md) |
| [第 4 讲 · 编程的抽象阶梯](../build/zh-Hans/lecture04/index.html) | [YAML](lecture04/zh-Hans.yaml) | [按页读图](lecture04/figures.zh-Hans.md) |
| [第 5 讲 · 运行框架](../build/zh-Hans/lecture05/index.html) | [YAML](lecture05/zh-Hans.yaml) | [按页读图](lecture05/figures.zh-Hans.md) |
| [第 6 讲 · 多智能体：越多越好？](../build/zh-Hans/lecture06/index.html) | [YAML](lecture06/zh-Hans.yaml) | [按页读图](lecture06/figures.zh-Hans.md) |
| [第 7 讲 · 外包的数据](../build/zh-Hans/lecture07/index.html) | [YAML](lecture07/zh-Hans.yaml) | [按页读图](lecture07/figures.zh-Hans.md) |
| [第 8 讲 · 一身两职（AI 既写又评）](../build/zh-Hans/lecture08/index.html) | [YAML](lecture08/zh-Hans.yaml) | [按页读图](lecture08/figures.zh-Hans.md) |
| [第 9 讲 · 把评估当作实验设计](../build/zh-Hans/lecture09/index.html) | [YAML](lecture09/zh-Hans.yaml) | [按页读图](lecture09/figures.zh-Hans.md) |
| [第 10 讲 · 基础版 Transformer 之外的机制](../build/zh-Hans/lecture10/index.html) | [YAML](lecture10/zh-Hans.yaml) | [按页读图](lecture10/figures.zh-Hans.md) |
| [第 11 讲 · 怎样才算理解](../build/zh-Hans/lecture11/index.html) | [YAML](lecture11/zh-Hans.yaml) | [按页读图](lecture11/figures.zh-Hans.md) |
| [第 12 讲 · 结课陈词](../build/zh-Hans/lecture12/index.html) | [YAML](lecture12/zh-Hans.yaml) | [按页读图](lecture12/figures.zh-Hans.md) |

读图补注按原页码提供截图中的关键内容、图例和数据，可以和对应的投影片对照阅读。

英文原稿与中文译稿已同步至 2026 年 12 月 11 日课程站公开的 12 讲网页课件。

## 合成英文版

从项目根目录运行。

```sh
python -m pip install -r requirements.txt
python tools/slides_i18n.py compose
```

各讲输出到 `build/en/lectureNN/index.html`，同级的 `assets/` 包含播放资源。

## 合成译版

把一讲的 `en.yaml` 复制为同目录的 `zh-Hans.yaml`，翻译 `title` 和 `strings` 下的值。保留页 ID 和条目键。可以随语序移动 `⟦1⟧…⟦/1⟧` 这类成对占位符，或 `⟦2⟧` 这类单个占位符。每个占位符出现一次，成对的占位符保持正确嵌套。

```sh
python tools/slides_i18n.py compose --locale zh-Hans lecture01
```

打开 `build/zh-Hans/lecture01/index.html` 检查换行、溢出和逐步显示。提取尚未建翻译目录的课件时，把已下载的原始目录名传给 `python tools/slides_i18n.py extract`。

中文课件的通用样式在 [deck.css](presentation/deck.css)，单页的排版调整在 [layout.css](presentation/layout.css)，以原课件的 `data-block-id` 定位。中文强调使用随课件附带的霞鹜文楷 GB 1.522 网页字体子集，字体适用 [SIL OFL 1.1](presentation/OFL-WenKai.txt)。

公式里如果用 `\text{…}` 写了自然语言标签，可以在译文 YAML 的 `math_labels` 下填写原标签和译文。比如把评分公式的 `grade` 译作「总评」。合成器只替换匹配的标签内容。

课程用语参见[译词表](GLOSSARY.md)。

审校时优先参照[用户反馈原文](PREFERENCES.zh-Hans.md)，再用[中文译稿审校检查单](REVIEW-CHECKLIST.zh-Hans.md)逐页复核。检查单以第 5 讲为例，列出了原文、旧译、改译和判断依据。

## 原作与许可

原作由 Shen Shen 主讲，Chris Ge、Yiqing Du 和 Joey Dong 参与课程材料的制作。课程为 MIT EECS 2026 年秋季 6.S950 *Agency with AI: Effective AI Use in Applied Machine-Learning Projects*。 [课程网站](https://agencyai.mit.edu/) · [课程署名与许可说明](https://agencyai.mit.edu/credits/)

中文译稿和读图补注根据原作翻译、整理，适用同一 [CC BY-SA 4.0 国际许可证](https://creativecommons.org/licenses/by-sa/4.0/)。引用的第三方图表、截图和嵌入内容依各自原有条款。 [原作材料仓库](https://github.com/agency-with-ai/materials)
