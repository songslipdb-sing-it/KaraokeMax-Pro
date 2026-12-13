#!/usr/bin/env python3
# KaraokeMax Pro — SongSlipDB helper
# Copyright (C) 2026 SongSlipDB Digital Platforms Inc.
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License version 3 as published
# by the Free Software Foundation.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
# or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License
# (the LICENSE file) for more details.
#
# Additional term (GPL v3 section 7e): no rights are granted to use the
# names "KaraokeMax Pro" and "SongSlipDB" or their logos.

"""
ssdb_helper.py — KaraokeMax Pro bridge to the SongSlipDB web API.

Called via subprocess by KaraokeMax Pro, exactly as before. Since V2.5 it
NO LONGER connects to MySQL: every action is an HTTPS request to
    https://www.songslipdb.com/kmapi.php
so port 3306 can be closed on the router and no database password ships
inside the app. Only the Python standard library is used (urllib + ssl),
so mysql.connector is no longer needed in the bundled interpreter.

The command-line interface is unchanged so every existing call site in
KaraokeMax keeps working. The user_id / username arguments are still
accepted but ignored — the server works out which DJ (and which tables)
from the sign-in token, so one DJ's copy can never touch another's data.

Environment (set by KaraokeMax's _run_helper):
  SSDB_TOKEN           sign-in token returned by `login`
  SSDB_API_URL         API address (defaults to the live site)
  SSDB_HTTP_TIMEOUT    seconds to wait for the server
  SSDB_LOGIN_PASSWORD  password for `login` when argv password is "-"
                       (keeps the password off the process command line)

Usage:
  python ssdb_helper.py login                     <email> <password|->
  python ssdb_helper.py logout
  python ssdb_helper.py update_status             <user_id> <online|offline>
  python ssdb_helper.py set_location              <user_id> <lat> <lon> [radius_m]
  python ssdb_helper.py clear_location            <user_id>
  python ssdb_helper.py get_location              <user_id>
  python ssdb_helper.py fetch                     <user_id> <username>
  python ssdb_helper.py delete                    <user_id> <username> <request_id>
  python ssdb_helper.py update                    <user_id> <username> <request_id> <json_fields>
  python ssdb_helper.py fetch_ticker              <user_id> [username]
  python ssdb_helper.py update_ticker             <user_id> <message>
  python ssdb_helper.py fetch_errors              <user_id> <username>
  python ssdb_helper.py fix_and_dismiss           <user_id> <username> <song_id> <error_id> <artist> <title> <disc> <track_no>
  python ssdb_helper.py dismiss_error             <user_id> <username> <error_id>
  python ssdb_helper.py insert_library_batch      <user_id> <username> <json_file_path>
  python ssdb_helper.py update_track_by_filepath  <user_id> <username> <filepath> <artist> <title> <disc> <track_no>
  python ssdb_helper.py delete_track_by_filepath  <user_id> <username> <filepath>
  python ssdb_helper.py rename_and_update_track   <user_id> <username> <old_filepath> <new_filepath> <artist> <title> <disc> <track_no>
  python ssdb_helper.py clear_karaoke_tracks      <user_id> <username>

Output: a single line of JSON on stdout.
"""

import os
import sys
import json
import traceback

DEFAULT_API_URL = 'https://www.songslipdb.com/kmapi.php'
CLIENT_NAME     = 'KaraokeMaxPro'


def out(data: dict):
    print(json.dumps(data), flush=True)
    sys.exit(0)


def respond_error(msg: str):
    out({'success': False, 'error': msg})


def _api_url() -> str:
    return (os.environ.get('SSDB_API_URL') or DEFAULT_API_URL).strip()


def _timeout() -> float:
    try:
        return max(3.0, float(os.environ.get('SSDB_HTTP_TIMEOUT', '12')))
    except ValueError:
        return 12.0


def api(action: str, payload: dict = None, need_token: bool = True) -> dict:
    """
    POST {"action": action, ...payload} to the API and return the JSON
    reply as a dict. Never raises — network and server problems come back
    as {'success': False, 'error': ...} so the app shows a clean message.
    A rejected/expired sign-in comes back with 'auth': False.
    """
    try:
        import ssl
        import urllib.request
        import urllib.error
    except Exception as e:
        return {
            'success': False,
            'error': (
                'Secure connection support is missing from the bundled '
                f'Python ({e}). Please reinstall KaraokeMax Pro.'
            ),
        }

    body = dict(payload or {})
    body['action'] = action
    data = json.dumps(body).encode('utf-8')

    headers = {
        'Content-Type': 'application/json',
        'Accept':       'application/json',
        'User-Agent':   f'{CLIENT_NAME} ssdb_helper',
    }
    if need_token:
        token = (os.environ.get('SSDB_TOKEN') or '').strip()
        if not token:
            return {
                'success': False, 'auth': False,
                'error': 'Not signed in to SongSlipDB — please sign in first.',
            }
        headers['X-KM-Token'] = token

    req = urllib.request.Request(_api_url(), data=data, headers=headers, method='POST')
    ctx = ssl.create_default_context()

    try:
        with urllib.request.urlopen(req, timeout=_timeout(), context=ctx) as resp:
            raw = resp.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        # 4xx/5xx still carry a JSON body explaining what went wrong.
        try:
            raw = e.read().decode('utf-8', 'replace')
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                parsed.setdefault('success', False)
                if e.code == 401:
                    parsed['auth'] = False
                return parsed
        except Exception:
            pass
        result = {'success': False, 'error': f'SongSlipDB server error (HTTP {e.code}).'}
        if e.code == 401:
            result['auth'] = False
        return result
    except urllib.error.URLError as e:
        reason = getattr(e, 'reason', e)
        return {
            'success': False, 'reason': 'connection',
            'error': f'Could not reach SongSlipDB — check your internet connection. ({reason})',
        }
    except Exception as e:
        return {
            'success': False, 'reason': 'connection',
            'error': f'Could not reach SongSlipDB — check your internet connection. ({e})',
        }

    try:
        parsed = json.loads(raw)
    except Exception:
        return {'success': False, 'error': f'Unexpected reply from SongSlipDB: {raw[:120]}'}
    if not isinstance(parsed, dict):
        return {'success': False, 'error': 'Unexpected reply from SongSlipDB.'}
    return parsed


def need(n: int, msg: str):
    if len(sys.argv) < n:
        out({'success': False, 'error': msg})


# =============================================================================
#  Actions
# =============================================================================

def do_login(email: str, password: str):
    if password == '-':
        password = os.environ.get('SSDB_LOGIN_PASSWORD', '')
    r = api('login', {'email': email, 'password': password, 'client': CLIENT_NAME},
            need_token=False)
    if r.get('success'):
        if not r.get('token'):
            out({'success': False, 'reason': 'connection',
                 'error': 'SongSlipDB did not return a session. Please try again.'})
        out({
            'success':  True,
            'user_id':  str(r.get('user_id',  '')),
            'username': str(r.get('username', '')),
            'email':    str(r.get('email',    '')),
            'token':    str(r.get('token',    '')),
        })
    # Pass reason ('email' / 'password' / 'throttled' / 'connection') through.
    out({
        'success': False,
        'reason':  r.get('reason', '') or ('connection' if r.get('error') else ''),
        'error':   r.get('error', ''),
    })


if __name__ == '__main__':
    if len(sys.argv) < 2:
        respond_error('No action specified')

    action = sys.argv[1].lower()
    a      = sys.argv

    try:
        if action == 'login':
            need(4, 'login requires email and password')
            do_login(a[2], a[3])

        elif action == 'logout':
            out(api('logout'))

        elif action == 'update_status':
            need(4, 'update_status requires user_id and status')
            out(api('update_status', {'status': a[3]}))

        elif action == 'set_location':
            need(5, 'set_location requires user_id, lat and lon')
            try:
                lat = float(a[3])
                lon = float(a[4])
            except ValueError:
                respond_error('Latitude and longitude must be numbers.')
            payload = {'lat': lat, 'lon': lon}
            if len(a) > 5 and a[5].strip():
                try:
                    payload['radius'] = int(a[5])
                except ValueError:
                    respond_error('Radius must be a whole number of metres.')
            out(api('set_location', payload))

        elif action == 'clear_location':
            out(api('clear_location'))

        elif action == 'get_location':
            out(api('get_location'))

        elif action == 'fetch':
            need(4, 'fetch requires user_id and username')
            out(api('fetch'))

        elif action == 'delete':
            need(5, 'delete requires user_id, username, request_id')
            out(api('delete', {'request_id': a[4]}))

        elif action == 'update':
            need(6, 'update requires user_id, username, request_id, fields_json')
            try:
                fields = json.loads(a[5])
            except Exception:
                respond_error('fields_json is not valid JSON')
            out(api('update', {'request_id': a[4], 'fields': fields}))

        elif action == 'fetch_ticker':
            need(3, 'fetch_ticker requires user_id')
            out(api('fetch_ticker'))

        elif action == 'update_ticker':
            need(4, 'update_ticker requires user_id and message')
            out(api('update_ticker', {'message': a[3]}))

        elif action == 'fetch_errors':
            need(4, 'missing_args')
            out(api('fetch_errors'))

        elif action == 'fix_and_dismiss':
            need(10, 'missing_args')
            out(api('fix_and_dismiss', {
                'song_id': a[4], 'error_id': a[5],
                'artist': a[6], 'title': a[7], 'disc': a[8], 'track_no': a[9],
            }))

        elif action == 'dismiss_error':
            need(5, 'missing_args')
            out(api('dismiss_error', {'error_id': a[4]}))

        elif action == 'insert_library_batch':
            # Large JSON arrives via a temp file to avoid Windows
            # command-line limits; the file is always deleted after reading.
            need(5, 'missing_args')
            json_file = a[4]
            try:
                with open(json_file, 'r', encoding='utf-8') as fh:
                    tracks = json.load(fh)
            except Exception as e:
                out({'success': False, 'error': f'Could not read batch file: {e}'})
            finally:
                try:
                    os.remove(json_file)
                except Exception:
                    pass
            import datetime
            r = api('insert_library_batch', {
                'tracks': tracks,
                'ts': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            })
            # Per-row failures go to stderr so they also land in the
            # KaraokeMax log viewer, as before.
            for d in (r.get('error_details') or []):
                print(d, file=sys.stderr)
            out(r)

        elif action == 'update_track_by_filepath':
            need(9, 'missing_args')
            out(api('update_track_by_filepath', {
                'filepath': a[4], 'artist': a[5], 'title': a[6],
                'disc': a[7], 'track_no': a[8],
            }))

        elif action == 'delete_track_by_filepath':
            need(5, 'missing_args')
            out(api('delete_track_by_filepath', {'filepath': a[4]}))

        elif action == 'rename_and_update_track':
            need(10, 'missing_args')
            out(api('rename_and_update_track', {
                'old_filepath': a[4], 'new_filepath': a[5],
                'artist': a[6], 'title': a[7], 'disc': a[8], 'track_no': a[9],
            }))

        elif action == 'clear_karaoke_tracks':
            need(4, 'missing_args')
            out(api('clear_karaoke_tracks'))

        else:
            respond_error(f'Unknown action: {action}')

    except SystemExit:
        raise
    except Exception as e:
        traceback.print_exc(file=sys.stderr)
        respond_error(f'Unhandled exception: {e}')
