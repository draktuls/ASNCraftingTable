"""Corpus paths, coverage, and codec validation for the UMTS RRC examples."""
import hashlib
from functools import cache
from pathlib import Path

from asn1_value import encode_value, parse_value
from generator_pkg.downlink import INTERNODE, message_types, release_containers, wrap_payload
from generator_pkg.example_paths import reference_path
from generator_pkg.profiles import PROFILES, information_block_types
from generator_pkg.release_schema import SCHEMAS, default_engine, namespaces

RRC_ROOT = Path('examples')
RRC_INDEX = reference_path(RRC_ROOT / 'rrc-index.json')
CATEGORIES = ('common', 'fdd', 'tdd', 'mixed')
TRANSPARENT_TYPES = ('HandoverToUTRANCommand', 'InterRATHandoverInfo',
                     'RRC-FailureInfo', 'System-Information-Container')
DUAL_MODE_TYPES = ('RRCConnectionSetup', 'CellUpdateConfirm', 'CellUpdateConfirm-CCCH',
                   'RadioBearerSetup', 'RadioBearerReconfiguration', 'RadioBearerRelease',
                   'PhysicalChannelReconfiguration', 'TransportChannelReconfiguration',
                   'MeasurementControl', 'MeasurementReport', 'HandoverToUTRANCommand')


@cache
def release_messages(release):
    groups = {channel: set(message_types(channel, schema_release=release))
              for channel in release_containers(release)}
    plain = namespaces(release)['PDU-definitions']._type_
    groups['transparent'] = set(TRANSPARENT_TYPES).intersection(plain)
    groups['bcch'] = information_block_types(release)
    if release == 'r19':
        groups['codec'] = {'NumberOfTransportBlocks'}
    return groups


def example_release(path, product):
    """Infer the release of an input under the public examples tree."""
    try:
        release, standard, channel, duplex, _, profile, _ = path.resolve().relative_to(product / RRC_ROOT).parts
    except ValueError:
        return None
    if standard == 'umts' and release in SCHEMAS and duplex in CATEGORIES and profile in PROFILES:
        if channel in ('transparent', 'bcch', 'codec') or channel in release_containers(release):
            return release
    return None


def container_example_path(payload_path, container):
    payload_path = Path(payload_path)
    message_folder = payload_path.parent.parent
    return (message_folder.with_name(container) / payload_path.parent.name
            / f'{message_folder.name}--{payload_path.name}')


def container_examples(rows):
    """List complete PDUs as ASN.1 inputs while keeping their payload index entries."""
    for row in rows:
        if 'pdu_path' not in row:
            continue
        size = (row['pdu_bits'] + 7) // 8
        container = row['container']
        path = row['pdu_path']
        example = {key: row[key] for key in ('release', 'channel', 'duplex', 'profile', 'container',
                                             'message_choice', 'encoders_match', 'applicability_notes')}
        example.update(kind='container', type=container,
                       module='Internode-definitions' if container in INTERNODE else 'Class-definitions',
                       path=path, variant=Path(path).stem, bits=row['pdu_bits'], bytes=size,
                       padding_bits=size * 8 - row['pdu_bits'],
                       sha256=row['pdu_sha256'], payload_type=row['type'], payload_path=row['path'])
        if 'rrc_release' in row:
            example['rrc_release'] = row['rrc_release']
        yield example


def verify_container_example(text, row):
    release = row['release']
    data, meta = encode_value(text, row['container'], engine=default_engine(release), schema_release=release,
                              rrc_release=row.get('rrc_release'))
    if (meta['bits'], hashlib.sha256(data).hexdigest()) != (row['pdu_bits'], row['pdu_sha256']):
        raise ValueError(f'Container example differs from its reference PDU: {row["pdu_path"]}')


def rrc_example_encoding(product, relative, *, include_wire=False):
    relative = Path(relative)
    parts = relative.relative_to(RRC_ROOT).parts
    if len(parts) != 7 or parts[1] != 'umts':
        raise ValueError(f'Invalid UMTS RRC example path: {relative.as_posix()}')
    release, _, channel, duplex, type_name, profile, filename = parts
    if release not in SCHEMAS or duplex not in CATEGORIES or profile not in PROFILES or relative.suffix != '.asn1':
        raise ValueError(f'Invalid RRC example path: {relative.as_posix()}')
    if type_name not in release_messages(release).get(channel, ()):
        raise ValueError(f'{type_name} is not a {release.upper()} {channel} message')
    container = release_containers(release).get(channel)

    text = (product / relative).read_text(encoding='utf-8-sig')
    setup_release = None
    if release == 'r19' and type_name == 'RRCConnectionSetup':
        _, setup = parse_value(text, type_name)
        if setup.get_val()[0] != 'r3':
            setup_release = 'r19'
    data, payload = encode_value(text, type_name, engine=default_engine(release), rrc_release=setup_release,
                                 schema_release=release)
    result = {
        'release': release, 'type': type_name, 'module': payload['module'], 'container': container, 'channel': channel,
        'duplex': duplex, 'profile': profile,
        'variant': Path(filename).stem, 'path': relative.as_posix(), 'bits': payload['bits'],
        'bytes': len(data), 'padding_bits': payload['padding_bits'],
        'sha256': hashlib.sha256(data).hexdigest(), 'encoders_match': payload.get('match'),
        'applicability_notes': [],
    }
    if include_wire:
        result['wire'] = data
    if container is not None:
        companion = container_example_path(relative, container)
        options = {}
        # Some worked PDUs include explicit synthetic integrity fields. Keep
        # those fields while rebuilding the envelope from the editable payload.
        if channel in ('ul-dcch', 'dl-dcch') and (product / companion).is_file():
            notation = (product / companion).read_text(encoding='utf-8-sig')
            if 'integrityCheckInfo' in notation:
                _, outer = parse_value(notation, container, schema_release=release)
                integrity = outer.get_val().get('integrityCheckInfo')
                if integrity:
                    options['integrity_mac'] = integrity['messageAuthenticationCode'][0].to_bytes(4, 'big')
                    options['integrity_sequence'] = integrity['rrc-MessageSequenceNumber']
        pdu, wrapped, _ = wrap_payload(data, type_name, channel, payload['bits'], rrc_release=setup_release,
                                       schema_release=release, **options)
        result.update(message_choice=wrapped['message_choice'], pdu_bits=wrapped['bits'],
                      pdu_sha256=hashlib.sha256(pdu).hexdigest(), pdu_path=companion.as_posix())
        if include_wire:
            result['pdu_wire'] = pdu
    if setup_release is not None:
        result['rrc_release'] = setup_release
    return result
