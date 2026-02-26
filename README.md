# 微信公众号文章提取器

使用 agent-browser 浏览器自动化工具从微信公众号文章页面提取完整内容，包括标题、正文文本和页面截图。支持导出为 Markdown 文档并下载图片到本地目录。

## 功能特性

- 提取微信公众号文章标题和正文
- 自动处理懒加载图片
- 导出为 Markdown 格式
- 下载图片到本地
- 支持带额外追踪参数的微信链接
- 参考文献自动换行，兼容各 Markdown 预览软件

## 快速开始

### 导出为 Markdown（推荐）

```bash
# 使用 Python 脚本导出文章为 Markdown，图片会自动下载到本地
python3 scripts/extract-wechat-markdown.py "https://mp.weixin.qq.com/s/..."

# 或指定输出目录
python3 scripts/extract-wechat-markdown.py "https://mp.weixin.qq.com/s/..." ./my-article
```

输出目录结构：
```
wechat_article_20240101_120000/
├── 文章标题.md          # Markdown 文档
└── images/              # 图片目录
    ├── image_001.jpg
    ├── image_002.png
    └── ...
```

### 使用 Shell 脚本

```bash
# 完整版（确保图片加载）
./scripts/extract-wechat-article.sh "https://mp.weixin.qq.com/s/..."

# 快速版（不等待图片）
./scripts/extract-wechat-article-quick.sh "https://mp.weixin.qq.com/s/..."
```

## 前置要求

- Python 3
- [agent-browser](https://github.com/anthropics/agent-browser) - 浏览器自动化工具
- GitHub CLI (可选，用于开发)

## 支持的链接格式

- 短链接：`https://mp.weixin.qq.com/s/xxxxx`
- 带参数链接：`https://mp.weixin.qq.com/s/xxxxx?clicktime=xxx&enterid=xxx...`
- 长链接：`https://mp.weixin.qq.com/s?__biz=xxx&mid=xxx&idx=xxx&sn=xxx`

脚本会自动清理多余的追踪参数。

## 许可证

MIT
