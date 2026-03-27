import sys
import json
import urllib.request
import urllib.error
import re
import subprocess
from pathlib import Path

LM_STUDIO_URL = "http://127.0.0.1:1234/v1/chat/completions"


def chat_with_lm_studio(prompt: str) -> str:
    env_path = Path(__file__).resolve().parent.parent.parent / ".env"
    api_key = "lm-studio"
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("LM_STUDIO_API_KEY="):
                    api_key = line.strip().split("=", 1)[1].strip("\"'")
                    break

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    data = {
        "model": "aas-local-mistralai-devstral-small-2-2512",
        "messages": [
            {
                "role": "system",
                "content": "You are an autonomous AI developer agent. You must output executable PowerShell or Python code blocks when you want to execute commands or edit files. Wrap them in ```powershell or ```python.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7,
    }

    req = urllib.request.Request(
        LM_STUDIO_URL,
        data=json.dumps(data).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode("utf-8"))
            return result["choices"][0]["message"]["content"]
    except urllib.error.URLError as e:
        print(f"Error connecting to LM Studio: {e}")
        print(
            "Ensure LM Studio is running and the Local Server is started on port 1234."
        )
        sys.exit(1)


def extract_and_run_code(response_text: str):
    # Extract ```powershell or ```python blocks
    pattern = re.compile(
        r"```(powershell|python|bash|sh|cmd)\n(.*?)```", re.DOTALL | re.IGNORECASE
    )
    matches = pattern.findall(response_text)

    if not matches:
        print("No executable code blocks found in response.")
        return

    for lang, code in matches:
        lang = lang.lower()
        print(f"\n--- Executing {lang} block ---")
        print(code.strip())
        print("-------------------------------")

        try:
            if lang in ["powershell", "ps1"]:
                subprocess.run(
                    [
                        "powershell",
                        "-NoProfile",
                        "-ExecutionPolicy",
                        "Bypass",
                        "-Command",
                        code,
                    ],
                    check=True,
                )
            elif lang == "python":
                subprocess.run(["python", "-c", code], check=True)
            elif lang in ["bash", "sh"]:
                subprocess.run(["bash", "-c", code], check=True)
            elif lang == "cmd":
                subprocess.run(["cmd", "/c", code], check=True)
        except subprocess.CalledProcessError as e:
            print(f"Error executing block: {e}")


def main():
    if not sys.stdin.isatty():
        prompt = sys.stdin.read()
    else:
        if len(sys.argv) > 1:
            prompt = " ".join(sys.argv[1:])
        else:
            print("Please pipe a prompt or provide it as arguments.")
            sys.exit(1)

    print("Sending prompt to LM Studio...")
    response_text = chat_with_lm_studio(prompt)
    print("\n--- LM Studio Response ---")
    print(response_text)

    # Simple auto-execution similar to gemini -y
    extract_and_run_code(response_text)


if __name__ == "__main__":
    main()
