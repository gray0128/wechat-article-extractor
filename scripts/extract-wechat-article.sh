#!/bin/bash
# 微信公众号文章提取脚本（完整版 - 确保图片加载）
#
# 使用方式:
#     ./extract-wechat-article.sh <url>
#
# 示例:
#     ./extract-wechat-article.sh "https://mp.weixin.qq.com/s/0HjProzuQuOc3SCY6DIZBw"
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
echo "微信公众号文章提取器（完整版）"
echo "========================================"
echo ""
echo "正在打开链接: $URL"
echo ""

# 1. 打开链接
agent-browser open "$URL"

# 2. 等待页面初始加载
echo "等待页面初始加载..."
agent-browser wait --load networkidle

# 3. 使用 JavaScript 强制加载所有懒加载图片（无需滚动）
echo ""
echo "强制加载所有图片..."
agent-browser eval "
  const images = document.querySelectorAll('img');
  let count = 0;
  images.forEach(img => {
    // 尝试多种常见的懒加载属性
    let src = img.dataset.src;
    if (!src) src = img.dataset.lazy;
    if (!src) src = img.getAttribute('data-src');
    if (!src) src = img.getAttribute('data-lazy');

    if (src && src !== img.src) {
      img.src = src;
      count++;
    }
  });
  'Loaded ' + count + ' images, total ' + images.length + ' images found';
"

# 4. 等待图片加载完成
echo "等待图片加载完成..."
agent-browser wait 4000

# 5. 获取标题
echo ""
echo "========================================"
echo "文章标题:"
echo "========================================"
agent-browser get title

# 6. 截取截图
echo ""
echo "========================================"
echo "截取页面截图..."
echo "========================================"
agent-browser screenshot

# 7. 提取正文
echo ""
echo "========================================"
echo "文章正文:"
echo "========================================"
agent-browser eval "const content = document.getElementById('js_content'); content ? content.innerText : document.body.innerText"

echo ""
echo "========================================"
echo "提取完成！"
echo "========================================"
