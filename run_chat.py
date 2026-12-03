"""Запуск чата: python run_chat.py"""
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    app_path = Path(__file__).resolve().parent / "chat_app.py"
    raise SystemExit(
        subprocess.call(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                str(app_path),
                "--server.address=127.0.0.1",
                "--server.port=8501",
                "--server.showEmailPrompt=false",
                "--browser.gatherUsageStats=false",
            ]
        )
    )
