"""
简历优化系统 HTML 展示页面预览脚本

使用方式:
    uv run python browser_use/resume_optimizer/templates/preview.py

然后在浏览器中打开 http://localhost:8080
"""

import http.server
import socketserver
import webbrowser
from pathlib import Path

PORT = 8080


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(Path(__file__).parent), **kwargs)

    def log_message(self, format, *args):
        # 简化日志输出
        pass


def main():
    template_path = Path(__file__).parent / "resume_optimizer_demo.html"

    if not template_path.exists():
        print(f"错误: 找不到文件 {template_path}")
        return

    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        url = f"http://localhost:{PORT}/resume_optimizer_demo.html"
        print(f"\n{'='*50}")
        print(f"简历优化系统展示页面已启动!")
        print(f"{'='*50}")
        print(f"\n正在打开浏览器: {url}")
        print(f"\n按 Ctrl+C 停止服务\n")

        webbrowser.open(url)

        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n服务已停止")


if __name__ == "__main__":
    main()
