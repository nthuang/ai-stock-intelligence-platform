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
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4
from sqlalchemy import create_engine,text
from backend.migrations import upgrade
from backend.agents.checkpointing import setup,execute


def main():
    url=os.environ.get('TEST_DATABASE_URL','')
    if not url.startswith('postgresql'):
        raise SystemExit('Set TEST_DATABASE_URL to a disposable PostgreSQL database')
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
            subprocess.run(['node','scripts/check_research_resume.cjs'],check=True,timeout=90,
                env={**env,'TEST_BASE_URL':address,'TEST_RESEARCH_KEY':key,'TEST_RESEARCH_ID':initial.research_id})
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
