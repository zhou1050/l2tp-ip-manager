"""Exercise account prompts on a real controlling terminal with heredoc-like stdin."""
import os
from pathlib import Path
import pty
import re
import select
import signal
import sys
import time

source = (Path(__file__).resolve().parents[1] / 'sh.sh').read_text(encoding='utf-8')
prompt = re.search(r'(def prompt\(label, secret=False\):.*?)(?=\ndef password)', source, re.S).group(1)
code = "import getpass\n" + prompt + "\nassert prompt('USER:') == 'fixture'\nassert prompt('PASS:', True) == 'fixture-secret'\nprint('TTY_PROMPTS_OK')\n"
pid, fd = pty.fork()
if pid == 0:
    os.close(0)
    os.open('/dev/null', os.O_RDONLY)
    os.execv(sys.executable, [sys.executable, '-c', code])
output = b''
sent_user = sent_password = False
try:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if not select.select([fd], [], [], .2)[0]:
            continue
        try:
            part = os.read(fd, 4096)
        except OSError:
            break
        if not part:
            break
        output += part
        if b'USER:' in output and not sent_user:
            os.write(fd, b'fixture\n')
            sent_user = True
        if b'PASS:' in output and not sent_password:
            os.write(fd, b'fixture-secret\n')
            sent_password = True
        if b'TTY_PROMPTS_OK' in output:
            break
    assert b'TTY_PROMPTS_OK' in output, output.decode(errors='replace')
    print('Username and hidden password prompts passed on a real TTY')
finally:
    os.close(fd)
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    os.waitpid(pid, 0)
