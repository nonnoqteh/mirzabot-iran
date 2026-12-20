"""Strict import of the single transport supported by the wizard."""
import json
import re
import uuid
from urllib.parse import urlsplit, parse_qsl


def convert(uri):
    u = urlsplit(uri.strip())
    pairs = parse_qsl(u.query,keep_blank_values=True,strict_parsing=True)
    q = dict(pairs)
    if len(q)!=len(pairs) or u.scheme!='vless' or not u.hostname or not u.port or u.password:
        raise ValueError('Invalid endpoint')
    if (q.get('type'),q.get('security'),q.get('encryption','none'))!=('xhttp','reality','none'):
        raise ValueError('Only VLESS XHTTP REALITY is supported')
    if q.get('flow') or not q.get('sni') or not q.get('pbk'):
        raise ValueError('Check flow, sni and pbk')
    if not re.fullmatch(r'(?:[0-9a-fA-F]{2}){0,8}',q.get('sid','')):
        raise ValueError('Invalid short ID')
    extra=json.loads(q.get('extra','{}'))
    if not isinstance(extra,dict):
        raise ValueError('Invalid extra')
    x={'path':q.get('path','/'),'host':q.get('host',''),
       'mode':q.get('mode',extra.get('mode','auto')),'extra':extra}
    reality={'serverName':q['sni'],'fingerprint':q.get('fp','chrome'),
             'publicKey':q['pbk'],'shortId':q.get('sid',''),'spiderX':q.get('spx','/')}
    peer={'address':u.hostname,'port':u.port,
          'users':[{'id':str(uuid.UUID(u.username or '')),'encryption':'none'}]}
    return {'log':{'loglevel':'warning'},
            'inbounds':[{'listen':'127.0.0.1','port':1080,'protocol':'socks',
                         'settings':{'auth':'noauth','udp':False}}],
            'outbounds':[{'protocol':'vless','settings':{'vnext':[peer]},
                          'streamSettings':{'network':'xhttp','security':'reality',
                                            'realitySettings':reality,'xhttpSettings':x}}]}
