#!/bin/bash
# 微信公众号文章提取脚本（快速版 - 不等待图片）
#
# 使用方式:
#     ./extract-wechat-article-quick.sh <url>
#
# 示例:
#     ./extract-wechat-article-quick.sh "https://mp.weixin.qq.com/s/0HjProzuQuOc3SCY6DIZBw"
#

set -e

if [ $# -eq 0 ]; then
    echo "错误: 请提供微信公众号文章链接"
    echo "使用方式: $0 <url>"
    exit 1
fi

URL="$1"

# 清理微信链接，移除额外的追踪参数
clean_url() {
    local url="$1"
    # 处理 /s/xxxxx 格式，移除查询参数
    if echo "$url" | grep -E 'mp\.weixin\.qq\.com/s/[^?]+\?'; then
        echo "$url" | sed 's/\?.*$//'
    else
        echo "$url"
    fi
}

URL=$(clean_url "$URL")

echo "========================================"
echo "微信公众号文章提取器（快速版）"
echo "========================================"
echo ""
echo "正在打开链接: $URL"
echo ""

# 1. 打开链接
agent-browser open "$URL"

# 2. 等待页面加载
echo "等待页面加载..."
agent-browser wait --load networkidle

# 3. 获取标题
echo ""
echo "========================================"
echo "文章标题:"
echo "========================================"
agent-browser get title

# 4. 截取截图
echo ""
echo "========================================"
echo "截取页面截图..."
echo "========================================"
agent-browser screenshot

# 5. 提取正文
echo ""
echo "========================================"
echo "文章正文:"
echo "========================================"
agent-browser eval "const content = document.getElementById('js_content'); content ? content.innerText : document.body.innerText"

echo ""
echo "========================================"
echo "提取完成！"
echo "========================================"
