import hashlib
import json
import os
import re
import subprocess
from pathlib import Path


def run(*args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs).strip()


requested = os.environ.get('REQUESTED_VERSION', 'latest')
if requested == 'latest':
    tag = run('gh', 'api', 'repos/telegramdesktop/tdesktop/releases/latest', '--jq', '.tag_name')
else:
    tag = requested
if not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+(?:\.[0-9]+)?', tag):
    raise SystemExit('Expected a stable Telegram version tag.')

api_id = os.environ.get('TG_API_ID', '')
api_hash = os.environ.get('TG_API_HASH', '')
production = bool(api_id and api_hash)
if api_id or api_hash:
    if not re.fullmatch(r'[1-9][0-9]*', api_id) or not re.fullmatch(r'[a-fA-F0-9]{32}', api_hash):
        raise SystemExit('Set both TELEGRAM_API_ID and TELEGRAM_API_HASH repository secrets.')

patch = Path('patches/local-message-filter.patch').resolve()
suffix = hashlib.sha256(patch.read_bytes()).hexdigest()[:12]
release_tag = tag + '-filter-' + suffix
already_built = subprocess.run(['gh','release','view',release_tag,'--repo',os.environ['GITHUB_REPOSITORY']], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
build = not already_built
if os.environ.get('GITHUB_EVENT_NAME') == 'schedule' and not production:
    build = False

run('git','clone','--depth','1','--branch',tag,'https://github.com/telegramdesktop/tdesktop.git','source')
upstream_sha = run('git','rev-parse','HEAD',cwd='source')
run('git','apply','--check',str(patch),cwd='source')
run('git','apply',str(patch),cwd='source')
run('git','diff','--check',cwd='source')

with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as out:
    for key, value in {'tag':tag,'upstream_sha':upstream_sha,'release_tag':release_tag,'build':str(build).lower(),'production':str(production).lower()}.items():
        out.write(key+'='+value+'\n')
with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as out:
    out.write('Upstream: '+tag+' (`'+upstream_sha+'`). Patch applies cleanly.\n\n')
    mode = 'Debug compilation only; add your Telegram API secrets to build a usable personal Release'
    if production:
        mode = 'personal Release; full Debug is optional'
        if os.environ.get('FULL_DEBUG') == 'true':
            mode += ' and requested for this run'
    out.write('Mode: ' + mode + '.\n')
    if not build:
        out.write('Windows build skipped: already released, or scheduled build lacks API credentials.\n')
