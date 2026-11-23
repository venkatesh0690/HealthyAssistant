"""Boundary checks for the loopback household application."""
import hashlib
import hmac
import re
import secrets
import time

SESSION_SECONDS = 12 * 3600
MONTH = r'[0-9]{4}-(?:0[1-9]|1[0-2])'
STAPLES = {'rice','oats','atta','dal','chana','spinach','carrot','oil','curd','eggs'}


def session_cookie(secret):
    if not isinstance(secret, (bytes, bytearray)):
        secret = str(secret).encode()
    payload = f'{int(time.time()) + SESSION_SECONDS}.{secrets.token_urlsafe(18)}'
    signature = hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()
    return payload + '.' + signature


def valid_cookie(secret, value):
    if not isinstance(value, str) or not isinstance(secret, (bytes, bytearray)):
        return False
    if not re.fullmatch(r'[0-9]{1,12}\.[A-Za-z0-9_-]{24}\.[0-9a-f]{64}', value):
        return False
    payload, signature = value.rsplit('.', 1)
    expected = hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()
    try:
        expires = int(payload.split('.')[0])
    except (ValueError, IndexError):
        return False
    return hmac.compare_digest(signature, expected) and expires > time.time()


def require(condition):
    if not condition:
        raise ValueError('Invalid grocery record')


def finite(value, low, high, integer=False):
    return type(value) in (int, float) and low <= value <= high and (not integer or int(value) == value)


def keys(value, fields):
    return type(value) is dict and set(value) == set(fields.split())


def validate_record(key, value):
    require(isinstance(key, str) and 1 <= len(key) <= 150)
    require('..' not in key and not key.startswith('/') and not key.endswith('/'))
    if isinstance(value, dict):
        require(all(k not in ('__proto__', 'constructor', 'prototype') for k in value))
    if key == 'profile':
        require(keys(value, 'size budget diet habit allergies'))
        require(finite(value['size'], 1, 99, True) and finite(value['budget'], 0, 9999999))
        require(value['diet'] in ['Vegetarian', 'Vegan', 'Omnivore'] and value['habit'] in ['Cook at home', 'Eat vegetables daily'])
        require(type(value['allergies']) is list and len(value['allergies']) <= 3 and all(a in ['egg', 'milk', 'wheat'] for a in value['allergies']))
        return
    kind, *parts = key.split('/')
    if kind=='stock' and len(parts)==1 and parts[0] in STAPLES:
        units={'oil':['ml','L'],'eggs':['pcs']}.get(parts[0],['g','kg'])
        require(keys(value,'entered unit offset') and value['unit'] in units and finite(value['entered'],0,999999) and finite(value['offset'],-1e14,1e14))
        return
    require(parts and re.fullmatch(MONTH,parts[0]))
    if kind=='budget' and len(parts)==1:
        require(finite(value,0,9999999))
    elif kind=='trip' and len(parts)==2 and parts[1] in STAPLES:
        require(keys(value,'count price') and finite(value['count'],0,9999,True) and (value['price'] is None or finite(value['price'],0,99999900,True)))
    elif kind=='plan' and len(parts)==1:
        require(keys(value,'lines original') and finite(value['original'],0,1e14))
        require(type(value['lines']) is dict and set(value['lines'])<=STAPLES)
        for line in value['lines'].values():
            require(keys(line,'count needed edited') and finite(line['count'],0,1e12,True) and finite(line['needed'],0,1e14) and type(line['edited']) is bool)
    else:
        raise ValueError('Unsupported grocery record')
