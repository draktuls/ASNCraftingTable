"""Verify the multirelease RRC payload corpus and regenerate its complete PDUs and indexes."""
import json

from asn1_value import ROOT, decode_value, encode_value, resolve_type
from generator_pkg.bridge import Bridge
from generator_pkg.downlink import INTERNODE, release_containers
from generator_pkg.profiles import PROFILES
from generator_pkg.release_schema import SCHEMAS
from generator_pkg.rrc_examples import (DUAL_MODE_TYPES, RRC_INDEX, RRC_ROOT, release_messages,
                                        rrc_example_encoding, verify_container_example)


def verify_buffer(release, name, data, bits, codec):
    if codec is not None:
        der, consumed = codec.decode(name, data)
        _, obj = resolve_type(name)
        obj.from_ber(der)
        if (obj.to_uper(), consumed) != (data, bits):
            raise ValueError(f'{name}: independent native decoder did not preserve the encoding')
    else:
        text = decode_value(data, name, schema_release=release)
        encoded, info = encode_value(text, schema_release=release)
        if (encoded, info['bits']) != (data, bits):
            raise ValueError(f'{name}: historical ASN.1 round trip changed its wire encoding')


def build_release(product, release):
    rows = []
    codec = Bridge(fixed=True) if release == 'r19' else None
    messages = release_messages(release)
    containers = release_containers(release)
    existing_pdus = set()
    for path in sorted((product / RRC_ROOT / release / 'umts').rglob('*.asn1')):
        relative = path.relative_to(product)
        try:
            if (len(relative.parts) == 8 and relative.parts[2] == 'umts'
                    and relative.parts[5] == containers.get(relative.parts[3])):
                existing_pdus.add(relative.as_posix())
                continue
            row = rrc_example_encoding(product, relative, include_wire=True)
            verify_buffer(release, row['type'], row.pop('wire'), row['bits'], codec)
            if row['container'] is not None:
                verify_buffer(release, row['container'], row['pdu_wire'], row['pdu_bits'], codec)
            rows.append(row)
        except Exception as error:
            raise ValueError(f'{relative.as_posix()}: {error}') from error

    covered = {(row['channel'], row['type'], row['profile']) for row in rows}
    required = {(channel, name, tier) for channel, types in messages.items()
                for name in types for tier in (('normal',) if channel == 'codec' else PROFILES)}
    if covered != required:
        raise ValueError(f'{release} corpus differs from the schema. Missing: {sorted(required - covered)}. '
                         f'Unexpected: {sorted(covered - required)}')
    mode_coverage = {(row['channel'], row['type'], row['profile'], row['duplex']) for row in rows}
    dual = {(channel, name, profile, mode) for channel, name, profile in required
            if name in DUAL_MODE_TYPES and containers.get(channel) not in INTERNODE
            for mode in ('fdd', 'tdd')}
    dual.update((channel, name, profile, mode) for channel, name, profile in required
                if channel == 'bcch' or name.startswith('RRCConnection')
                for mode in ('fdd', 'tdd', 'mixed'))
    if dual - mode_coverage:
        raise ValueError(f'{release} missing priority duplex profiles: {sorted(dual - mode_coverage)}')

    expected_pdus = {row['pdu_path'] for row in rows if 'pdu_path' in row}
    if extra := existing_pdus - expected_pdus:
        raise ValueError(f'{release} has container examples without a matching payload: {sorted(extra)}')
    air_channels = {channel for channel, name in containers.items() if name not in INTERNODE}
    summary = {'specification': SCHEMAS[release], 'container_count': len(air_channels),
               'container_message_count': sum(len(messages[channel]) for channel in air_channels),
               'internode_message_count': sum(len(messages[channel]) for channel in containers.keys() - air_channels),
               'information_block_count': len(messages['bcch']),
               'standalone_message_count': len(messages['transparent']), 'example_count': len(rows),
               'container_example_count': len(expected_pdus)}
    publish_release(product, release, summary, rows)
    print(f'PASS: {release.upper()} {len(rows)} payload examples and {len(expected_pdus)} complete PDUs',
          flush=True)
    return summary, rows


def write_index(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2) + '\n', encoding='utf-8')


def publish_release(product, release, summary, rows):
    for row in rows:
        if 'pdu_path' not in row:
            continue
        output = product / row['pdu_path']
        try:
            text = decode_value(row.pop('pdu_wire'), row['container'], schema_release=release)
            verify_container_example(text, row)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(text, encoding='utf-8')
        except Exception as error:
            raise ValueError(f'{row["pdu_path"]}: {error}') from error
    write_index(product / 'reference' / release / 'rrc' / 'index.json', {**summary, 'examples': rows})


def publish_index(product, releases, examples):
    count_keys = ('container_count', 'container_message_count', 'internode_message_count',
                  'standalone_message_count', 'information_block_count', 'container_example_count')
    counts = {key: sum(summary[key] for summary in releases.values()) for key in count_keys}
    write_index(product / RRC_INDEX, {**counts, 'example_count': len(examples),
                                     'releases': releases, 'examples': examples})


def main():
    product = ROOT / 'generator'
    releases, examples = {}, []
    for release in SCHEMAS:
        releases[release], rows = build_release(product, release)
        examples.extend(rows)
    publish_index(product, releases, examples)


if __name__ == '__main__':
    main()
