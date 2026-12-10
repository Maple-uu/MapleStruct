# third_party：审查过、固定版本、可选

只有本说明和 `LOCK.json` 会提交到仓库。即使没有这里的内容，核心功能也能运行：用到它们的命令会报告“不可用”，相关测试会跳过。

`LOCK.json` 记录了每个第三方组件的来源、版本、哈希、许可证、审查结论，以及哪些内容会执行、哪些不会。

| 文件夹 | 内容 | 如何恢复 |
|---|---|---|
| `vendor/ui-ux-pro-max/2.15.0/` | 审查过的包中 `assets/` 下的 `scripts/`（不含 `tests/`）和 `data/` | `npm pack ui-ux-pro-max-cli@2.15.0`，校验 sha512，复制 `package/assets/scripts` 和 `package/assets/data` |
| `vendor/opendesign/0.27.3/` | 5 个审查过的源文件、`LICENSE`，以及示例包 `bento`、`ant` | 从 v0.27.3 源码包中取出 `LOCK.json` 里列出的文件 |
| `cache/npm/` | `maplestruct design asset-fetch` 下载的 npm 包（已校验完整性） | 需要时会自动重新下载 |

可选的浏览器工具在 `tools/js/`：已提交 `package.json`、`package-lock.json` 和脚本，`node_modules/` 不提交。安装方法：

```
cd tools/js
npm ci --ignore-scripts
```

下载第三方内容需要联网，请先阅读 `LOCK.json` 中的审查记录。
