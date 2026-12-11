# Agency with AI

MIT 6.S950 *Agency with AI* 2026 年秋季课程的 12 讲中文课件。[课程官网](https://agencyai.mit.edu/) · [翻译、读图补注与署名](translation/README.md)

课程材料和中文改编采用 [CC BY-SA 4.0](LICENSE)。第三方材料、代码和字体适用各自的许可条款。

## 本地浏览

```sh
python -m pip install -r requirements.txt
python tools/slides_i18n.py compose --locale zh-Hans
```

用浏览器打开 `build/zh-Hans/index.html`。

## 启用 GitHub Pages

1. 在仓库的 **Settings → Pages → Build and deployment** 中，将 **Source** 设为 **GitHub Actions**。
2. 在 **Actions → Publish Chinese slides** 中，选中 `main` 并点击 **Run workflow**。部署完成后，可以从该次运行或 **Settings → Pages** 打开网站。

启用后，推送到 `main` 会重新合成并部署课件。发布目录为 `build/zh-Hans/`。[GitHub Pages 官方说明](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site#publishing-with-a-custom-github-actions-workflow)
