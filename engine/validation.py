
import urllib.request
import json
import time
from concurrent.futures import ThreadPoolExecutor

API = "http://localhost:2000/api/v2/execute"

VERSIONS = {
    "python": "3.12.0",
    "c": "10.2.0"
}


def execute(language, code, stdin="", memory=128):
    data = {
        "language": language,
        "version": VERSIONS[language],
        "files": [{
            "name": "main.py" if language == "python" else "main.c",
            "content": code
        }],
        "stdin": stdin,
        "compile_timeout": 10000,
        "run_timeout": 2000,
        "compile_memory_limit": 256 * 1024 * 1024,
        "run_memory_limit": memory * 1024 * 1024
    }

    request = urllib.request.Request(
        API,
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


print("\nTEST 1: Memory limit")

result = execute(
    "python",
    "x = bytearray(96 * 1024 * 1024)\nprint('Allocated')",
    memory=64
)

print(json.dumps(result, indent=2))


print("\nTEST 2: File isolation")

result = execute(
    "python",
    "open('test_marker.txt', 'w').write('test')"
)

print("File creation exit code:", result["run"]["code"])

result = execute(
    "python",
    "import os\nprint(os.path.exists('test_marker.txt'))"
)

print("File exists in next submission:", result["run"]["stdout"])


print("\nTEST 3: Network restriction")

result = execute(
    "python",
    "import socket\ns = socket.socket()\nprint('Socket created')"
)

print(json.dumps(result, indent=2))


print("\nTEST 4: Concurrent submissions")


def concurrent_test(n):
    result = execute(
        "python",
        "n = int(input())\nprint(n * n)",
        str(n)
    )

    run = result["run"]
    actual = run["stdout"].strip()
    passed = run["code"] == 0 and actual == str(n * n)

    return n, actual, passed


start = time.perf_counter()

with ThreadPoolExecutor(max_workers=5) as executor:
    results = list(executor.map(concurrent_test, range(1, 11)))

for n, actual, passed in results:
    print(
        f"Input: {n}, Output: {actual}, "
        f"Status: {'PASS' if passed else 'FAIL'}"
    )

print("Passed:", sum(r[2] for r in results), "/ 10")
print("Total time:", round(time.perf_counter() - start, 2), "seconds")


print("\nTEST 5: Engine recovery")

result = execute("python", "print('Engine working')")
print(json.dumps(result, indent=2))
