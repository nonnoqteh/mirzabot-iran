"""Local-only fixtures for shared 3X-UI hosts. Never contact live services."""
from pathlib import Path
import socket
import subprocess
import unittest

import connect


LIB = (Path(__file__).resolve().parents[1] / 'official.sh').read_text().split('mirza_official() (')[0]
FIXTURES = r'''
mirza_existing() { [[ "$scenario" != existing ]]; }
mirza_panel_present() { [[ "$scenario" == native ]]; }
mirza_listeners() {
    case "$scenario" in
        busy) printf '0050\n01BB\n0CEA\n' ;;
        tunnel) echo 4A89 ;;
        error) return 1 ;;
        *) printf '20FB\n0830\n' ;;
    esac
}
mirza_containers() {
    case "$scenario" in
        docker) echo 'ghcr.io/mhsanaei/3x-ui:latest 0.0.0.0:8443->443/tcp, [::]:443->2053/tcp' ;;
        panel) echo '3x-ui 127.0.0.1:8443->443/tcp, [::]:443->443/udp' ;;
        range) echo 'example [::]:440-450->1040-1050/tcp' ;;
        unavailable) return 1 ;;
    esac
}
dpkg-query() {
    echo 'config-files nginx'
    echo 'installed mysql-client'
    if [[ "$scenario" == packages ]]; then
        echo 'installed mysql-server-8.0'
        echo 'installed nginx-core'
    fi
}
'''


class HostChecks(unittest.TestCase):
    def probe(self, scenario, mode='report', answer=''):
        res = subprocess.run(['bash','-euo','pipefail','-c',
                              LIB+FIXTURES+'\nscenario=$1\nmirza_host_check "$2"',
                              'test',scenario,mode], input=answer, text=True,
                             capture_output=True,timeout=5)
        return res.returncode,res.stdout+res.stderr

    def test_dedicated_host(self):
        code,out=self.probe('clean','install')
        self.assertEqual(code,0,out)
        self.assertIn('No common 3X-UI markers',out)
        self.assertNotIn('[WARN]',out)

    def test_shared_report_never_prompts(self):
        for name in ('native','panel'):
            code,out=self.probe(name)
            self.assertEqual(code,0,out)
            self.assertIn('3X-UI',out)
            self.assertNotIn('ghcr.io',out)

    def test_shared_install_and_resume_require_opt_in(self):
        for mode in ('install','resume'):
            for answer in ('','\n','n\n','invalid\n'):
                self.assertNotEqual(self.probe('native',mode,answer)[0],0)
            self.assertEqual(self.probe('panel',mode,'yes\n')[0],0)

    def test_all_blockers_reported(self):
        code,out=self.probe('busy','install','y\n')
        self.assertNotEqual(code,0)
        for port in (80,443,3306):
            self.assertIn(f'[BLOCK] TCP {port} in use',out)

    def test_docker_host_port(self):
        code,out=self.probe('docker')
        self.assertNotEqual(code,0)
        self.assertIn('[BLOCK] TCP 443',out)

    def test_published_range(self):
        code,out=self.probe('range')
        self.assertNotEqual(code,0)
        self.assertIn('[BLOCK] TCP 443',out)

    def test_real_listener_detection(self):
        for family,host in [(socket.AF_INET,'127.0.0.1'),(socket.AF_INET6,'::1')]:
            with self.subTest(host=host), socket.socket(family) as server:
                try:
                    server.bind((host,0))
                except OSError:
                    if family == socket.AF_INET6:
                        self.skipTest('No IPv6 loopback')
                    raise
                server.listen()
                lines=subprocess.check_output(['bash','-c',LIB+'\nmirza_listeners'],text=True)
                self.assertIn(f'{server.getsockname()[1]:04X}',lines.splitlines())

    def test_non_listening_conflicting_packages(self):
        code,out=self.probe('packages')
        self.assertNotEqual(code,0)
        self.assertIn('mysql-server-8.0 nginx-core',out)

    def test_missing_information_or_database_blocks(self):
        for name in ('existing','unavailable','error'):
            self.assertNotEqual(self.probe(name)[0],0)

    def test_tunnel_port_is_optional(self):
        code,out=self.probe('tunnel')
        self.assertEqual(code,0,out)
        self.assertIn('[WARN] TCP 19081',out)

    def test_bind_conflict_does_not_stop_listener(self):
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0))
            listener.listen()
            host,port=listener.getsockname()
            with self.assertRaisesRegex(SystemExit,f'TCP 127.0.0.1:{port}'):
                connect.check_bind(host,port)
            with socket.create_connection((host,port),timeout=2):
                listener.accept()[0].close()
