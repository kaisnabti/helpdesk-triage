import sys
from . import triage

if len(sys.argv) < 2:
    print('usage: python -m triage "my laptop will not turn on"')
    sys.exit(1)
r = triage(" ".join(sys.argv[1:]))
print(f"category : {r.category}")
print(f"priority : {r.priority}  (reply due {r.due:%a %d %b %H:%M})")
print(f"why      : {'; '.join(r.reasons)}")
print("first steps:")
for s in r.steps:
    print(f"  - {s}")
print(f"reply    : {r.reply}")
