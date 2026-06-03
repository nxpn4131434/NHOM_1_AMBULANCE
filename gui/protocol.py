"""
KT_ROBOT UART Protocol
Command builders and response parsers for STM32 Bluepill communication.

Protocol:
  GUI  → STM32: text command terminated by \n
  STM32 → GUI:  text response terminated by \r\n
"""

# ─── Command Builders ───────────────────────────────────────────────────────

def cmd_ping():
    return "PING\n"

def cmd_motor(direction):
    """direction: FORWARD, BACKWARD, LEFT, RIGHT, STOP"""
    return f"MOTOR {direction.upper()}\n"

def cmd_led_power(state):
    """state: ON or OFF"""
    return f"LED_POWER {state.upper()}\n"

def cmd_led_mode(state):
    """state: ON or OFF"""
    return f"LED_MODE {state.upper()}\n"

def cmd_read_ultra():
    return "READ ULTRA\n"

def cmd_read_enc():
    return "READ ENC\n"

def cmd_read_enc_raw():
    return "READ ENC_RAW\n"

def cmd_read_limit():
    return "READ LIMIT\n"

def cmd_read_limit_raw():
    return "READ LIMIT_RAW\n"

def cmd_read_all():
    return "READ ALL\n"

def cmd_rst_enc():
    return "RST ENC\n"


# ─── Response Parser ────────────────────────────────────────────────────────

def parse_response(line):
    """
    Parse a response line from STM32.

    Returns dict with:
      'type': 'OK' | 'PONG' | 'ULTRA' | 'ENC' | 'LIMIT' | 'ALL'
              | 'LIMIT_STOP' | 'ERROR' | 'BOOT' | 'UNKNOWN'
      + relevant data fields

    Examples:
      "PONG"                → {'type': 'PONG'}
      "OK"                  → {'type': 'OK'}
      "LIMIT_STOP"          → {'type': 'LIMIT_STOP'}
      "ULTRA F:25 B:40"     → {'type': 'ULTRA', 'front': 25, 'back': 40}
      "ENC E1:120 E2:-35"   → {'type': 'ENC', 'enc1': 120, 'enc2': -35}
      "LIMIT L1:0 L2:1 L3:0"→ {'type': 'LIMIT', 'l1': 0, 'l2': 1, 'l3': 0}
      "ALL F:25 B:40 ..."   → {'type': 'ALL', 'front': 25, ...}
    """
    line = line.strip()

    if not line:
        return {'type': 'UNKNOWN', 'raw': ''}

    if line == "PONG":
        return {'type': 'PONG'}

    if line == "OK":
        return {'type': 'OK'}

    if line == "LIMIT_STOP":
        return {'type': 'LIMIT_STOP'}

    if line.startswith("ERR"):
        return {'type': 'ERROR', 'message': line}

    if line.startswith("KT_ROBOT boot"):
        return {'type': 'BOOT', 'message': line}

    if line.startswith("ULTRA "):
        return _parse_ultra(line[6:])

    if line.startswith("ENC_RAW "):
        return _parse_enc_raw(line[8:])

    if line.startswith("ENC "):
        return _parse_enc(line[4:])

    if line.startswith("LIMIT "):
        return _parse_limit(line[6:])

    if line.startswith("ALL "):
        return _parse_all(line[4:])

    return {'type': 'UNKNOWN', 'raw': line}


def _parse_kv(text):
    """Parse 'K1:V1 K2:V2 ...' into dict {'K1': 'V1', 'K2': 'V2', ...}"""
    result = {}
    for token in text.split():
        if ':' in token:
            k, v = token.split(':', 1)
            result[k] = v
    return result


def _safe_int(val, default=-1):
    try:
        return int(val)
    except (ValueError, TypeError):
        return default


def _parse_ultra(text):
    kv = _parse_kv(text)
    return {
        'type': 'ULTRA',
        'front': _safe_int(kv.get('F')),
        'back': _safe_int(kv.get('B')),
    }


def _parse_enc(text):
    kv = _parse_kv(text)
    return {
        'type': 'ENC',
        'enc1': _safe_int(kv.get('E1')),
        'enc2': _safe_int(kv.get('E2')),
    }


def _parse_enc_raw(text):
    kv = _parse_kv(text)
    return {
        'type': 'ENC_RAW',
        'e1a': _safe_int(kv.get('E1A')),
        'e1b': _safe_int(kv.get('E1B')),
        'e2a': _safe_int(kv.get('E2A')),
        'e2b': _safe_int(kv.get('E2B')),
    }


def _parse_limit(text):
    kv = _parse_kv(text)
    return {
        'type': 'LIMIT',
        'l1': _safe_int(kv.get('L1')),
        'l2': _safe_int(kv.get('L2')),
        'l3': _safe_int(kv.get('L3')),
    }


def _parse_all(text):
    kv = _parse_kv(text)
    return {
        'type': 'ALL',
        'front': _safe_int(kv.get('F')),
        'back': _safe_int(kv.get('B')),
        'enc1': _safe_int(kv.get('E1')),
        'enc2': _safe_int(kv.get('E2')),
        'l1': _safe_int(kv.get('L1')),
        'l2': _safe_int(kv.get('L2')),
        'l3': _safe_int(kv.get('L3')),
    }
