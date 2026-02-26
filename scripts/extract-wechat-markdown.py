#!/usr/bin/env python3
"""
微信公众号文章导出为 Markdown 脚本

使用方式:
    python3 extract-wechat-markdown.py <url> [output-dir]

示例:
    python3 extract-wechat-markdown.py "https://mp.weixin.qq.com/s/..."
    python3 extract-wechat-markdown.py "https://mp.weixin.qq.com/s/..." ./my-article
"""

import sys
import os
import re
import time
import json
import subprocess
from pathlib import Path
from urllib.parse import urlparse, unquote
import hashlib


def run_agent_browser(cmd):
    """运行 agent-browser 命令"""
    result = subprocess.run(
        ["agent-browser"] + cmd,
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        print(f"Warning: agent-browser command failed: {' '.join(cmd)}")
        print(f"  stderr: {result.stderr}")
    return result.stdout.strip()


def extract_article_data(url):
    """使用 agent-browser 提取文章数据"""
    # 清理微信链接，移除额外的追踪参数
    url = clean_wechat_url(url)
    print("正在打开文章页面...")
    run_agent_browser(["open", url])

    print("等待页面加载...")
    run_agent_browser(["wait", "--load", "networkidle"])

    # 强制加载所有图片
    print("强制加载图片...")
    run_agent_browser(["eval", """
        const images = document.querySelectorAll('img');
        let count = 0;
        images.forEach(img => {
            let src = img.dataset.src;
            if (!src) src = img.dataset.lazy;
            if (!src) src = img.getAttribute('data-src');
            if (!src) src = img.getAttribute('data-lazy');
            if (src && src !== img.src) {
                img.src = src;
                count++;
            }
        });
        'Loaded ' + count + ' images';
    """])

    time.sleep(3)

    # 获取标题
    print("获取文章标题...")
    title = run_agent_browser(["get", "title"])

    # 获取文章 HTML
    print("获取文章内容...")
    html = run_agent_browser(["eval", """
        const content = document.getElementById('js_content');
        content ? content.innerHTML : '';
    """])

    # 清理返回的字符串（去掉引号）
    if html.startswith('"') and html.endswith('"'):
        html = html[1:-1]
        # 处理转义字符
        html = html.replace('\\"', '"')

    return title, html


def get_image_extension(url):
    """从 URL 获取图片扩展名"""
    # 尝试从 wx_fmt 参数获取
    fmt_match = re.search(r'wx_fmt=(\w+)', url)
    if fmt_match:
        fmt = fmt_match.group(1).lower()
        if fmt == 'jpeg':
            return 'jpg'
        return fmt

    # 尝试从 URL 路径获取
    path = urlparse(url).path
    ext = Path(path).suffix.lower()
    if ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp']:
        return ext[1:]

    # 默认返回 jpg
    return 'jpg'


def sanitize_filename(filename):
    """清理文件名"""
    # 移除或替换非法字符
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    filename = filename.strip()
    # 限制长度
    if len(filename) > 100:
        filename = filename[:100]
    return filename


def clean_wechat_url(url):
    """
    清理微信公众号链接，移除额外的追踪参数

    例如:
    https://mp.weixin.qq.com/s/GOK7XAsgPwpeSy4ISYV97g?clicktime=1772095522&...
    ->
    https://mp.weixin.qq.com/s/GOK7XAsgPwpeSy4ISYV97g
    """
    # 匹配微信文章链接的基本格式
    # 格式1: https://mp.weixin.qq.com/s/xxxxx
    # 格式2: https://mp.weixin.qq.com/s?__biz=...&mid=...&idx=...&sn=...
    parsed = urlparse(url)

    # 处理 /s/xxxxx 格式
    if parsed.path.startswith('/s/'):
        # 提取文章 ID（/s/ 后面的部分）
        path_parts = parsed.path.split('/')
        if len(path_parts) >= 3:
            article_id = path_parts[2]
            # 只保留基础链接
            return f"{parsed.scheme}://{parsed.netloc}/s/{article_id}"

    # 处理带查询参数的格式（__biz=...&mid=...&idx=...&sn=...）
    if parsed.path == '/s' and parsed.query:
        # 只保留必要的参数
        from urllib.parse import parse_qs, urlencode
        params = parse_qs(parsed.query)
        # 只保留关键参数
        keep_params = ['__biz', 'mid', 'idx', 'sn', 'scene']
        filtered_params = {k: v for k, v in params.items() if k in keep_params}
        if filtered_params:
            query_string = urlencode(filtered_params, doseq=True)
            return f"{parsed.scheme}://{parsed.netloc}/s?{query_string}"

    # 如果不是微信链接或无法识别，返回原样
    return url


def parse_wechat_html(html, output_dir):
    """解析微信文章 HTML，提取图片和内容"""
    images_dir = output_dir / "images"
    images_dir.mkdir(exist_ok=True)

    # 提取所有图片
    image_urls = []

    # 匹配 img 标签
    img_pattern = re.compile(r'<img[^>]+?data-src="([^"]+)"[^>]*?>', re.IGNORECASE)
    for match in img_pattern.finditer(html):
        url = match.group(1)
        if url and url not in image_urls:
            image_urls.append(url)

    # 也匹配 src 属性（已加载的图片）
    img_pattern2 = re.compile(r'<img[^>]+?src="([^"]+)"[^>]*?>', re.IGNORECASE)
    for match in img_pattern2.finditer(html):
        url = match.group(1)
        if url and url.startswith('http') and url not in image_urls:
            image_urls.append(url)

    # 下载图片
    image_map = {}  # url -> local_path
    print(f"找到 {len(image_urls)} 张图片")

    for idx, url in enumerate(image_urls, 1):
        # 清理 URL（去掉微信的 #imgIndex 等后缀）
        url = re.sub(r'#.*$', '', url)

        # 生成文件名
        ext = get_image_extension(url)
        filename = f"image_{idx:03d}.{ext}"
        filepath = images_dir / filename

        print(f"  下载图片 {idx}/{len(image_urls)}...")

        # 使用 curl 下载图片
        try:
            result = subprocess.run(
                ["curl", "-s", "-L", "-o", str(filepath), url],
                timeout=30
            )
            if result.returncode == 0:
                # 保存相对路径（用于 Markdown）
                image_map[url] = f"images/{filename}"
            else:
                print(f"    下载失败: {url}")
                image_map[url] = url  # 保留原 URL
        except Exception as e:
            print(f"    下载异常: {e}")
            image_map[url] = url

    # 转换内容为 Markdown
    markdown = html_to_markdown(html, image_map)

    return markdown, image_map


def html_to_markdown(html, image_map):
    """将微信 HTML 转换为 Markdown"""

    # 先移除所有 script 和 style 标签
    html = re.sub(r'<script[^>]*?>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<style[^>]*?>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)

    # 保存所有图片位置，用占位符替换，之后再恢复
    image_placeholders = {}
    placeholder_idx = 0

    def save_image(match):
        nonlocal placeholder_idx
        full_tag = match.group(0)
        # 尝试找 data-src
        src_match = re.search(r'data-src="([^"]+)"', full_tag)
        if not src_match:
            src_match = re.search(r'src="([^"]+)"', full_tag)

        if src_match:
            url = src_match.group(1)
            url = re.sub(r'#.*$', '', url)
            if url in image_map:
                placeholder = f"__IMAGE_{placeholder_idx}__"
                placeholder_idx += 1
                image_placeholders[placeholder] = image_map[url]
                return placeholder

        return ""

    # 替换图片为占位符
    html = re.sub(r'<img[^>]+?>', save_image, html, flags=re.IGNORECASE)

    # 处理 section、p、div 等块级标签，转换为换行
    # 先把这些标签替换为特殊标记
    html = re.sub(r'<(section|div|p|h1|h2|h3|h4|h5|h6)[^>]*>', '\n__BLOCK_START__\n', html, flags=re.IGNORECASE)
    html = re.sub(r'</(section|div|p|h1|h2|h3|h4|h5|h6)>', '\n__BLOCK_END__\n', html, flags=re.IGNORECASE)

    # 处理 br 标签
    html = re.sub(r'<br\s*/?>', '\n', html, flags=re.IGNORECASE)

    # 移除其他所有 HTML 标签
    html = re.sub(r'<[^>]+>', '', html)

    # 处理 HTML 实体
    html = html.replace('&nbsp;', ' ')
    html = html.replace('&lt;', '<')
    html = html.replace('&gt;', '>')
    html = html.replace('&amp;', '&')
    html = html.replace('&quot;', '"')

    # 处理换行和空白
    lines = html.split('\n')
    result = []
    in_block = False
    current_block = []

    for line in lines:
        line = line.strip()

        if line == '__BLOCK_START__':
            if current_block:
                # 保存之前的块
                block_text = ' '.join(current_block).strip()
                if block_text:
                    # 检测是否是标题（以数字开头、较短等）
                    if is_heading(block_text):
                        result.append('')
                        result.append(f'## {block_text}')
                        result.append('')
                    else:
                        # 检查是否包含参考文献，如果是则分割后添加
                        if re.search(r'\[\d+\]', block_text):
                            # 分割参考文献
                            parts = split_references(block_text)
                            result.extend(parts)
                        else:
                            result.append(block_text)
                current_block = []
            in_block = True
        elif line == '__BLOCK_END__':
            if current_block:
                block_text = ' '.join(current_block).strip()
                if block_text:
                    if is_heading(block_text):
                        result.append('')
                        result.append(f'## {block_text}')
                        result.append('')
                    else:
                        # 检查是否包含参考文献，如果是则分割后添加
                        if re.search(r'\[\d+\]', block_text):
                            parts = split_references(block_text)
                            result.extend(parts)
                        else:
                            result.append(block_text)
                current_block = []
            in_block = False
        elif line:
            # 检查是否是图片占位符
            if line in image_placeholders:
                # 先保存当前块
                if current_block:
                    block_text = ' '.join(current_block).strip()
                    if block_text:
                        if re.search(r'\[\d+\]', block_text):
                            parts = split_references(block_text)
                            result.extend(parts)
                        else:
                            result.append(block_text)
                    current_block = []
                # 添加图片
                result.append('')
                result.append(f'![图片]({image_placeholders[line]})')
                result.append('')
            else:
                # 检查参考文献标记
                if re.match(r'^\[\d+\]', line):
                    # 先保存当前块
                    if current_block:
                        block_text = ' '.join(current_block).strip()
                        if block_text:
                            if re.search(r'\[\d+\]', block_text):
                                parts = split_references(block_text)
                                result.extend(parts)
                            else:
                                result.append(block_text)
                        current_block = []
                    # 参考文献单独一行
                    result.append(line)
                else:
                    if in_block:
                        current_block.append(line)
                    else:
                        result.append(line)

    # 处理最后一个块
    if current_block:
        block_text = ' '.join(current_block).strip()
        if block_text:
            result.append(block_text)

    # 处理连在一起的参考文献，把它们分开
    processed_result = []
    for line in result:
        # 检查这一行是否包含参考文献标记
        # 首先，在行内所有 [n] 参考文献前插入换行符
        # 匹配模式：不是行首的 [n]
        line = re.sub(r'(?<!^)(?=\[\d+\])', '\n', line)
        # 也处理 ][ 这种连续的情况
        line = re.sub(r'\]\s*(?=\[\d+\])', ']\n', line)
        # 分割成行
        parts = line.split('\n')
        for part in parts:
            part = part.strip()
            if part:
                processed_result.append(part)

    result = processed_result

    # 为每个参考文献单独成行，并添加空行分隔
    final_result = []
    for line in result:
        # 如果这一行是参考文献 [n] 格式
        if re.match(r'^\[\d+\]', line):
            # 添加空行（如果前一行不是空行）
            if final_result and final_result[-1] != '':
                final_result.append('')
            # 添加参考文献行
            final_result.append(line)
            # 添加空行
            final_result.append('')
        else:
            final_result.append(line)

    result = final_result

    # 清理空行（参考文献前后保留一个空行）
    cleaned = []
    last_empty = False
    for line in result:
        line = line.rstrip()
        if line:
            cleaned.append(line)
            last_empty = False
        else:
            if not last_empty:
                cleaned.append('')
                last_empty = True

    # 移除开头和结尾的空行
    while cleaned and cleaned[0] == '':
        cleaned.pop(0)
    while cleaned and cleaned[-1] == '':
        cleaned.pop()

    return '\n'.join(cleaned)


def split_references(text):
    """
    将包含多个参考文献的文本分割成单独的行

    例如："[1] abc [2] def" -> ["", "[1] abc", "", "[2] def", ""]
    """
    result = []

    # 在每个 [n] 前插入分割标记
    # 使用正则表达式找到所有 [n] 的位置
    parts = re.split(r'(?=\[\d+\])', text)

    for part in parts:
        part = part.strip()
        if part:
            # 添加空行分隔
            result.append('')
            result.append(part)
            result.append('')

    return result


def is_heading(text):
    """判断文本是否可能是标题"""
    # 常见的标题模式
    if len(text) > 30:
        return False

    # 以数字开头的标题，如 "一、"、"二、"、"1."
    if re.match(r'^[一二三四五六七八九十]+、', text):
        return True
    if re.match(r'^\d+[、\.]', text):
        return True

    # 标题通常不包含标点符号结尾
    if text.endswith(('。', '！', '？', '，', '；', '：')):
        return False

    return False


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    url = sys.argv[1]

    # 确定输出目录
    if len(sys.argv) > 2:
        output_dir = Path(sys.argv[2])
    else:
        # 使用当前时间作为目录名
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        output_dir = Path(f"wechat_article_{timestamp}")

    output_dir.mkdir(exist_ok=True)
    print(f"输出目录: {output_dir.absolute()}")

    # 提取文章数据
    title, html = extract_article_data(url)

    # 清理标题用作文件名
    safe_title = sanitize_filename(title) if title else "article"

    # 解析 HTML 并下载图片
    print("解析内容并下载图片...")
    markdown_content, image_map = parse_wechat_html(html, output_dir)

    # 保存 Markdown
    md_file = output_dir / f"{safe_title}.md"
    with open(md_file, 'w', encoding='utf-8') as f:
        f.write(f"# {title}\n\n")
        f.write(markdown_content)
        f.write('\n')

    print(f"\n完成！")
    print(f"  Markdown: {md_file}")
    print(f"  图片目录: {output_dir / 'images'}")
    print(f"  下载了 {len(image_map)} 张图片")


if __name__ == "__main__":
    main()
