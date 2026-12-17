"""Encode and decode UMTS RRC and network signalling ASN.1 values."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

from asn1_value import encode_value, decode_value, parse_value, resolve_type
from generator_pkg import PRODUCT_NAME, VERSION
from generator_pkg import network_signalling as network
from generator_pkg.downlink import CHANNEL_ALIASES, CONTAINERS, release_containers
from generator_pkg.formats import FORMATS, render, write_outputs
from generator_pkg.identity import add_rnti_arguments, rnti_options
from generator_pkg.release_schema import SCHEMAS, default_engine
from generator_pkg.rrc_examples import (RRC_INDEX, container_examples, example_release, rrc_example_encoding,
                                        verify_container_example)
from generator_pkg.setup import add_setup_arguments, setup_options

def product_root():
    return Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1] / 'generator'


def _selected_schema(args):
    if args.schema_release:
        return args.schema_release
    if getattr(args, 'rrc_release', None):
        return 'r19'
    return example_release(args.input, product_root()) or 'r19'


def _schema_argument(parser):
    parser.add_argument('--schema-release', choices=SCHEMAS, help='Use the pinned ASN.1 schema for this release')


def _protocol_argument(parser, *, aggregate=False):
    choices = (*network.PROTOCOLS, 'all') if aggregate else tuple(network.PROTOCOLS)
    parser.add_argument('--protocol', choices=choices, help='Select an ASN.1 network signalling protocol')


def _selected_protocol(args):
    protocol = args.protocol or network.example_protocol(args.input, product_root())
    if protocol and (args.schema_release or getattr(args, 'rrc_release', None)):
        raise ValueError('RRC release options only apply to RRC inputs')
    return protocol


def _selected_setup_options(args, schema):
    options = setup_options(args)
    if schema == 'r19' and 'rrc_release' not in options and len(args.input.parts) >= 3:
        type_folder = args.input.parts[-3]
        is_setup = (type_folder == 'RRCConnectionSetup' or
                    (type_folder == 'DL-CCCH-Message' and args.input.name.startswith('RRCConnectionSetup--')))
        if is_setup and example_release(args.input, product_root()) == 'r19':
            options['rrc_release'] = 'r19'
    return options


def main(argv=None):
    parser = argparse.ArgumentParser(description=f'{PRODUCT_NAME}. {__doc__}')
    parser.add_argument('--version', action='version', version=f'{PRODUCT_NAME} {VERSION} / UMTS R3/R11/R14/R19 / PyCrate 0.8.1')
    commands = parser.add_subparsers(dest='command', required=True)
    enc = commands.add_parser('encode', help='ASN.1 value notation -> wire bytes and source arrays')
    enc.add_argument('input', type=Path)
    enc.add_argument('--type', dest='type_name')
    enc.add_argument('--module')
    enc.add_argument('--imsi', help='Set InitialUE-Identity to this 6..15 digit IMSI; preserve leading zeros')
    add_rnti_arguments(enc)
    add_setup_arguments(enc)
    _schema_argument(enc)
    _protocol_argument(enc)
    enc.add_argument('--engine', choices=['pycrate', 'asn1c', 'compare'])
    enc.add_argument('--format', choices=['all', 'raw', *FORMATS], default='all')
    enc.add_argument('-o', '--output', type=Path, help='Write raw UPER bytes to this file')
    enc.add_argument('--out-dir', type=Path, help='Write .bin, .hex, C arrays, Python forms and metadata')
    enc.add_argument('--name', default='message', help='Variable name in C/Python output')
    dec = commands.add_parser('decode', help='Raw wire bytes -> ASN.1 value notation')
    dec.add_argument('input', type=Path)
    dec.add_argument('--type', dest='type_name', required=True)
    dec.add_argument('--module')
    dec.add_argument('--rrc-release', choices=['r11', 'r14'], help='Verify historical wire compatibility')
    _schema_argument(dec)
    _protocol_argument(dec)
    dec.add_argument('-o', '--output', type=Path)
    listing = commands.add_parser('list', help='List the shipped example catalog')
    listing.add_argument('--duplex', choices=['fdd', 'tdd', 'mixed', 'common'])
    listing.add_argument('--profile', choices=['minimal', 'normal', 'extreme'])
    listing.add_argument('--container', choices=[*release_containers('r19'), 'bcch', 'codec', 'transparent', *network.CONTAINER_PROTOCOLS],
                         help='Filter by logical-channel container, internode container, or transparent transport')
    listing.add_argument('--release', choices=SCHEMAS, help='Filter the RRC corpus by schema release')
    listing.add_argument('--kind', choices=['payload', 'container'],
                         help='List standalone payloads or complete ASN.1 container PDUs')
    _protocol_argument(listing, aggregate=True)
    listing.add_argument('--category', help='Filter network examples by category, for example fdd, cs or common')
    listing.add_argument('--type', dest='type_name', help='Filter by ASN.1 type')
    listing.add_argument('--json', action='store_true')
    validate = commands.add_parser('validate', help='Validate a value, or every shipped example')
    validate.add_argument('input', nargs='?', type=Path)
    validate.add_argument('--type', dest='type_name')
    validate.add_argument('--rrc-release', choices=['r3', 'r11', 'r14', 'r19'], help='Schema policy for a single input')
    _schema_argument(validate)
    _protocol_argument(validate, aggregate=True)
    validate.add_argument('--all', action='store_true')
    edit = commands.add_parser('add-srb', help='Add/replace an SRB using an existing DCH in an r3 setup')
    edit.add_argument('input', type=Path)
    edit.add_argument('-o', '--output', type=Path, required=True)
    edit.add_argument('--id', type=int, default=4)
    edit.add_argument('--transport', type=int, default=1)
    edit.add_argument('--mode', choices=['am', 'um', 'tm'], default='am')
    edit.add_argument('--duplex', choices=['fdd', 'tdd'], default='fdd')
    edit.add_argument('--imsi', help='Also set InitialUE-Identity to this IMSI in the edited setup')
    add_rnti_arguments(edit)
    add_setup_arguments(edit)
    rb = commands.add_parser('data-bearer', help='Create RadioBearerSetup for RB5+ using an existing DCH')
    rb.add_argument('-o', '--output', type=Path, required=True)
    rb.add_argument('--id', type=int, default=5)
    rb.add_argument('--logical-id', type=int, default=5)
    rb.add_argument('--transport', type=int, default=1)
    rb.add_argument('--mode', choices=['am', 'um', 'tm'], default='am')
    rb.add_argument('--duplex', choices=['fdd', 'tdd'], default='fdd')
    bcch = commands.add_parser('bcch', help='Wrap an information block in one or more 246-bit BCCH/BCH messages')
    bcch.add_argument('input', type=Path)
    _schema_argument(bcch)
    bcch.add_argument('--rrc-release', choices=['r11', 'r14'], help='Check the complete SIB and each BCCH envelope against the selected release')
    bcch.add_argument('--type', dest='type_name', help='Required for raw input without generator metadata')
    bcch.add_argument('--input-format', choices=['auto', 'asn1', 'binary', 'hex'], default='auto')
    bcch.add_argument('--bits', type=int, help='Meaningful source bits, excluding UPER octet padding')
    bcch.add_argument('--bch', choices=['auto', '1', '2'], default='auto')
    timing = bcch.add_mutually_exclusive_group()
    timing.add_argument('--start-sfn', type=int, help='First even SFN; default 0 (SB3 defaults to 4)')
    timing.add_argument('--sfns', help='Explicit comma-separated SFNs, one per segment')
    timing.add_argument('--schedule', type=Path, help='Use the matching row of generator schedule.json')
    bcch.add_argument('--step', type=int, default=2, help='Segment offset in frames, even 2..32')
    bcch.add_argument('--duplex', choices=['fdd', 'tdd'], default='fdd')
    bcch.add_argument('--mib-period', type=int, default=8, help='MIB repetition: FDD 8; TDD 8/16/32')
    bcch.add_argument('--sb3-period', type=int, default=64, help='SB3 repetition: 8/16/32/64')
    bcch.add_argument('--engine', choices=['pycrate', 'asn1c', 'compare'])
    bcch.add_argument('--format', choices=['all', 'raw', *FORMATS], default='all')
    bcch.add_argument('--out-dir', type=Path, help='Write per-message and combined buffers in all formats')
    bcch.add_argument('--name', default='bcch_messages')
    assemble = commands.add_parser('bcch-reassemble', help='Verify and reassemble a BCCH output manifest')
    assemble.add_argument('manifest', type=Path)
    assemble.add_argument('-o', '--output', type=Path, required=True)
    integrity_channels = ('ccch', 'dcch', 'ul-ccch', 'ul-dcch')
    for channel, container in CONTAINERS.items():
        wrapper = commands.add_parser(channel, help=f'Wrap a payload in {container}',
            aliases=[name for name, target in CHANNEL_ALIASES.items() if target == channel])
        wrapper.add_argument('input', type=Path)
        wrapper.add_argument('--type', dest='type_name', help='Payload type, required for bare/raw input without metadata')
        if channel in ('ccch', 'dcch'):
            add_rnti_arguments(wrapper)
        if channel == 'ccch':
            wrapper.add_argument('--imsi', help='Set the inner message InitialUE-Identity to this 6..15 digit IMSI')
            add_setup_arguments(wrapper)
        else:
            wrapper.add_argument('--rrc-release', choices=['r11', 'r14'], help='Check both payload and PDU against the selected release')
        if channel in integrity_channels:
            wrapper.add_argument('--integrity-mac', help='Caller-computed four-byte MAC, eight hex digits; no MAC is computed here')
            wrapper.add_argument('--integrity-sequence', type=int, help='RRC message sequence number 0..15, used with --integrity-mac')
        _pdu_arguments(wrapper)
    unwrap = commands.add_parser('unwrap', aliases=['downlink-unwrap'], help='Extract the inner payload from an RRC channel PDU')
    unwrap.add_argument('input', type=Path)
    unwrap.add_argument('--channel', choices=[*CONTAINERS, *CHANNEL_ALIASES], required=True)
    _pdu_arguments(unwrap)
    args = parser.parse_args(argv)
    args.command = CHANNEL_ALIASES.get(args.command, args.command)
    try:
        if args.command == 'encode':
            text = args.input.read_text(encoding='utf-8-sig')
            if protocol := _selected_protocol(args):
                if args.engine not in (None, 'pycrate'):
                    raise ValueError('Network signalling uses the PyCrate encoder')
                if args.imsi is not None or rnti_options(args) or setup_options(args):
                    raise ValueError('RRC identity and setup options only apply to RRC inputs')
                data, result = network.encode(text, protocol, args.type_name, args.module)
            else:
                schema = _selected_schema(args)
                data, result = encode_value(text, args.type_name, args.module, args.engine or default_engine(schema),
                                            args.imsi, schema_release=schema, **rnti_options(args),
                                            **_selected_setup_options(args, schema))
            forms = render(data, result['bits'], args.name)
            if args.output:
                if args.output.resolve() == args.input.resolve():
                    raise ValueError('Input and output paths must differ')
                args.output.write_bytes(data)
            if args.out_dir:
                suffixes = ('.bin', '.hex', '.uint8.h', '.uchar.h', '.list.py', '.bytes.py', '.json')
                if any((args.out_dir / (args.input.stem + suffix)).resolve() == args.input.resolve()
                       for suffix in suffixes):
                    raise ValueError('The output directory would overwrite the ASN.1 input; choose another directory')
                write_outputs(args.out_dir, args.input.stem, data, result, args.name)
            if args.format == 'raw':
                if not args.output and not args.out_dir:
                    sys.stdout.buffer.write(data)
            elif args.format == 'all':
                print(json.dumps(result))
                for kind in FORMATS:
                    print(f'\n--- {kind} ---\n{forms[kind]}', end='')
            else:
                print(forms[args.format], end='')
        elif args.command == 'decode':
            data = args.input.read_bytes()
            if protocol := _selected_protocol(args):
                text = network.decode(data, protocol, args.type_name, args.module)
            else:
                text = decode_value(data, args.type_name, args.module, rrc_release=args.rrc_release,
                                    schema_release=_selected_schema(args))
            if args.output:
                if args.output.resolve() == args.input.resolve():
                    raise ValueError('Input and output paths must differ')
                args.output.write_text(text, encoding='utf-8')
            else:
                print(text, end='')
        elif args.command == 'list':
            protocol = args.protocol or network.CONTAINER_PROTOCOLS.get(args.container)
            if protocol:
                _list_network(args, protocol)
                return
            if args.category:
                raise ValueError('--category requires --protocol for network examples; use --duplex for RRC')
            rrc_catalog = json.loads((product_root() / RRC_INDEX).read_text(encoding='utf-8'))
            if args.kind == 'container':
                examples = container_examples(rrc_catalog['examples'])
            else:
                examples = rrc_catalog['examples']
            rows = [r for r in examples if
                    (not args.duplex or r['duplex'] == args.duplex) and
                    (not args.profile or r['profile'] == args.profile) and
                    (not args.container or r.get('channel') == args.container) and
                    (not args.release or r.get('release') == args.release) and
                    (not args.type_name or r['type'] == args.type_name)]
            if args.json:
                print(json.dumps(rows, indent=2))
            else:
                for row in rows:
                    print(f'{row.get("release", ""):3} {row["duplex"]:6} {row["profile"]:7} '
                          f'{row["type"]:26} {row["bits"]:7} bits  {row["path"]}')
        elif args.command == 'validate':
            if args.all:
                if args.rrc_release:
                    raise ValueError('--rrc-release applies to a single setup input')
                if args.protocol:
                    if args.schema_release:
                        raise ValueError('Use --protocol for network signalling or --schema-release for RRC')
                    _validate_network(args.protocol)
                    return
                catalog = json.loads((product_root() / 'reference/catalog.json').read_text(encoding='utf-8'))['examples']
                legacy = catalog if not args.schema_release else []
                for row in legacy:
                    data, result = encode_value((product_root() / row['path']).read_text(encoding='utf-8'), engine='compare')
                    if result['bits'] != row['bits'] or hashlib.sha256(data).hexdigest() != row['sha256']:
                        raise ValueError(f'Changed example: {row["path"]}; update its expected output deliberately')
                rrc_catalog = json.loads((product_root() / RRC_INDEX).read_text(encoding='utf-8'))['examples']
                rows = [r for r in rrc_catalog if not args.schema_release or r['release'] == args.schema_release]
                for row in rows:
                    reference = rrc_example_encoding(product_root(), row['path'])
                    if reference != row:
                        raise ValueError(f'Changed RRC example: {row["path"]}; update its expected output deliberately')
                    if 'pdu_path' in row:
                        text = (product_root() / row['pdu_path']).read_text(encoding='utf-8-sig')
                        verify_container_example(text, row)
                pdu_count = sum('pdu_path' in row for row in rows)
                print(f'PASS: {len(legacy)} legacy fixtures, {len(rows)} RRC payloads and {pdu_count} '
                      'complete PDUs match their release references')
                if not args.schema_release:
                    _validate_network('all')
            elif args.input:
                text = args.input.read_text(encoding='utf-8-sig')
                if protocol := _selected_protocol(args):
                    if protocol == 'all':
                        raise ValueError('--protocol all requires --all when validating')
                    _, result = network.encode(text, protocol, args.type_name)
                else:
                    schema = _selected_schema(args)
                    _, result = encode_value(text, args.type_name, engine=default_engine(schema),
                                             schema_release=schema, **_selected_setup_options(args, schema))
                print(json.dumps(result))
            else:
                raise ValueError('Pass an input file or --all')
        elif args.command == 'bcch':
            from generator_pkg.bcch import load_block, wrap_block, write_packets, render_packets
            schema = _selected_schema(args)
            engine = args.engine or default_engine(schema)
            data, bits, type_name, validation = load_block(args.input, args.type_name, args.input_format,
                                                           args.bits, engine, schema_release=schema)
            if (args.schedule or args.sfns) and args.step != 2:
                raise ValueError('--step applies only to a consecutive timeline, not --schedule or --sfns')
            bch_number = 2 if type_name == 'SysInfoTypeSB3' else 1
            if args.schedule and args.bch == 'auto':
                plan = json.loads(args.schedule.read_text(encoding='utf-8'))
                row = next((r for r in plan['rows'] if r['type'] == type_name), None)
                if row:
                    bch_number = row['bch']
            elif args.bch != 'auto':
                bch_number = int(args.bch)
            sfns = [int(v.strip()) for v in args.sfns.split(',')] if args.sfns else None
            packets, manifest = wrap_block(data, bits, type_name, bch_number, engine, schema_release=schema,
                start_sfn=args.start_sfn, step=args.step, sfns=sfns, schedule=args.schedule,
                mib_period=args.mib_period, sb3_period=args.sb3_period, duplex=args.duplex,
                rrc_release=args.rrc_release)
            manifest.update(source_validation=validation, input=str(args.input), duplex=args.duplex)
            forms = render_packets(packets, args.name)
            if args.out_dir:
                manifest = write_packets(args.out_dir, packets, manifest, args.name, args.input)
            if args.format == 'raw':
                if not args.out_dir:
                    sys.stdout.buffer.write(b''.join(p['data'] for p in packets))
            elif args.format == 'all':
                print(json.dumps({k: v for k, v in manifest.items() if k not in ('messages', 'source_hex')}))
                for kind in FORMATS:
                    print(f'\n--- {kind} ---\n{forms[kind]}', end='')
            else:
                print(forms[args.format], end='')
        elif args.command in CONTAINERS or args.command in ('unwrap', 'downlink-unwrap'):
            from generator_pkg.downlink import wrap_file, unwrap_file, write_downlink
            schema = _selected_schema(args)
            if args.command in ('unwrap', 'downlink-unwrap'):
                data, result, text = unwrap_file(args.input, args.channel, args.input_format, args.bits, args.engine,
                                                schema_release=schema)
            else:
                mac = getattr(args, 'integrity_mac', None)
                mac = bytes.fromhex(mac) if mac is not None else None
                data, result, text = wrap_file(args.input, args.command, args.type_name,
                    args.input_format, args.bits, args.engine, mac, getattr(args, 'integrity_sequence', None),
                    imsi=args.imsi if args.command == 'ccch' else None, schema_release=schema,
                    **rnti_options(args), **_selected_setup_options(args, schema))
            forms = render(data, result['bits'], args.name)
            if args.output and args.output.resolve() == args.input.resolve():
                raise ValueError('Input and output paths must differ')
            if args.out_dir:
                write_downlink(args.out_dir, data, result, text, args.name, args.input)
            if args.output:
                args.output.write_bytes(data)
            if args.format == 'raw':
                if not args.output and not args.out_dir:
                    sys.stdout.buffer.write(data)
            elif args.format == 'all':
                print(json.dumps(result))
                for kind in FORMATS:
                    print(f'\n--- {kind} ---\n{forms[kind]}', end='')
            else:
                print(forms[args.format], end='')
        elif args.command == 'bcch-reassemble':
            from generator_pkg.bcch import reassemble_manifest
            if args.output.resolve() == args.manifest.resolve():
                raise ValueError('Output must differ from the manifest')
            data, manifest = reassemble_manifest(args.manifest)
            if args.output.resolve() in {(args.manifest.parent / row['file']).resolve() for row in manifest['messages']}:
                raise ValueError('Output must not overwrite a BCCH input buffer')
            args.output.write_bytes(data)
            print(json.dumps({'type': manifest['sib_type'], 'bits': manifest['source_bits'],
                              'bytes': len(data), 'segments': manifest['segment_count'], 'round_trip': True}))
        elif args.command in ('add-srb', 'data-bearer'):
            from generator_pkg.channels import add_srb, data_bearer
            if args.command == 'add-srb':
                if args.input.resolve() == args.output.resolve():
                    raise ValueError('Choose a different output file so the source recipe stays available')
                _, obj = parse_value(args.input.read_text(encoding='utf-8-sig'), 'RRCConnectionSetup')
                value = add_srb(obj.get_val(), args.id, args.transport, args.mode, args.duplex)
                typename = 'RRCConnectionSetup'
            else:
                value = data_bearer(args.id, args.logical_id, args.transport, args.mode, args.duplex)
                typename = 'RadioBearerSetup'
            module, obj = resolve_type(typename)
            obj.set_val(copy.deepcopy(value))
            identity = {}
            if args.command == 'add-srb' and setup_options(args):
                from generator_pkg.setup import with_setup_options
                changed, info = with_setup_options(obj, obj.get_val(), **setup_options(args))
                obj.set_val(changed)
                identity.update(info)
            if args.command == 'add-srb' and args.imsi is not None:
                from generator_pkg.identity import with_imsi
                changed, info = with_imsi(obj, obj.get_val(), args.imsi)
                obj.set_val(changed)
                identity.update(info)
            if args.command == 'add-srb':
                options = rnti_options(args)
                transaction = options.pop('transaction_id', None)
                if options:
                    from generator_pkg.identity import with_rntis
                    changed, info = with_rntis(obj, obj.get_val(), **options)
                    obj.set_val(changed)
                    identity.update(info)
                if transaction is not None:
                    from generator_pkg.identity import with_transaction_id
                    changed, info = with_transaction_id(obj, obj.get_val(), transaction)
                    obj.set_val(changed)
                    identity.update(info)
            text = f'message {module}.{typename} ::= {obj.to_asn1()}\n'
            _, result = encode_value(text, engine='compare')
            result.update(identity)
            args.output.write_text(text, encoding='utf-8')
            print(json.dumps(result))
    except Exception as error:
        parser.exit(2, f'Error: {error}\n')


def _network_rows(protocol):
    rows = json.loads((product_root() / network.INDEX).read_text(encoding='utf-8'))['examples']
    return [row for row in rows if protocol == 'all' or row['protocol'] == protocol]


def _list_network(args, protocol):
    if args.release or args.kind == 'payload':
        raise ValueError('Network examples are complete PDUs selected by protocol')
    if args.category and args.duplex and args.category != args.duplex:
        raise ValueError('--category and --duplex select different categories')
    category = args.category or args.duplex
    rows = [row for row in _network_rows(protocol) if
            (not category or row['category'] == category) and
            (not args.profile or row['profile'] == args.profile) and
            (not args.container or row['container'] == args.container) and
            (not args.type_name or args.type_name in (row['type'], row['message']))]
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(f'{row["protocol"]:6} {row["category"]:7} {row["profile"]:7} '
                  f'{row["message"]:34} {row["bits"]:7} bits  {row["path"]}')


def _validate_network(protocol):
    product = product_root()
    rows = _network_rows(protocol)
    for row in rows:
        if network.example_record(product, row['path']) != row:
            raise ValueError(f'Changed network example: {row["path"]}; update its expected output deliberately')
    print(f'PASS: {len(rows)} network signalling PDUs match their APER or BER references')


def _pdu_arguments(parser):
    parser.add_argument('--input-format', choices=['auto', 'asn1', 'binary', 'hex'], default='auto')
    parser.add_argument('--bits', type=int, help='Meaningful input bits; checked against the decoded value')
    _schema_argument(parser)
    parser.add_argument('--engine', choices=['pycrate', 'asn1c', 'compare'])
    parser.add_argument('--format', choices=['all', 'raw', *FORMATS], default='all')
    parser.add_argument('-o', '--output', type=Path, help='Write raw UPER bytes')
    parser.add_argument('--out-dir', type=Path, help='Write the ASN.1 value, binary, hex, C/Python arrays and metadata')
    parser.add_argument('--name', default='message')


if __name__ == '__main__':
    main()
