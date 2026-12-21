"""Exercise the actual Bash preflight with local command doubles."""
from pathlib import Path
import subprocess
import unittest


SCRIPT = (Path(__file__).resolve().parents[1] / 'official.sh').read_text()
DOUBLES = r'''
timeout() { shift; "$@"; }
getent() { [[ "$case_id" != dns || "$2" != github.com ]]; }
curl() {
    echo "request ${!#}" >&2
    case "$case_id" in
        denied) echo 403 ;;
        timeout) return 28 ;;
        cert) return 60 ;;
        *) echo 200 ;;
    esac
}
apt-get() {
    [[ "$*" == *" update --error-on=any "* ]] || exit 99
    echo "APT invocation" >&2
    [[ "$case_id" != apt ]]
}
'''


class NetworkTests(unittest.TestCase):
    def probe(self, scenario):
        functions = SCRIPT.split('mirza_official() (')[0]
        proc = subprocess.run(
            ['bash', '-eu', '-c', functions + DOUBLES + '\ncase_id=$1\nmirza_preflight', 'probe', scenario],
            capture_output=True, text=True, timeout=5)
        return proc.returncode, proc.stdout + proc.stderr

    def test_success_without_direct_telegram(self):
        code, output = self.probe('ok')
        self.assertEqual(code, 0, output)
        self.assertIn('git-upload-pack', output)
        self.assertIn('mirzabot/main/install.sh', output)
        self.assertNotIn('api.telegram.org', output)
        self.assertEqual(output.count('APT invocation'), 1)

    def test_errors_before_apt(self):
        for case, message in [('dns', 'cannot resolve github.com'), ('cert', 'TLS:'),
                              ('timeout', 'curl 28'), ('denied', 'HTTP 403')]:
            with self.subTest(case=case):
                code, output = self.probe(case)
                self.assertEqual(code, 1, output)
                self.assertIn(message, output)
                self.assertNotIn('APT invocation', output)

    def test_repository_failure(self):
        code, output = self.probe('apt')
        self.assertEqual(code, 1, output)
        self.assertIn('[FAIL] APT', output)
        self.assertNotIn('[OK] APT', output)

    def test_network_only_entry_point(self):
        # Replace host detection and the root requirement only inside this test.
        body = SCRIPT.split('mirza_official() (', 1)[1]
        entry = body[body.index('    case "${1:-}"'):body.index('    [[ $EUID')]
        branch = body[body.index('    if [[ ${1:-} == --check'):body.index('    if [[ -e /var/lib/mirza-ir')]
        script = SCRIPT.split('mirza_official() (')[0] + DOUBLES + '\ncase_id=ok\n' + entry + branch + 'exit 88'
        proc = subprocess.run(['bash','-s','--','--check'],input=script,capture_output=True,text=True,timeout=5)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('[OK] APT', proc.stdout)
        self.assertLess(body.index('    mirza_preflight\n    cd /opt'), body.index('apt-get --no-remove'))
