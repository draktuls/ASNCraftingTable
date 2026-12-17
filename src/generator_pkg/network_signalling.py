"""Offline ASN.1 codecs and example catalog for UMTS network signalling."""
from dataclasses import dataclass
from functools import cache
import hashlib
from importlib import import_module
from pathlib import Path

from asn1_value import parse_value_content, split_assignment
from generator_pkg.profiles import PROFILES


@dataclass(frozen=True)
class Protocol:
    package: str
    module: str
    container: str
    encoding: str
    specification: str


PROTOCOLS = {
    name.lower(): Protocol(name, f'{name}-PDU-Descriptions', f'{name}-PDU', 'aper', f'3GPP TS {standard}')
    for name, standard in (('RANAP', '25.413'), ('NBAP', '25.433'), ('RNSAP', '25.423'),
                           ('HNBAP', '25.469'), ('RUA', '25.468'))
}
PROTOCOLS['map'] = Protocol('TCAP_MAP', 'TCAP-MAP-Messages', 'TCAP-MAP-Message', 'ber',
                            '3GPP TS 29.002 and ITU-T Q.773')
CONTAINER_PROTOCOLS = {spec.container: name for name, spec in PROTOCOLS.items()}
EXAMPLE_ROOT = Path('examples/network')
INDEX = Path('reference/network/index.json')


def example_protocol(path, product):
    """Use the protocol folder of a shipped ASN.1 value to select its codec."""
    try:
        parts = path.resolve().relative_to(product / EXAMPLE_ROOT).parts
    except ValueError:
        return None
    return parts[0] if parts and parts[0] in PROTOCOLS else None


@cache
def namespaces(protocol):
    spec = import_module(f'pycrate_asn1dir.{PROTOCOLS[protocol].package}')
    return {space._name_: space for space in vars(spec).values() if hasattr(space, '_type_')}


def resolve_type(protocol, name, module=None):
    spaces = namespaces(protocol)
    matches = [(key, getattr(space, name.replace('-', '_'))) for key, space in spaces.items()
               if (module is None or module == key) and name in space._type_]
    if not matches:
        raise ValueError(f'Unknown {protocol.upper()} ASN.1 type {module + "." if module else ""}{name}')
    if len(matches) != 1:
        raise ValueError(f'Type {name} is ambiguous in {protocol.upper()}; select --module explicitly')
    module, obj = matches[0]
    if obj._param:
        raise ValueError(f'{name} is parameterized; select a concrete message type')
    return module, obj


def _wire(obj, encoding, data=None):
    from pycrate_asn1rt.codecs import ASN1CodecPER
    from pycrate_core.charpy import Charpy

    aligned, depth = ASN1CodecPER.ALIGNED, len(ASN1CodecPER._off)
    try:
        if data is None:
            return obj.to_aper() if encoding == 'aper' else obj.to_ber()
        char = Charpy(data)
        if encoding == 'aper':
            obj.from_aper(char)
        else:
            obj.from_ber(char)
        if char.len_bit():
            raise ValueError(f'Trailing data after the {encoding.upper()} value: {char.len_bit()} bits')
        if encoding == 'aper' and obj.to_aper() != data:
            raise ValueError('Input differs from its APER re-encoding (padding or noncanonical encoding)')
    finally:
        ASN1CodecPER.ALIGNED = aligned
        del ASN1CodecPER._off[depth:]


def _type_label(reference):
    return reference[-1] if isinstance(reference, tuple) else reference


def _map_message(body):
    names = set()
    for kind, component in body.get('components', ()):
        if kind == 'basicROS':
            kind, component = component
        if kind == 'invoke':
            field = component.get('argument')
        elif kind in ('returnResult', 'returnResultNotLast'):
            field = component.get('result', {}).get('result')
        elif kind == 'returnError':
            field = component.get('parameter')
        else:
            field = None
        if field:
            names.add(_type_label(field[0]))
    return ','.join(sorted(names)) or None


def _message(protocol, obj):
    if obj._name != PROTOCOLS[protocol].container:
        return obj._name
    _, envelope = obj.get_val()
    if protocol == 'map':
        return _map_message(envelope)
    return _type_label(envelope['value'][0]) if isinstance(envelope, dict) and 'value' in envelope else None


def encode(text, protocol, name=None, module=None):
    text, name, module = split_assignment(text, name, module)
    module, obj = resolve_type(protocol, name, module)
    parse_value_content(obj, text)
    encoding = PROTOCOLS[protocol].encoding
    data = _wire(obj, encoding)
    return data, {'type': name, 'module': module, 'protocol': protocol, 'encoding': encoding,
                  'engine': 'pycrate', 'message': _message(protocol, obj), 'bits': len(data) * 8,
                  'bytes': len(data), 'padding_bits': 0, 'hex': data.hex()}


def decode(data, protocol, name, module=None):
    module, obj = resolve_type(protocol, name, module)
    _wire(obj, PROTOCOLS[protocol].encoding, data)
    return f'value {module}.{name} ::= {obj.to_asn1()}\n'


def _audit_ie_table(payload, body, field):
    """Check top-level IE presence and table selection in released fixtures."""
    item = payload._cont[field]._cont
    definition = item._cont['id']._const_tab.get_val()
    definitions = definition.root + (definition.ext or [])
    type_field, value_field = ('Value', 'value') if field == 'protocolIEs' else ('Extension', 'extensionValue')
    items = body.get(field, ())
    ids = {ie['id'] for ie in items}
    mandatory = {entry['id'] for entry in definitions if entry.get('presence') == 'mandatory'}
    if missing := mandatory - ids:
        raise ValueError(f'{payload._name} lacks mandatory {field} IDs {sorted(missing)}')
    if len(ids) != len(items):
        raise ValueError(f'{payload._name} repeats a {field} ID')
    for ie in items:
        reference = item._cont[value_field]._get_val_obj(ie[value_field][0])
        if not any(row['id'] == ie['id'] and row['criticality'] == ie['criticality']
                   and row[type_field]._typeref == reference._typeref and row[type_field].TYPE == reference.TYPE
                   for row in definitions):
            raise ValueError(f'{payload._name} has a type or criticality mismatch for {field} ID {ie["id"]}')


def example_record(product, path):
    relative = Path(path).relative_to(EXAMPLE_ROOT)
    protocol, container, category, message, profile, filename = relative.parts
    spec = PROTOCOLS[protocol]
    if container != spec.container or profile not in PROFILES or relative.suffix != '.asn1':
        raise ValueError(f'Invalid network example path {path}')
    text = (product / path).read_text(encoding='utf-8-sig')
    data, meta = encode(text, protocol, container, spec.module)
    if meta['message'] != message:
        raise ValueError(f'{path} contains {meta["message"]}, expected {message}')
    canonical = decode(data, protocol, container, spec.module)
    rebuilt, result = encode(canonical, protocol, container, spec.module)
    if (rebuilt, result['message']) != (data, message):
        raise ValueError(f'{path} changed on the ASN.1 and wire round trip')
    if protocol != 'map':
        _, obj = resolve_type(protocol, container, spec.module)
        choice, envelope = obj.get_val()
        reference, body = envelope['value']
        payload = obj._cont[choice]._cont['value']._get_val_obj(reference)
        mode = envelope.get('procedureID', {}).get('ddMode')
        if category in ('fdd', 'tdd') and mode in ('fdd', 'tdd') and mode != category:
            raise ValueError(f'{path} uses {mode} in the {category} category')
        if category in ('cs', 'ps'):
            for entry in body.get('protocolIEs', ()):
                type_name, value = entry['value']
                if _type_label(type_name) == 'CN-DomainIndicator' and value != category + '-domain':
                    raise ValueError(f'{path} uses {value} in the {category} category')
        for field in ('protocolIEs', 'protocolExtensions'):
            if field in payload._cont:
                _audit_ie_table(payload, body, field)
    meta.pop('hex')
    return dict(meta, category=category, container=container, profile=profile, path=Path(path).as_posix(),
                variant=Path(filename).stem, sha256=hashlib.sha256(data).hexdigest())
