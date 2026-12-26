"""Step 1 only. Standard library and the reviewed R2 signer, no X token."""
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r2_probe import lookup_puts, require, REPO

ENABLED = False


def main():
    if not ENABLED:
        raise SystemExit('LOCKED')
    try:
        env = os.environ
        require(env['GITHUB_REPOSITORY'] == REPO and env['GITHUB_REF'] == 'refs/heads/main'
                and env['GITHUB_ACTOR'] == env['GITHUB_TRIGGERING_ACTOR'] == REPO.split('/')[0]
                and env['GITHUB_EVENT_NAME'] == 'workflow_dispatch' and env['GITHUB_RUN_ATTEMPT'] == '1'
                and env['GITHUB_SHA'] == env['APPROVED_SHA'] and env.get('RUNNER_DEBUG') != '1'
                and env['MEASURE'] == 'approve-one-lookup' and 'CARDRADAR_X_BEARER_TOKEN' not in env)
        puts = lookup_puts(env, 900)
        path = Path(env['RUNNER_TEMP'])/'lookup-puts.json'
        with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), 'w') as out:
            json.dump(puts, out)
    except Exception:
        raise SystemExit('STOP signer. Do not retry.') from None


if __name__ == '__main__':
    main()
