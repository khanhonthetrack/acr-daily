"""The F0 recording queue (the user, 2 Dec 2026: "Do fully language by language. Start with french. Then japanese,
then polish and then whatever order. Just do it until you get error from the API key"). Jobs: lines of QUEUE (each
record.py's arguments), done in order, one at a time, each marked in DONE; an empty queue is waited on (a language's
text is still being prepared) until a line END. Azure refusing the key (its month used up): QUOTA written, all stops."""
import os
import subprocess
import sys
import time

HERE = r'D:\ACR-Daily-intl\tools\commentary'
Q = sys.argv[1]
QUEUE, DONE, LOG, QUOTA = (os.path.join(Q, n) for n in ('queue.txt', 'done.txt', 'record.log', 'QUOTA'))


def lines(p):
    try:
        with open(p, encoding='utf-8') as f:
            return [x.strip() for x in f if x.strip() and not x.startswith('#')]
    except OSError:
        return []


while True:
    done = lines(DONE)
    todo = [x for x in lines(QUEUE) if x not in done]
    if not todo:
        time.sleep(60)
        continue
    job = todo[0]
    if job == 'END':
        break
    with open(LOG, 'a', encoding='utf-8') as log:
        log.write('\n=== %s  record.py %s\n' % (time.strftime('%d %b %H:%M'), job))
        log.flush()
        r = subprocess.run([sys.executable, '-u', os.path.join(HERE, 'record.py')] + job.split(), cwd=HERE, stdout=log,
                           stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONIOENCODING='utf-8'))
        log.write('=== %s  exit %d\n' % (time.strftime('%d %b %H:%M'), r.returncode))
    with open(LOG, encoding='utf-8') as f:
        f.seek(max(0, os.path.getsize(LOG) - 4000))
        tail = f.read()
    if 'AZURE QUOTA' in tail:
        with open(QUOTA, 'w', encoding='utf-8') as f:
            f.write('%s %s\n' % (time.strftime('%d %b %H:%M'), job))
        break
    with open(DONE, 'a', encoding='utf-8') as f:
        f.write(job + '\n')
    if r.returncode != 0:                 # (another failure: the next job, this one said in the log)
        time.sleep(30)
