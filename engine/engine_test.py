import urllib.request
import json

API = "http://localhost:2000/api/v2/execute"

def execute(language, code, stdin=""):
    version = "3.12.0" if language == "python" else "10.2.0"

    data = {
        "language": language,
        "version": version,
        "files": [{"content": code}],
        "stdin": stdin,
        "compile_timeout": 10000,
        "run_timeout": 2000
    }

    request = urllib.request.Request(
        API,
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


tests = [
    ("Python execution", "python", "print(10+20)", ""),
    ("Python input", "python", "print(int(input())*2)", "5\n"),
    ("Python syntax error", "python", "print(10", ""),
    ("Python runtime error", "python", "print(10/0)", ""),
    ("Python infinite loop", "python", "while True: pass", ""),
    ("C execution", "c",
     '#include <stdio.h>\nint main(){printf("30");return 0;}', ""),
    ("C input", "c",
     '#include <stdio.h>\nint main(){int n;scanf("%d",&n);printf("%d",n*2);return 0;}', "5\n"),
    ("C compilation error", "c",
     'int main(){return 0}', ""),
    ("C infinite loop", "c",
     'int main(){while(1){} return 0;}', "")
]

for name, language, code, stdin in tests:
    print("\n" + "=" * 50)
    print("TEST:", name)

    try:
        result = execute(language, code, stdin)
        print(json.dumps(result, indent=2))
    except Exception as error:
        print("ERROR:", error)
