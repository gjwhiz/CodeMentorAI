
import json
import ast

from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent

problems = json.loads(
    (ROOT / "validation/references/problems.json")
    .read_text()
)

SUBMISSIONS = []


def add(family, category, code, note):

    SUBMISSIONS.append({
        "submission_id": f"V{len(SUBMISSIONS)+1:03d}",
        "problem_family": family,
        "expected_category": category,
        "source_code": code.strip(),
        "annotation": note
    })


# ARITHMETIC ERRORS

add("simple_interest", "arithmetic",
"""p,r,t=map(int,input().split())
amount=p*r*t//100
print(f"{amount:.2f}")""",
"Integer division loses fractional interest")

add("simple_interest", "arithmetic",
"""p,r,t=map(int,input().split())
interest=p*r*t/1000
print(f"{interest:.2f}")""",
"Incorrect percentage divisor")

add("list_average", "arithmetic",
"""values=list(map(int,input().split()))
answer=sum(values)//len(values)
print(f"{answer:.2f}")""",
"Integer division instead of normal division")

add("list_average", "arithmetic",
"""values=list(map(int,input().split()))
answer=sum(values)/(len(values)+1)
print(f"{answer:.2f}")""",
"Incorrect denominator")

add("integer_power", "arithmetic",
"""base,exp=map(int,input().split())
answer=1
for i in range(exp):
    answer=answer+base
print(answer)""",
"Addition instead of multiplication")

add("leap_year", "arithmetic",
"""y=int(input())
valid=y%40==0 or (y%4==0 and y%100!=0)
print("YES" if valid else "NO")""",
"Incorrect century divisibility constant")

add("fibonacci", "arithmetic",
"""n=int(input())
a,b=0,1
for i in range(n):
    a,b=b,a-b
print(a)""",
"Subtraction instead of addition")

add("gcd", "arithmetic",
"""a,b=map(int,input().split())
while b:
    a,b=b,a//b
print(a)""",
"Division instead of remainder")

add("prime_number", "arithmetic",
"""n=int(input())
ok=n>=2
for i in range(2,n):
    if n//i==0:
        ok=False
        break
print("YES" if ok else "NO")""",
"Division instead of modulo")

add("palindrome", "arithmetic",
"""s=input()
valid=True
for i in range(len(s)//2):
    if s[i]!=s[len(s)-2-i]:
        valid=False
        break
print("YES" if valid else "NO")""",
"Incorrect mirrored index calculation")


# CONTROL FLOW ERRORS

add("fibonacci", "control_flow",
"""n=int(input())
a,b=0,1
for i in range(n+1):
    a,b=b,a+b
print(a)""",
"Loop executes one extra time")

add("integer_power", "control_flow",
"""base,exp=map(int,input().split())
result=1
for i in range(1,exp):
    result*=base
print(result)""",
"Loop misses one iteration")

add("prime_number", "control_flow",
"""n=int(input())
prime=n>=2
for i in range(2,n+1):
    if n%i==0:
        prime=False
        break
print("YES" if prime else "NO")""",
"Loop includes the number itself")

add("leap_year", "control_flow",
"""y=int(input())
valid=y%4==0 and y%100!=0
print("YES" if valid else "NO")""",
"Missing century exception")

add("character_frequency", "control_flow",
"""s=input()
c=input()
total=0
for x in s:
    if x!=c:
        total+=1
print(total)""",
"Reversed comparison")

add("palindrome", "control_flow",
"""s=input()
print("YES" if s!=s[::-1] else "NO")""",
"Reversed palindrome condition")

add("gcd", "control_flow",
"""a,b=map(int,input().split())
while b>1:
    a,b=b,a%b
print(a)""",
"Loop stops before remainder becomes zero")

add("second_largest", "control_flow",
"""a=list(map(int,input().split()))
m=max(a)
values=[x for x in a if x==m]
print(max(values))""",
"Incorrect filtering condition")

add("list_average", "control_flow",
"""a=list(map(int,input().split()))
total=0
for i in range(len(a)-1):
    total+=a[i]
print(f"{total/len(a):.2f}")""",
"Final list element omitted")

add("simple_interest", "control_flow",
"""p,r,t=map(int,input().split())
interest=0
if t>1:
    interest=p*r*t/100
print(f"{interest:.2f}")""",
"Incorrect restriction on interest calculation")


# INITIALIZATION ERRORS

add("fibonacci", "initialization",
"""n=int(input())
a,b=1,1
for i in range(n):
    a,b=b,a+b
print(a)""",
"Wrong first Fibonacci value")

add("fibonacci", "initialization",
"""n=int(input())
a,b=0,2
for i in range(n):
    a,b=b,a+b
print(a)""",
"Wrong second Fibonacci value")

add("integer_power", "initialization",
"""a,b=map(int,input().split())
result=0
for i in range(b):
    result*=a
print(result)""",
"Multiplicative accumulator starts at zero")

add("integer_power", "initialization",
"""a,b=map(int,input().split())
result=a
for i in range(b):
    result*=a
print(result)""",
"Accumulator incorrectly starts at base")

add("character_frequency", "initialization",
"""s=input()
target=input()
count=1
for ch in s:
    if ch==target:
        count+=1
print(count)""",
"Counter starts at one")

add("character_frequency", "initialization",
"""s=input()
target=input()
count=-1
for ch in s:
    if ch==target:
        count+=1
print(count)""",
"Counter starts at negative one")

add("list_average", "initialization",
"""values=list(map(int,input().split()))
total=10
for value in values:
    total+=value
print(f"{total/len(values):.2f}")""",
"Sum incorrectly starts at ten")

add("prime_number", "initialization",
"""n=int(input())
prime=False
for i in range(2,n):
    if n%i==0:
        prime=False
        break
print("YES" if prime else "NO")""",
"Prime flag incorrectly initialized")

add("palindrome", "initialization",
"""s=input()
valid=False
for i in range(len(s)//2):
    if s[i]!=s[-1-i]:
        valid=False
        break
print("YES" if valid else "NO")""",
"Palindrome flag starts false")

add("simple_interest", "initialization",
"""p,r,t=map(int,input().split())
interest=1
for i in range(t):
    interest+=p*r/100
print(f"{interest:.2f}")""",
"Accumulated interest starts at one")


# VARIABLE UPDATE ERRORS

add("character_frequency", "variable_update",
"""s=input()
target=input()
count=0
for ch in s:
    if ch==target:
        count+=2
print(count)""",
"Counter increases by two")

add("character_frequency", "variable_update",
"""s=input()
target=input()
count=0
for ch in s:
    if ch==target:
        count=1
print(count)""",
"Counter is replaced instead of incremented")

add("list_average", "variable_update",
"""values=list(map(int,input().split()))
total=0
for value in values:
    total=value
print(f"{total/len(values):.2f}")""",
"Accumulator loses previous sum")

add("list_average", "variable_update",
"""values=list(map(int,input().split()))
total=0
for value in values:
    total+=2*value
print(f"{total/len(values):.2f}")""",
"Every value is accumulated twice")

add("fibonacci", "variable_update",
"""n=int(input())
a,b=0,1
for i in range(n):
    a=b
    b=a+b
print(a)""",
"Sequential updates overwrite previous state")

add("fibonacci", "variable_update",
"""n=int(input())
a,b=0,1
for i in range(n):
    a,b=b,b
print(a)""",
"Second variable is not updated correctly")

add("integer_power", "variable_update",
"""a,b=map(int,input().split())
result=1
for i in range(b):
    result=a
print(result)""",
"Result is overwritten every iteration")

add("integer_power", "variable_update",
"""a,b=map(int,input().split())
result=1
while b>0:
    result*=a
    b-=2
print(result)""",
"Exponent counter decreases by two")

add("prime_number", "variable_update",
"""n=int(input())
prime=n>=2
i=2
while i*i<=n:
    if n%i==0:
        prime=False
        break
    i+=2
print("YES" if prime else "NO")""",
"Divisor update skips odd numbers")

add("simple_interest", "variable_update",
"""p,r,t=map(int,input().split())
interest=0
for i in range(t):
    interest=p*r/100
print(f"{interest:.2f}")""",
"Interest is overwritten instead of accumulated")


# OUTPUT AND RETURN ERRORS

add("simple_interest", "output_return",
"""p,r,t=map(int,input().split())
interest=p*r*t/100
print(f"{p:.2f}")""",
"Prints principal instead of interest")

add("fibonacci", "output_return",
"""n=int(input())
a,b=0,1
for i in range(n):
    a,b=b,a+b
print(b)""",
"Prints next Fibonacci value")

add("gcd", "output_return",
"""a,b=map(int,input().split())
while b:
    a,b=b,a%b
print(b)""",
"Prints remainder instead of GCD")

add("second_largest", "output_return",
"""a=sorted(set(map(int,input().split())))
second=a[-2]
print(a[-1])""",
"Prints largest instead of second largest")

add("character_frequency", "output_return",
"""s=input()
target=input()
count=0
for ch in s:
    if ch==target:
        count+=1
print(target)""",
"Prints target character")

add("list_average", "output_return",
"""a=list(map(int,input().split()))
total=sum(a)
average=total/len(a)
print(f"{total:.2f}")""",
"Prints sum instead of average")

add("integer_power", "output_return",
"""a,b=map(int,input().split())
result=1
for i in range(b):
    result*=a
print(a)""",
"Prints base instead of result")

add("prime_number", "output_return",
"""n=int(input())
prime=n>=2
for i in range(2,n):
    if n%i==0:
        prime=False
        break
print(prime)""",
"Prints Boolean instead of requested text")

add("palindrome", "output_return",
"""s=input()
valid=s==s[::-1]
print(s)""",
"Prints original string instead of result")

add("leap_year", "output_return",
"""y=int(input())
valid=y%400==0 or (y%4==0 and y%100!=0)
print(y)""",
"Prints year instead of classification")


# CORRECT ALTERNATIVE IMPLEMENTATIONS

add("simple_interest", "correct",
"""p,r,t=map(int,input().split())
def interest(p,r,t):
    return p*r*t/100
print(format(interest(p,r,t),".2f"))""",
"Correct function-based implementation")

add("second_largest", "correct",
"""a=list(map(int,input().split()))
m=max(a)
while m in a:
    a.remove(m)
print(max(a))""",
"Correct removal-based implementation")

add("leap_year", "correct",
"""import calendar
year=int(input())
print("YES" if calendar.isleap(year) else "NO")""",
"Correct standard library implementation")

add("fibonacci", "correct",
"""n=int(input())
values=[0,1]
for i in range(2,n+1):
    values.append(values[-1]+values[-2])
print(values[n])""",
"Correct list-based implementation")

add("gcd", "correct",
"""import math
x,y=map(int,input().split())
print(math.gcd(x,y))""",
"Correct standard library implementation")

add("character_frequency", "correct",
"""from collections import Counter
s=input()
target=input()
print(Counter(s)[target])""",
"Correct Counter-based implementation")

add("prime_number", "correct",
"""n=int(input())
ok=n>1 and all(n%i!=0 for i in range(2,n))
print("YES" if ok else "NO")""",
"Correct all-based implementation")

add("list_average", "correct",
"""import statistics
a=list(map(int,input().split()))
print(f"{statistics.mean(a):.2f}")""",
"Correct statistics library implementation")

add("palindrome", "correct",
"""s=input()
rev="".join(reversed(s))
print("YES" if rev==s else "NO")""",
"Correct reversed iterator implementation")

add("integer_power", "correct",
"""a,b=map(int,input().split())
answer=1
for _ in range(b):
    answer=answer*a
print(answer)""",
"Correct ordinary assignment implementation")


# UNSUPPORTED OR AMBIGUOUS ERRORS

add("simple_interest", "unknown",
"""p,r,t=map(int,input().split())
p=abs(p-100)
print(f"{p*r*t/100:.2f}")""",
"Unnecessary transformation of input")

add("second_largest", "unknown",
"""a=list(map(int,input().split()))
a.sort()
print(a[-2])""",
"Failure to handle duplicate values")

add("leap_year", "unknown",
"""y=int(input())
print("YES")""",
"Hardcoded incomplete implementation")

add("fibonacci", "unknown",
"""n=int(input())
print(n)""",
"Required algorithm missing")

add("gcd", "unknown",
"""a,b=map(int,input().split())
print(min(a,b))""",
"Incorrect overall algorithm")

add("character_frequency", "unknown",
"""s=input().lower()
target=input().lower()
print(s.count(target))""",
"Incorrect input preprocessing")

add("prime_number", "unknown",
"""n=int(input())
print("YES" if n%2 else "NO")""",
"Incomplete primality algorithm")

add("list_average", "unknown",
"""values=list(map(int,input().split()))
values.sort()
print(f"{values[len(values)//2]:.2f}")""",
"Median-like algorithm instead of mean")

add("palindrome", "unknown",
"""s=input().lower()
print("YES" if s==s[::-1] else "NO")""",
"Case-sensitive requirement ignored")

add("integer_power", "unknown",
"""a,b=map(int,input().split())
print(a*b)""",
"Required exponentiation algorithm missing")


def main():

    seen = set()

    for sample in SUBMISSIONS:

        family = sample["problem_family"]

        assert family in problems

        tree = ast.parse(sample["source_code"])

        key = (family, ast.dump(tree))

        assert key not in seen, "Duplicate submission"

        seen.add(key)

    counts = Counter(
        s["expected_category"]
        for s in SUBMISSIONS
    )

    assert len(SUBMISSIONS) == 70

    assert all(v == 10 for v in counts.values())

    output = ROOT / "validation/submissions/submissions.json"

    output.parent.mkdir(
        parents=True, exist_ok=True
    )

    output.write_text(
        json.dumps(SUBMISSIONS, indent=2)
    )

    print("=" * 60)
    print("VALIDATION SUBMISSIONS PREPARED")
    print("Total submissions:", len(SUBMISSIONS))
    print("Programming problems:",
          len(set(s["problem_family"]
                  for s in SUBMISSIONS)))
    print("Duplicate submissions: 0")

    print("\nCATEGORY DISTRIBUTION")

    for category, count in counts.items():
        print(category, ":", count)

    print("\nSaved to:", output)


if __name__ == "__main__":
    main()
