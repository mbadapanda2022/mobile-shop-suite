#!/usr/bin/env python
"""
Keep-alive pinger for the Render free tier + Supabase free tier.

Why this exists
---------------
Two independent things go to sleep on free plans:

  1. Render free web service  -> sleeps after 15 min with no traffic.
  2. Supabase free project    -> pauses after ~7 days with no activity.

Neither can be prevented from inside the app: a sleeping process cannot
wake itself. Only an external request can. So something outside Render has
to hit the site on a schedule.

`/health/` is the right endpoint: it is public (no login), and it runs a
real `SELECT` against Postgres, so a single request wakes BOTH services.

Usage
-----
    python keepalive.py https://your-app.onrender.com
    python keepalive.py https://your-app.onrender.com --interval 600

For a one-shot check (what a cron job would run):

    python keepalive.py https://your-app.onrender.com --once

Exit code is 0 when the ping succeeded, 1 otherwise, so cron-job.org,
UptimeRobot, GitHub Actions and friends can alert on failure.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request


def ping(base_url, timeout=45):
    """Hit /health/ once. Returns (ok, detail)."""
    url = base_url.rstrip('/') + '/health/'
    started = time.time()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            body = resp.read().decode('utf-8', 'replace')
            elapsed = time.time() - started
            try:
                payload = json.loads(body)
            except ValueError:
                payload = {'raw': body[:200]}
            ok = resp.status == 200 and payload.get('status') == 'ok'
            return ok, {
                'status': resp.status,
                'elapsed_s': round(elapsed, 2),
                'payload': payload,
            }
    except urllib.error.HTTPError as exc:
        return False, {'status': exc.code, 'error': f'HTTP {exc.code}'}
    except Exception as exc:
        return False, {'error': f'{type(exc).__name__}: {exc}'}


def main():
    parser = argparse.ArgumentParser(description='Ping /health/ to keep Render + Supabase awake.')
    parser.add_argument('base_url', help='e.g. https://your-app.onrender.com')
    parser.add_argument('--once', action='store_true', help='Single ping, then exit.')
    parser.add_argument('--interval', type=int, default=600,
                        help='Seconds between pings in loop mode (default 600 = 10 min).')
    args = parser.parse_args()

    if args.once:
        ok, detail = ping(args.base_url)
        print(json.dumps({'ok': ok, **detail}, indent=2))
        return 0 if ok else 1

    print(f'Pinging {args.base_url}/health/ every {args.interval}s. Ctrl+C to stop.')
    failures = 0
    while True:
        ok, detail = ping(args.base_url)
        stamp = time.strftime('%Y-%m-%d %H:%M:%S')
        if ok:
            failures = 0
            print(f'[{stamp}] OK  {detail["elapsed_s"]}s  db={detail["payload"].get("database")}')
        else:
            failures += 1
            print(f'[{stamp}] FAIL ({failures} in a row)  {detail}')
        sys.stdout.flush()
        time.sleep(args.interval)


if __name__ == '__main__':
    sys.exit(main())
