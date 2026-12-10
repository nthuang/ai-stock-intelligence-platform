"""Browser recovery against disposable schemas in explicitly named TEST_DATABASE_URL."""
import os
os.environ['PYTHON_DOTENV_DISABLED']='1'
os.environ['DATA_MODE']='demo'
os.environ['DEPLOYMENT_MODE']='local'
os.environ['RESEARCH_LLM_ENABLED']='false'
os.environ['NEWS_ENABLED']='false'
os.environ['GROQ_API_KEY']=''
os.environ['TAVILY_API_KEY']=''

import secrets
import json
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen
from urllib.request import Request
from urllib.error import HTTPError
from uuid import uuid4
from sqlalchemy import create_engine,text
from backend.migrations import upgrade
from backend.agents.checkpointing import setup,execute,describe


def main():
    url=os.environ.get('TEST_DATABASE_URL','')
    if not url.startswith('postgresql'):
        raise SystemExit('Set TEST_DATABASE_URL to a disposable PostgreSQL database')
    node_version=subprocess.check_output(['node','--version'],text=True).strip()
    if int(node_version.lstrip('v').split('.')[0])<20:
        raise SystemExit('Recovery browser verification requires Node.js 20 or newer')
    base=create_engine(url)
    app_schema='browser_app_'+uuid4().hex
    graph_schema='browser_graph_'+uuid4().hex
    with base.begin() as c:c.execute(text(f'CREATE SCHEMA "{app_schema}"'))
    scoped_url=base.url.update_query_dict({'options':'-csearch_path='+app_schema})
    engine=create_engine(scoped_url);process=None
    try:
        upgrade(engine);setup(engine,schema=graph_schema)
        initial=execute(engine,{'question':'Analyze Apple momentum','cutoff':'2026-01-03T00:00:00Z'},
                        schema=graph_schema,interrupt_after=['cache_lookup'])
        print('Fixture lifecycle:',initial.lifecycle,'checkpoint:',describe(engine,initial.research_id,schema=graph_schema),flush=True)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        key=secrets.token_urlsafe(24)
        env={**os.environ,'DATABASE_URL':scoped_url.render_as_string(hide_password=False),
             'RESEARCH_API_KEY':key,'RESEARCH_CHECKPOINTS_ENABLED':'true',
             'RESEARCH_CHECKPOINT_SCHEMA':graph_schema}
        with tempfile.TemporaryFile() as log:
            process=subprocess.Popen([sys.executable,'-m','uvicorn','backend.main:app','--host','127.0.0.1','--port',str(port)],
                                     env=env,stdout=log,stderr=log)
            address=f'http://127.0.0.1:{port}'
            # Windows-mounted virtualenv imports can exceed one minute. Keep a bounded
            # wall-clock startup deadline rather than counting network retry attempts.
            startup_deadline=time.monotonic()+180
            while time.monotonic()<startup_deadline:
                try:
                    with urlopen(address+'/health',timeout=1):break
                except OSError:
                    if process.poll() is not None:raise RuntimeError('Isolated API startup failed')
                    time.sleep(.25)
            else:raise RuntimeError('Isolated API startup timeout')
            print('Authentication: ephemeral private key configured; local demo; durable access enabled',flush=True)
            try:
                subprocess.run(['node','scripts/check_research_resume.cjs'],check=True,timeout=90,
                    env={**env,'TEST_BASE_URL':address,'TEST_RESEARCH_KEY':key,'TEST_RESEARCH_ID':initial.research_id})
            finally:
                # Diagnose the API independently AFTER the browser, preserving a cold
                # first lookup (a preflight lookup would hide lazy-import regressions).
                lookup=Request(address+'/research/'+initial.research_id+'/checkpoint',headers={'X-Research-Key':key})
                try:
                    with urlopen(lookup,timeout=10) as response:
                        print('Direct checkpoint HTTP:',response.status,json.load(response),flush=True)
                except HTTPError as response:
                    print('Direct checkpoint HTTP:',response.code,response.read().decode()[:500].replace(key,'[redacted]'),flush=True)
                except OSError as error:
                    print('Direct checkpoint lookup unavailable:',type(error).__name__,flush=True)
                # This isolated server receives no provider credentials. Still redact the
                # test key and DSN before showing relevant server diagnostics.
                log.seek(0)
                output=log.read().decode('utf-8',errors='replace')
                for secret in (key,env['DATABASE_URL']):output=output.replace(secret,'[redacted]')
                print('Isolated API log:\n'+output[-12000:],flush=True)
    finally:
        if process is not None:
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()
        engine.dispose()
        # These random schemas were created by this test; no existing data is touched.
        with base.begin() as c:
            for name in (graph_schema,app_schema):c.execute(text(f'DROP SCHEMA IF EXISTS "{name}" CASCADE'))
        base.dispose()


if __name__=='__main__':main()
