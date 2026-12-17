"""UMTS channel and internode PDU wrapping and exact payload extraction."""
import copy
from functools import cache
from pathlib import Path

from asn1_value import decode_object, decode_value, encode_value, resolve_type
from generator_pkg.bcch import load_block
from generator_pkg.formats import render, write_outputs
from generator_pkg.release_schema import default_engine, namespaces

CONTAINERS = {'ccch': 'DL-CCCH-Message', 'dcch': 'DL-DCCH-Message',
              'ul-ccch': 'UL-CCCH-Message', 'ul-dcch': 'UL-DCCH-Message',
              'pcch': 'PCCH-Message', 'dl-shcch': 'DL-SHCCH-Message',
              'ul-shcch': 'UL-SHCCH-Message', 'bcch-fach': 'BCCH-FACH-Message',
              'bcch-bch': 'BCCH-BCH-Message', 'bcch-bch2': 'BCCH-BCH2-Message',
              'mcch': 'MCCH-Message', 'msch': 'MSCH-Message',
              'to-target-rnc': 'ToTargetRNC-Container',
              'target-rnc-to-source-rnc': 'TargetRNC-ToSourceRNC-Container'}
CHANNEL_ALIASES = {'dl-ccch': 'ccch', 'dl-dcch': 'dcch'}
INTERNODE = ('ToTargetRNC-Container', 'TargetRNC-ToSourceRNC-Container')
EMBEDDED_DCCH = 'dL-DCCHmessage'


def container_type(channel):
    channel = CHANNEL_ALIASES.get(channel, channel)
    if channel not in CONTAINERS:
        raise ValueError(f'Unknown channel {channel!r}. Choose from {", ".join(CONTAINERS)}')
    return CONTAINERS[channel]


@cache
def _message_paths(container, schema_release):
    def paths(node, path):
        # A PDU-definitions CHOICE is part of the payload. Only descend
        # through choices belonging to the channel envelope.
        module, name = node._typeref.called
        if module.removeprefix(schema_release.upper() + 'Ref-') == 'PDU-definitions':
            yield name, path
        elif node.TYPE == 'CHOICE':
            for label, child in node._cont.items():
                if child._typeref is not None and child.TYPE != 'NULL' and label != 'dummy':
                    yield from paths(child, (*path, label))

    _, outer = resolve_type(container, schema_release=schema_release, reset=False)
    if container in INTERNODE:
        return {('DL-DCCH-Message' if label == EMBEDDED_DCCH else child._typeref.called[1]): (label,)
                for label, child in outer._cont.items()
                if child.TYPE != 'NULL' and (child._typeref is not None or label == EMBEDDED_DCCH)}
    return dict(paths(outer._cont['message'], ()))


def message_types(channel, *, schema_release='r19'):
    """Map payloads to dotted envelope CHOICE paths, or None for a direct payload."""
    paths = _message_paths(container_type(channel), schema_release)
    return {name: '.'.join(path) or None for name, path in paths.items()}


def release_containers(schema_release):
    """Map the canonical example directory names to this release's containers."""
    modules = namespaces(schema_release)
    active = set(modules['Class-definitions']._type_) | set(modules['Internode-definitions']._type_)
    aliases = {short: slug for slug, short in CHANNEL_ALIASES.items()}
    return {aliases.get(channel, channel): name for channel, name in CONTAINERS.items() if name in active}


def assignment(type_name, value, *, schema_release='r19'):
    module, obj = resolve_type(type_name, schema_release=schema_release)
    obj.set_val(copy.deepcopy(value))
    return f'message {module}.{type_name} ::= {obj.to_asn1()}\n'


def wrap_payload(data, type_name, channel, bits=None, engine=None,
                 integrity_mac=None, integrity_sequence=None, imsi=None, transaction_id=None,
                 rrc_release=None, dpch_offset_chips=None, cell_identity=None, *, schema_release='r19', **rntis):
    from generator_pkg.identity import normalize_rntis
    engine = default_engine(schema_release) if engine is None else engine
    rntis = normalize_rntis(**rntis)
    override = (imsi is not None or bool(rntis) or any(v is not None for v in
                (transaction_id, rrc_release, dpch_offset_chips, cell_identity)))
    if imsi is not None:
        from generator_pkg.identity import validate_imsi
        validate_imsi(imsi)
        if container_type(channel) != 'DL-CCCH-Message':
            raise ValueError('--imsi is supported by the CCCH wrapper; DCCH payloads do not use this override')
    container = container_type(channel)
    choices = _message_paths(container, schema_release)
    if type_name not in choices:
        raise ValueError(f'{type_name} is not a payload of {container}; '
                         f'accepted types: {", ".join(choices)}')
    # Decode the basic production and discard only its outer octet padding.
    # Concatenating the original bytes would insert padding into the PDU.
    module, payload = decode_object(data, type_name, schema_release=schema_release)
    payload_text = f'value {module}.{type_name} ::= {payload.to_asn1()}\n' if engine != 'pycrate' or override else None
    if engine == 'pycrate':
        encoded, payload_result = data, {'bits': payload._to_per_ws().get_bl()}
    else:
        encoded, payload_result = encode_value(payload_text, engine=engine, _setup_validation=False,
                                               _transport_validation=False, schema_release=schema_release)
    if encoded != data or (bits is not None and bits != payload_result['bits']):
        raise ValueError('Source bytes/meaningful bit count do not match the decoded payload')
    source_identity = {}
    if override:
        source_identity = {'source_payload_bits': payload_result['bits'], 'source_payload_hex': data.hex()}
        data, payload_result = encode_value(payload_text, engine=engine, imsi=imsi,
                                            transaction_id=transaction_id, rrc_release=rrc_release,
                                            dpch_offset_chips=dpch_offset_chips, cell_identity=cell_identity,
                                            schema_release=schema_release, **rntis)
        _, payload = decode_object(data, type_name, schema_release=schema_release)
    path = choices[type_name]
    message = data if path == (EMBEDDED_DCCH,) else copy.deepcopy(payload.get_val())
    for label in reversed(path):
        message = (label, message)
    value = message if container in INTERNODE else {'message': message}
    if (integrity_mac is None) != (integrity_sequence is None):
        raise ValueError('--integrity-mac and --integrity-sequence must be supplied together')
    if integrity_mac is not None:
        if 'integrityCheckInfo' not in resolve_type(container, schema_release=schema_release, reset=False)[1]._cont:
            raise ValueError(f'{container} does not carry integrityCheckInfo')
        if not isinstance(integrity_mac, bytes) or len(integrity_mac) != 4:
            raise ValueError('Integrity MAC must be exactly four bytes (eight hex digits)')
        if not isinstance(integrity_sequence, int) or not 0 <= integrity_sequence <= 15:
            raise ValueError('Integrity message sequence number must be 0..15')
        value['integrityCheckInfo'] = {
            'messageAuthenticationCode': (int.from_bytes(integrity_mac, 'big'), 32),
            'rrc-MessageSequenceNumber': integrity_sequence}
    text = assignment(container, value, schema_release=schema_release)
    wrapped, result = encode_value(text, engine=engine, rrc_release=rrc_release, schema_release=schema_release)
    result.update(channel=container.removesuffix('-Message'), message_choice='.'.join(path) or None,
                  payload_type=type_name, payload_bits=payload_result['bits'],
                  payload_bytes=len(data), payload_hex=data.hex(),
                  integrity_present=integrity_mac is not None,
                  integrity_mac_computed=False)
    if override:
        result.update(source_identity)
        for key in ('imsi', 'imsi_fields', 'imsi_overridden', 'rnti_overrides', 'rnti_values',
                    'rnti_fields', 'rnti_overridden', 'transaction_id', 'transaction_id_fields', 'transaction_id_overridden',
                    'rrc_release', 'rrc_release_converted', 'dpch_offset_chips', 'default_dpch_offset_ie',
                    'first_rl_frame_offset_ie', 'cell_identity'):
            if key in payload_result:
                result[key] = payload_result[key]
    if integrity_mac is not None:
        result.update(integrity_mac=integrity_mac.hex(), integrity_sequence=integrity_sequence)
    extracted, check, _ = unwrap_payload(wrapped, channel, engine=engine, schema_release=schema_release)
    if extracted != data or check['bits'] != payload_result['bits']:
        raise ValueError(f'{container} wrapper changed its payload')
    result['payload_round_trip'] = True
    return wrapped, result, text


def wrap_file(path, channel, type_name=None, input_format='auto', bits=None,
              engine=None, integrity_mac=None, integrity_sequence=None, imsi=None, transaction_id=None,
              rrc_release=None, dpch_offset_chips=None, cell_identity=None, *, schema_release='r19', **rntis):
    engine = default_engine(schema_release) if engine is None else engine
    data, source_bits, type_name, validation = load_block(path, type_name, input_format, bits, engine,
                                                        setup_validation=False, transport_validation=False,
                                                        schema_release=schema_release)
    wrapped, result, text = wrap_payload(data, type_name, channel, source_bits, engine,
                                         integrity_mac, integrity_sequence, imsi, transaction_id,
                                         rrc_release, dpch_offset_chips, cell_identity,
                                         schema_release=schema_release, **rntis)
    result.update(input=str(path), source_loading=validation,
                  source_validation=f'canonical {schema_release.upper()} payload decoded; bytes and meaningful length verified')
    return wrapped, result, text


def unwrap_payload(data, channel, bits=None, engine=None, *, schema_release='r19'):
    engine = default_engine(schema_release) if engine is None else engine
    container = container_type(channel)
    choices = _message_paths(container, schema_release)
    module, outer = decode_object(data, container, schema_release=schema_release)
    value = copy.deepcopy(outer.get_val())
    payload = value if container in INTERNODE else value['message']
    path = ()
    by_path = {branch: name for name, branch in choices.items()}
    while path not in by_path:
        label, payload = payload
        path += (label,)
        if not any(branch[:len(path)] == path for branch in by_path):
            raise ValueError(f'{container} choice {".".join(path)} is reserved; it has no payload')
    type_name = by_path[path]
    if engine == 'pycrate':
        outer_bits = outer._to_per_ws().get_bl()
    else:
        text = f'value {module}.{container} ::= {outer.to_asn1()}\n'
        _, outer_result = encode_value(text, engine=engine, _setup_validation=False, _transport_validation=False,
                                       schema_release=schema_release)
        outer_bits = outer_result['bits']
    if bits is not None and bits != outer_bits:
        raise ValueError(f'Meaningful bit count does not match the decoded {container} PDU')
    if path == (EMBEDDED_DCCH,):
        payload_text = decode_value(payload, type_name, schema_release=schema_release)
    else:
        payload_text = assignment(type_name, payload, schema_release=schema_release)
    extracted, result = encode_value(payload_text, engine=engine, _setup_validation=False, _transport_validation=False,
                                     schema_release=schema_release)
    result.update(extracted_from=container, container_bits=outer_bits,
                  channel=container.removesuffix('-Message'), message_choice='.'.join(path) or None,
                  integrity_present='integrityCheckInfo' in value)
    if 'integrityCheckInfo' in value:
        info = value['integrityCheckInfo']
        result.update(integrity_mac=f'{info["messageAuthenticationCode"][0]:08x}',
                      integrity_sequence=info['rrc-MessageSequenceNumber'],
                      integrity_mac_verified=False)
    return extracted, result, payload_text


def unwrap_file(path, channel, input_format='auto', bits=None, engine=None, *, schema_release='r19'):
    engine = default_engine(schema_release) if engine is None else engine
    data, source_bits, _, _ = load_block(path, container_type(channel), input_format, bits, engine,
                                        setup_validation=False, transport_validation=False,
                                        schema_release=schema_release)
    return unwrap_payload(data, channel, source_bits, engine, schema_release=schema_release)


def write_downlink(folder, data, result, text, name='message', source=None, *, asn1_folder=None):
    """All representations describe a single PDU, with meaningful bit metadata."""
    folder = Path(folder)
    asn1_folder = folder if asn1_folder is None else Path(asn1_folder)
    stem = result['type']
    asn1_output = asn1_folder / (stem + '.asn1')
    if source is not None:
        suffixes = ('.bin', '.hex', '.uint8.h', '.uchar.h', '.list.py', '.bytes.py', '.json')
        outputs = {(folder / (stem + suffix)).resolve() for suffix in suffixes}
        if Path(source).resolve() in outputs | {asn1_output.resolve()}:
            raise ValueError('The output directory would overwrite the input; choose another directory')
    # Validate all output options before creating any files.
    render(data, result['bits'], name)
    write_outputs(folder, stem, data, result, name)
    asn1_folder.mkdir(parents=True, exist_ok=True)
    asn1_output.write_text(text, encoding='utf-8')
