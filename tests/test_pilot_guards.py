import os
import subprocess
import sys


def test_provider_stage_requires_its_own_explicit_acknowledgment(tmp_path):
    result=subprocess.run([sys.executable,'-m','scripts.approved_pilot','--stage','market','--approved-stage','facts',
        '--database-url-env','MISSING_PILOT_DSN','--output',str(tmp_path/'out.json')],capture_output=True,text=True)
    assert result.returncode==2 and 'exact stage' in result.stderr
    assert not (tmp_path/'out.json').exists()


def test_pilot_refuses_nonisolated_or_nonpostgres_database_before_connecting(tmp_path):
    for value in ('sqlite:///market_pilot_example','postgresql://localhost/personal_db'):
        result=subprocess.run([sys.executable,'-m','scripts.approved_pilot','--stage','init',
            '--database-url-env','PILOT_GUARD_DSN','--output',str(tmp_path/'out.json')],
            env={**os.environ,'PILOT_GUARD_DSN':value},capture_output=True,text=True)
        assert result.returncode==2 and 'NEW market_pilot_' in result.stderr
        assert not (tmp_path/'out.json').exists()
