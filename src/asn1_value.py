"""Convert selected live RRC ASN.1 value notation to UPER bytes and back."""
import argparse
import copy
import json
from pathlib import Path
import re
import sys

from generator_pkg import release_schema
from live_schemas import PYCRATE_NAMESPACES

ROOT = Path(__file__).resolve().parents[1]
if not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(ROOT / 'build'))  # Generated schema modules


def resolve_type(name, module=None, *, schema_release='r19', reset=True):
    modules = release_schema.namespaces(schema_release)
    matches = [(key, getattr(space, name.replace('-', '_'))) for key, space in modules.items()
               if (module is None or key == module) and name in space._type_]
    if not matches:
        raise ValueError(f'Unknown {schema_release.upper()} ASN.1 type: {module + "." if module else ""}{name}')
    if len(matches) != 1:
        raise ValueError(f'Type {name} is ambiguous; select --module explicitly')
    module, obj = matches[0]
    if obj._param:
        raise ValueError(f'{name} is parameterized; select a concrete message type')
    if reset:
        obj.reset_val()
    return module, obj


def split_assignment(text, type_name=None, module=None):
    from pycrate_asn1rt.utils import clean_text
    text = clean_text(text).strip()
    # Accept a normal value assignment (sib5 SysInfoType5 ::= {...}), a
    # type-labeled dump (SysInfoType5 ::= {...}), or just a bare value.
    assignment = re.match(
        r'^(?:[a-z][A-Za-z0-9-]*\s+)?'
        r'(?:(?P<module>[A-Za-z][A-Za-z0-9-]*)\.)?'
        r'(?P<type>[A-Z][A-Za-z0-9-]*)\s*::=\s*', text)
    if assignment:
        declared = assignment['type']
        if type_name and type_name != declared:
            raise ValueError(f'Input declares {declared}, but --type selects {type_name}')
        if module and assignment['module'] and module != assignment['module']:
            raise ValueError('Input module conflicts with --module')
        type_name = declared
        module = module or assignment['module']
        text = text[assignment.end():]
    if not type_name:
        raise ValueError('A bare value needs --type, for example --type SysInfoType5')
    return text, type_name, module


def parse_value_content(obj, text):
    remaining = obj.from_asn1(text)
    if remaining.strip():
        raise ValueError(f'Unexpected text after the value: {remaining[:100]!r}')
    # Check completeness and all nested value/size/range constraints too.
    obj.set_val(copy.deepcopy(obj.get_val()))


def parse_value(text, type_name=None, module=None, *, schema_release='r19'):
    text, type_name, module = split_assignment(text, type_name, module)
    module, obj = resolve_type(type_name, module, schema_release=schema_release)
    parse_value_content(obj, text)
    return module, obj


def _contained_uper_octets(node, value):
    if node.TYPE == 'SEQUENCE':
        return {key: _contained_uper_octets(node._cont[key], item) for key, item in value.items()}
    if node.TYPE == 'OCTET STRING' and isinstance(value, tuple):
        type_ref, contents = value
        return node._get_val_obj(type_ref).to_uper(contents)
    return value


def _native_cer(obj):
    value = obj.get_val()
    if obj._name == 'System-Information-Container':
        from pycrate_asn1rt.codecs import ASN1CodecBER as ber

        # Preserve the embedded UPER octets. Indefinite constructed lengths
        # and short fragments also work with the bundled Windows BER decoder.
        previous = ber.ENC_LLONG, ber.ENC_LUNDEF, ber.ENC_OSTR_FRAG
        try:
            ber.ENC_LLONG, ber.ENC_LUNDEF, ber.ENC_OSTR_FRAG = 0, True, 127
            return obj.to_ber(_contained_uper_octets(obj, value))
        finally:
            ber.ENC_LLONG, ber.ENC_LUNDEF, ber.ENC_OSTR_FRAG = previous
            obj.set_val(value)
    path = ('v370NonCriticalExtensions', 'v380NonCriticalExtensions',
            'v3a0NonCriticalExtensions', 'laterNonCriticalExtensions',
            'v4b0NonCriticalExtensions', 'v590NonCriticalExtensions',
            'v5c0NonCriticalExtensions', 'v690NonCriticalExtensions',
            'ueCapabilityInformation-v690ext', 'ueCapabilityContainer')
    if obj._name == 'UL-DCCH-Message' and value['message'][0] == 'ueCapabilityInformation':
        path = ('message', 'ueCapabilityInformation', *path)
    elif obj._name != 'UECapabilityInformation':
        return obj.to_cer()

    from pycrate_asn1rt.err import ASN1Err
    try:
        type_ref, contents = obj.get_val_at(path)
    except ASN1Err:
        return obj.to_cer()
    if not isinstance(type_ref, str):
        return obj.to_cer()

    # asn1c treats this field as an opaque BIT STRING. Preserve its embedded
    # UPER bytes when transferring the surrounding value as CER.
    packed = obj.get_at((*path, type_ref)).to_uper(contents)
    try:
        obj.set_val_at(path, (int.from_bytes(packed, 'big'), len(packed) * 8))
        return obj.to_cer()
    finally:
        obj.set_val(value)


def encode_value(text, type_name=None, module=None, engine='pycrate', imsi=None, *,
                 srnc_identity=None, s_rnti=None, u_rnti=None, c_rnti=None,
                 address_u_rnti=None, transaction_id=None, rrc_release=None,
                 dpch_offset_chips=None, cell_identity=None, _setup_validation=True,
                 _transport_validation=True, _include_trace=False, _parsed_value=None,
                 schema_release='r19'):
    if engine not in ('pycrate', 'asn1c', 'compare'):
        raise ValueError(f'Unknown UPER encoder: {engine}')
    multistandard = schema_release in PYCRATE_NAMESPACES
    if multistandard and engine != 'pycrate':
        raise ValueError('Only UMTS Release 19 supports asn1c comparison')
    if schema_release != 'r19':
        if engine != 'pycrate':
            raise ValueError('Historical schemas use PyCrate. The asn1c comparison codec uses Release 19.')
        if rrc_release is not None:
            raise ValueError('Use either --schema-release or the Release 19 compatibility option --rrc-release')
    identity = {}
    if imsi is not None:
        from generator_pkg.identity import validate_imsi
        validate_imsi(imsi)
    from generator_pkg.identity import normalize_rntis
    rntis = normalize_rntis(srnc_identity=srnc_identity, s_rnti=s_rnti,
                            u_rnti=u_rnti, c_rnti=c_rnti, address_u_rnti=address_u_rnti)
    if _parsed_value is None:
        module, obj = parse_value(text, type_name, module, schema_release=schema_release)
    else:
        parsed_module, obj = _parsed_value
        if type_name and obj._name != type_name:
            raise ValueError(f'Parsed value is {obj._name}, not {type_name}')
        if module and parsed_module != module:
            raise ValueError('Parsed value module conflicts with --module')
        module = parsed_module
    historical = rrc_release in release_schema.STANDARDS
    if multistandard and (rrc_release is not None or any(x is not None for x in
            (dpch_offset_chips, cell_identity, imsi, srnc_identity, s_rnti, u_rnti,
             c_rnti, address_u_rnti, transaction_id))):
        raise ValueError('UMTS compatibility options cannot be used with LTE, NB-IoT, or NR schemas')
    if ((rrc_release is not None and not historical)
            or dpch_offset_chips is not None or cell_identity is not None):
        from generator_pkg.setup import with_setup_options
        changed, info = with_setup_options(obj, obj.get_val(), rrc_release, dpch_offset_chips, cell_identity)
        obj.set_val(changed)
        identity.update(info)
    if imsi is not None:
        from generator_pkg.identity import with_imsi
        changed, info = with_imsi(obj, obj.get_val(), imsi)
        obj.set_val(changed)
        identity.update(info)
    if rntis:
        from generator_pkg.identity import with_rntis
        changed, info = with_rntis(obj, obj.get_val(), **rntis)
        obj.set_val(changed)
        identity.update(info)
    if transaction_id is not None:
        from generator_pkg.identity import with_transaction_id
        changed, info = with_transaction_id(obj, obj.get_val(), transaction_id)
        obj.set_val(changed)
        identity.update(info)
    data = obj.to_uper()
    trace = obj._to_per_ws()  # Meaningful length, before outer octet padding.
    bits = trace.get_bl()
    if data != (trace.to_bytes() or b'\0'):
        raise ValueError('PyCrate normal and traced encoders disagree')
    result = {'module': module, 'type': obj._name, 'encoding': 'UPER',
              'engine': engine, 'bits': bits, 'bytes': len(data),
              'padding_bits': len(data) * 8 - bits, 'hex': data.hex()}
    if _include_trace and engine == 'pycrate':
        # Keep the trace sourced from Pycrate's structured UPER writer.  It
        # retains the actual bit-level components, unlike byte-level diffs.
        from uper_trace import field_trace
        try:
            result['fields'] = field_trace(obj, bits, trace)
        except Exception:
            if multistandard:
                raise
            result['fields'] = []
    elif _include_trace:
        result['fields'] = []
    result.update(identity)
    if schema_release != 'r19':
        result['schema_release'] = schema_release
        return data, result
    if historical:
        result.update(rrc_release=rrc_release, rrc_release_converted=False,
                      rrc_release_audit=release_schema.validate(rrc_release, module, obj._name, obj.get_val(), data, bits))
    if _setup_validation:
        from generator_pkg.r3 import validate_setup
        audit = validate_setup(obj._name, obj.get_val(), data, bits, rrc_release)
        if audit is not None:
            result.setdefault('rrc_release_audit', {}).update(audit)
    if _transport_validation:
        from generator_pkg.transport import validate_transport_config
        audit = validate_transport_config(obj._name, obj.get_val())
        if audit is not None:
            result['transport_config_audit'] = audit
    from generator_pkg.setup import timing_diagnostics
    timing = timing_diagnostics(obj._name, obj.get_val())
    if timing is not None:
        result['rrc_setup_timing'] = timing
    if engine in ('asn1c', 'compare'):
        # The previous comparison's C bridge has the SIB5 dependency types.
        # Text parsing still uses PyCrate; UPER is independently encoded by C.
        from generator_pkg.bridge import Bridge
        reference, refbits = Bridge().encode(obj._name, _native_cer(obj))
        if historical and (reference != data or refbits != bits):
            raise ValueError('Native UPER differs from the verified historical encoding')
        if engine == 'compare':
            result['match'] = data == reference and bits == refbits
            if not result['match']:
                raise ValueError(f'UPER mismatch: PyCrate={data.hex()} ({bits} bits), '
                                 f'asn1c={reference.hex()} ({refbits} bits)')
        else:
            data, bits = reference, refbits
            result.update(bits=bits, bytes=len(data), padding_bits=len(data) * 8 - bits,
                          hex=data.hex())
    return data, result


def decode_object(data, type_name, module=None, *, schema_release='r19'):
    from pycrate_core.charpy import Charpy
    module, obj = resolve_type(type_name, module, schema_release=schema_release)
    char = Charpy(data)
    obj.from_uper(char)
    if char.len_bit():
        raise ValueError(f'Trailing data after the UPER value: {char.len_bit()} bits')
    # A complete UPER encoding has zero padding in its final octet.
    if obj.to_uper() != data:
        raise ValueError('Input differs from its re-encoding (padding or noncanonical encoding)')
    return module, obj


def decode_value(data, type_name, module=None, *, rrc_release=None, schema_release='r19'):
    if schema_release != 'r19' and rrc_release is not None:
        raise ValueError('Use either --schema-release or the Release 19 compatibility option --rrc-release')
    module, obj = decode_object(data, type_name, module, schema_release=schema_release)
    if rrc_release is not None:
        if rrc_release not in release_schema.STANDARDS:
            raise ValueError('The optional decode compatibility check accepts r11 or r14')
        release_schema.validate(rrc_release, module, type_name, obj.get_val(), data, obj._to_per_ws().get_bl())
    return f'value {module}.{obj._name} ::= {obj.to_asn1()}\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('encode', 'decode'):
        cmd = commands.add_parser(command)
        cmd.add_argument('input', type=Path, help='ASN.1 value text' if command == 'encode' else 'Raw UPER file')
        cmd.add_argument('-o', '--output', type=Path, required=command == 'encode',
                         help='Output file (decode defaults to printing the text)')
        cmd.add_argument('--type', dest='type_name', required=command == 'decode',
                         help='ASN.1 type, e.g. SysInfoType5; inferred from a text assignment')
        cmd.add_argument('--module', help='ASN.1 module, e.g. InformationElements')
        if command == 'decode':
            cmd.add_argument('--rrc-release', choices=release_schema.STANDARDS)
        if command == 'encode':
            cmd.add_argument('--imsi', help='Set InitialUE-Identity to this 6..15 digit IMSI; preserve leading zeros')
            from generator_pkg.identity import add_rnti_arguments
            add_rnti_arguments(cmd)
            from generator_pkg.setup import add_setup_arguments
            add_setup_arguments(cmd)
            cmd.add_argument('--engine', choices=['pycrate', 'asn1c', 'compare'], default='pycrate',
                             help='UPER encoder; asn1c/compare support the types in codec_bridge.c')
    args = parser.parse_args(argv)
    if args.output and args.input.resolve() == args.output.resolve():
        parser.error('Input and output must be different files')
    try:
        if args.command == 'encode':
            from generator_pkg.identity import rnti_options
            from generator_pkg.setup import setup_options
            data, result = encode_value(args.input.read_text(encoding='utf-8-sig'),
                                        args.type_name, args.module, args.engine, args.imsi,
                                        **rnti_options(args), **setup_options(args))
            # No output is written until parsing, validation and comparison pass.
            args.output.write_bytes(data)
            print(json.dumps(result))
        else:
            text = decode_value(args.input.read_bytes(), args.type_name, args.module, rrc_release=args.rrc_release)
            if args.output:
                args.output.write_text(text, encoding='utf-8')
            else:
                print(text, end='')
    except Exception as error:
        parser.exit(2, f'Error: {error}\n')


if __name__ == '__main__':
    main()
