"""Drive the real management menu in a disposable integration container."""
import os
from pathlib import Path
import pty
import select
import shlex
import signal
import sys
import tempfile
import time

script = sys.argv[1]
pid, fd = pty.fork()
if pid == 0:
    os.execvp('bash', ['bash', script, 'menu'])
buffer = b''
transcript = b''


def expect(value):
    global buffer, transcript
    value = value.encode('utf-8')
    deadline = time.monotonic() + 30
    while value not in buffer:
        if time.monotonic() > deadline:
            raise AssertionError('Missing prompt: ' + value.decode() + '\n' + transcript[-3000:].decode(errors='replace'))
        if not select.select([fd], [], [], .1)[0]:
            continue
        try:
            part = os.read(fd, 65536)
        except OSError:
            raise AssertionError('Menu terminated: ' + transcript[-3000:].decode(errors='replace'))
        if not part:
            raise AssertionError('Menu closed')
        transcript += part
        buffer += part
    buffer = buffer.split(value, 1)[1]


def send(value):
    os.write(fd, (value + '\n').encode('utf-8'))


def action(choice, answers=()):
    expect('选择：')
    send(str(choice))
    for prompt, answer in answers:
        expect(prompt)
        send(answer)


def accounts():
    result = {}
    for line in Path('/etc/ppp/chap-secrets').read_text().splitlines():
        fields = shlex.split(line, comments=True)
        if len(fields) >= 4:
            result[fields[0]] = fields
    return result


try:
    action(3, [('账号: ', 'ttyfixture'), ('密码（不回显）: ', 'first-fixture')])
    expect('已处理 1 个账号')
    assert accounts()['ttyfixture'][2] == 'first-fixture'
    action(4, [('账号: ', 'ttyfixture'), ('密码（不回显）: ', 'updated-fixture')])
    expect('已处理 1 个账号')
    assert accounts()['ttyfixture'][2] == 'updated-fixture'
    for state in ('disable', 'enable'):
        action(9, [('输入 enable 启用或 disable 禁用：', state), ('账号: ', 'ttyfixture')])
        expect('已处理 1 个账号')
        assert accounts()['ttyfixture'][1] == ('l2tpd' if state == 'enable' else 'l2tpd-disabled')
    for choice, password in ((6, 'batch-fixture'), (7, 'batch-updated')):
        action(choice, [('账号前缀: ', 'ttybatch'), ('数量: ', '2'), ('密码（不回显）: ', password)])
        expect('已处理 2 个账号')
        assert accounts()['ttybatch1'][2] == accounts()['ttybatch2'][2] == password
    action(18, [('固定出口 IP：', '118.107.221.60'), ('账号: ', 'ttyfixture')])
    expect('已处理 1 个账号')
    action(19, [('账号前缀 [hka]：', 'ttybatch'), ('起始账号序号 [1]：', '1'),
                ('账号数量：', '2'), ('选择分配方式：', '3'),
                ('循环出口 IP（按顺序填写，逗号或空格分隔）：', '118.107.221.60,118.107.221.61'),
                ('断开选中账号的已有连接，让客户端重拨生效？[y/N]：', 'n')])
    expect('已处理 2 个账号')
    action(17, [('账号: ', 'ttyfixture')])
    expect('已请求断开 0 条')
    with tempfile.TemporaryDirectory(prefix='menu-import-') as directory:
        imported = Path(directory) / 'in.tsv'
        imported.write_text('ttyimport\tfixture-password\tenabled\n')
        action(15, [('文件完整路径：', str(imported))])
        expect('已处理 1 个账号')
        exported = Path(directory) / 'out.tsv'
        action(16, [('文件完整路径：', str(exported))])
        expect('已导出')
        expect('（不含密码）')
        assert 'ttyimport' in exported.read_text()
        assert 'fixture-password' not in exported.read_text()
    action(2)
    expect('ttyfixture')
    action(10, [('单账号并发上限（1–253）：', '2')])
    action(11)
    expect('检查发现问题数：0')
    action(12)
    action(5, [('账号: ', 'ttyfixture')])
    expect('已处理 1 个账号')
    assert 'ttyfixture' not in accounts()
    action(8, [('账号前缀: ', 'ttybatch'), ('数量: ', '2')])
    expect('已处理 2 个账号')
    action(5, [('账号: ', 'ttyimport')])
    expect('已处理 1 个账号')
    before = Path('/etc/ppp/chap-secrets').read_bytes()
    action(13)
    expect('账号和密码保留')
    assert Path('/etc/ppp/chap-secrets').read_bytes() == before
    action(14, [('输入 UNINSTALL 继续：', 'cancel')])
    expect('选择：')
    send('1')
    for prompt, answer in [('UDP 拨号端口 [1701]: ', '99999'),
                            ('账号或账号前缀 [user]: ', 'invalidfixture'),
                            ('Password: ', 'install-fixture'),
                            ('批量账号数量 [1]: ', '1'),
                            ('单账号最大同时连接数 [1]: ', '1'),
                            ('内网地址池前缀 [192.168.18]: ', '192.168.18')]:
        expect(prompt)
        send(answer)
    expect('Port must be 1-65535.')
    assert Path('/etc/ppp/chap-secrets').read_bytes() == before
    action('invalid')
    expect('无效选项')
    action(20, [('输入 1100 开启，off 关闭，回车取消：', '1100')])
    expect('已开启 PPP 双向 TCP MSS 上限 1100')
    assert Path('/etc/l2tp-mss.conf').is_file()
    action(20, [('输入 1100 开启，off 关闭，回车取消：', '999')])
    expect('无效 MSS 设置')
    assert Path('/etc/l2tp-mss.conf').is_file()
    action(20, [('输入 1100 开启，off 关闭，回车取消：', '')])
    action(20, [('输入 1100 开启，off 关闭，回车取消：', 'off')])
    expect('已关闭 PPP TCP MSS 上限')
    assert not Path('/etc/l2tp-mss.conf').exists()
    action(0)
    assert b'first-fixture' not in transcript and b'updated-fixture' not in transcript
    assert '非交互运行需要提供参数'.encode() not in transcript
    print('Real TTY menus passed: list/add/modify/delete/batch/state/limit/check/log/import/export/kick/bind/exit')
finally:
    os.close(fd)
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    os.waitpid(pid, 0)
