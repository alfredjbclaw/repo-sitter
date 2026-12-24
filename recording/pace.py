import sys, time, re
ANSI = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]')
MAXC = int(sys.argv[1]) if len(sys.argv) > 1 else 180
for raw in sys.stdin:
    line = raw.rstrip('\n').replace('\r', '')
    if 'Pseudo-terminal' in line or line.startswith('Connection to '):
        continue
    plain = ANSI.sub('', line)
    if len(plain) > MAXC:
        line = plain[:MAXC - 1] + '…'
    sys.stdout.write(line + '\r\n'); sys.stdout.flush()
    p = ANSI.sub('', line).strip()
    if p.startswith('=='):
        time.sleep(1.3)
    elif 'DENIED' in p or 'sha256_match' in p or 'CLOSED' in p or p.startswith('Same URL') or p.startswith('Without enforcement'):
        time.sleep(0.45)
    else:
        time.sleep(0.06)
