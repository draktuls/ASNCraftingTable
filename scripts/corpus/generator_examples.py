"""Build the editable product catalog and validate every byte with both codecs."""
import copy
import csv
import gzip
import hashlib
import json
from pathlib import Path

from asn1_value import ROOT, resolve_type, encode_value, decode_value
from generator_pkg import PRODUCT_NAME, VERSION
from generator_pkg.profiles import Builder, PROFILES, sib_types
from generator_pkg.channels import setup, data_bearer
if __package__:
    from .schedule_plan import make_plan, LEGACY, TDD_ONLY
else:
    from schedule_plan import make_plan, LEGACY, TDD_ONLY

PRODUCT = ROOT / 'generator'
OUTPUT = ROOT / 'build/generated'


def profile_path(type_name, duplex, profile, suffix=''):
    channel = 'dl-ccch' if type_name in ('RRCConnectionSetup', 'DL-CCCH-Message') else 'bcch'
    release = 'r3' if channel == 'dl-ccch' else 'r19'
    stem = type_name if channel == 'bcch' else 'r3-authored'
    if type_name == 'DL-CCCH-Message':
        stem = 'RRCConnectionSetup--' + stem
    return Path('examples') / release / 'umts' / channel / duplex / type_name / profile / (stem + suffix + '.asn1')


def reference_source(relative):
    _, release, standard, channel, duplex, name, profile, filename = relative.parts
    if standard != 'umts':
        raise ValueError(f'Unexpected standard in UMTS corpus path: {relative}')
    if channel == 'dl-dcch':
        return Path('reference/r19/dl-dcch/tutorial') / f'RadioBearerSetup-RB5-{duplex}.asn1'
    suffix = Path(filename).stem.split('r3-authored')[-1] if channel == 'dl-ccch' else Path(filename).stem[len(name):]
    return Path('reference') / release / channel / 'profiles' / duplex / profile / (name + suffix + '.asn1')


def source_value(type_name, profile, duplex):
    if type_name == 'RRCConnectionSetup':
        return setup(profile, duplex)
    if type_name == 'DL-CCCH-Message':
        _, _, value, audit = setup(profile, duplex)
        module, obj = resolve_type(type_name)
        wrapped = {'message': ('rrcConnectionSetup', value)}
        obj.set_val(copy.deepcopy(wrapped))
        return module, obj, wrapped, audit
    builder = Builder(profile, list_cap=8, duplex=duplex)
    module, obj, value = builder.build(type_name)
    if type_name == 'SysInfoType5' and profile == 'normal' and duplex == 'fdd':
        from sib5_pycrate import fixture
        value = fixture(8)
        obj.set_val(copy.deepcopy(value))
    if type_name in ('SysInfoType5', 'SysInfoType6'):
        from generator_pkg.transport import configure_broadcast_lists
        builder.audit['broadcast_tfs_rules'] = configure_broadcast_lists(value)
        obj.set_val(copy.deepcopy(value))
    if type_name == 'SysInfoType20' and profile == 'normal':
        value = {'hNBName': b'UMTS LAB'}
        obj.set_val(copy.deepcopy(value))
    return module, obj, value, builder.audit


def main():
    (OUTPUT / 'docs').mkdir(parents=True, exist_ok=True)
    PRODUCT.mkdir(exist_ok=True)
    entries, failures = [], []
    types = sib_types() + ['SysInfoTypeSB1', 'SysInfoTypeSB2', 'SysInfoTypeSB3',
                           'MasterInformationBlock', 'RRCConnectionSetup', 'DL-CCCH-Message']

    def save(type_name, module, value, profile, duplex, relative, audit=None, **extra):
        obj = resolve_type(type_name, module)[1]
        obj.set_val(copy.deepcopy(value))
        flags = []
        if type_name in LEGACY:
            flags.append('Legacy payload: R19 scheduling dummy alternatives must not be transmitted.')
        if duplex == 'fdd' and type_name in TDD_ONLY:
            flags.append('Not applicable as a serving FDD SIB; retained as a codec reference.')
        preamble = [f'{PRODUCT_NAME}: {type_name}; {profile}; {duplex}.',
                    'R19 ASN.1 checked; UPER compared with PyCrate and asn1c.',
                    'Extreme means populated selected branches, mixed scalar boundaries, lists up to 8.',
                    'Fixed-size/minimum-size vectors retain their required length. CHOICE alternatives are exclusive.',
                    'RRC setup recipes have at most 4 SRBs/DCHs; TFCS combinations may require 16 entries.',
                    'Examples are codec/lab inputs; UE/PHY interoperability is not asserted.', *flags]
        text = ''.join('-- ' + line + '\n' for line in preamble)
        text += f'message {module}.{type_name} ::= {obj.to_asn1()}\n'
        data, result = encode_value(text, engine='compare')
        # Exercise both ASN.1 parser directions, including long bit strings and DEFAULTs.
        roundtrip = decode_value(data, type_name, module)
        assert encode_value(roundtrip, engine='pycrate')[0] == data
        target = PRODUCT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')
        reference = OUTPUT / reference_source(relative)
        reference.parent.mkdir(parents=True, exist_ok=True)
        reference.with_suffix('.uper').write_bytes(data)
        row = {'type': type_name, 'module': module, 'profile': profile, 'duplex': duplex,
               'path': relative.as_posix(), 'bits': result['bits'], 'bytes': len(data),
               'padding_bits': result['padding_bits'], 'hex': data.hex(),
               'sha256': hashlib.sha256(data).hexdigest(), 'encoders_match': True,
               'applicability_notes': flags, **extra}
        if audit:
            relative = reference_source(relative)
            release_dir = Path(*relative.parts[:2])
            audit_path = release_dir / 'coverage' / relative.relative_to(release_dir).with_suffix('.json.gz')
            (OUTPUT / audit_path).parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(OUTPUT / audit_path, 'wt', encoding='utf-8') as f:
                json.dump(audit, f, separators=(',', ':'))
            row['coverage'] = audit_path.as_posix()
        entries.append(row)
        return row

    for duplex in ('fdd', 'tdd'):
        for profile in PROFILES:
            for type_name in types:
                try:
                    module, obj, value, audit = source_value(type_name, profile, duplex)
                    save(type_name, module, value, profile, duplex,
                         profile_path(type_name, duplex, profile), audit)
                except Exception as error:
                    failures.append({'type': type_name, 'profile': profile, 'duplex': duplex, 'error': str(error)})
                    print('FAIL', duplex, profile, type_name, str(error)[:250], flush=True)
            print(duplex, profile, 'done', flush=True)
    if failures:
        (ROOT / 'build/generator-example-errors.json').write_text(json.dumps(failures, indent=2))
        raise SystemExit(f'{len(failures)} example failures; no release catalog published')

    # A real reference plan is separate from generic stress MIBs. It advertises
    # every active, applicable normal payload through MIB/SB1/SB2/(TDD)SB3.
    for duplex in ('fdd', 'tdd'):
        source = [r for r in entries if r['profile'] == 'normal' and r['duplex'] == duplex]
        # The normal FDD SIB5 payload changed in 1.7. Bump its tag and the
        # parent MIB from the shipped 1.6 values, even though bit lengths match.
        objects, plan = make_plan(duplex, source,
            value_tags={'SysInfoType5': 2} if duplex == 'fdd' else {},
            mib_value_tag=2 if duplex == 'fdd' else 1)
        for name, value in objects.items():
            source = profile_path(name, duplex, 'normal')
            save(name, 'InformationElements', value, 'schedule', duplex, source)
            for row in plan['rows']:
                if row['type'] == name:
                    row['source'] = source.as_posix()
            # The normal examples use the concrete all-blocks scheduling plan.
            relative = profile_path(name, duplex, 'normal')
            entries[:] = [r for r in entries if r['path'] != relative.as_posix() or r['profile'] == 'schedule']
            save(name, 'InformationElements', value, 'normal', duplex, relative,
                 scheduling_plan=f'reference/r19/bcch/schedules/{duplex}/schedule.json')
        folder = PRODUCT / 'reference/r19/bcch/schedules' / duplex
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'schedule.json').write_text(json.dumps(plan, indent=2) + '\n')
        with (folder / 'schedule.csv').open('w', newline='', encoding='utf-8') as f:
            columns = ['type', 'bch', 'period_frames', 'seg_count', 'first_sfn',
                       'first_start_ms', 'complete_at_ms', 'segment_sfn']
            writer = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(plan['rows'])
        print(duplex, 'schedule', len(plan['rows']), 'blocks', flush=True)

    # A mixed-duplex cell cannot have both values of a serving-mode CHOICE.
    # Supply paired messages where bytes differ and a shared message otherwise.
    for profile in PROFILES:
        for name in types:
            pair = [next(r for r in entries if r['type'] == name and r['duplex'] == d and r['profile'] == profile)
                    for d in ('fdd', 'tdd')]
            for row in pair[:1] if pair[0]['hex'] == pair[1]['hex'] else pair:
                suffix = '' if len({r['hex'] for r in pair}) == 1 else '-' + row['duplex']
                text = (PRODUCT / row['path']).read_text(encoding='utf-8')
                relative = profile_path(name, 'mixed', profile, suffix)
                target = PRODUCT / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                note = '-- Mixed set: this payload ' + ('has the same encoding under both mode policies; applicability notes still apply.' if not suffix else
                       'is the ' + row['duplex'].upper() + ' member of a mutually exclusive serving-mode pair.')
                target.write_text(note + '\n' + text, encoding='utf-8')
                reference = OUTPUT / reference_source(relative)
                reference.parent.mkdir(parents=True, exist_ok=True)
                reference.with_suffix('.uper').write_bytes(bytes.fromhex(row['hex']))
                entries.append({**row, 'duplex': 'mixed', 'serving_mode': row['duplex'] if suffix else 'shared',
                                'path': relative.as_posix(), 'paired_source': row['path']})
    for duplex in ('fdd', 'tdd'):
        value = data_bearer(duplex=duplex)
        save('RadioBearerSetup', 'PDU-definitions', value, 'tutorial', duplex,
             Path(f'examples/r19/umts/dl-dcch/{duplex}/RadioBearerSetup/normal/tutorial-rb5.asn1'))
    catalog = {'product': PRODUCT_NAME, 'version': VERSION, 'specification': '3GPP TS 25.331 V19.0.1',
               'provenance': json.loads((ROOT / 'build/provenance.json').read_text()),
               'profiles': {'minimal': 'Mandatory fields, smallest constrained values; explicit RRC channel recipes.',
                            'normal': 'Illustrative middle values and readable channel recipes, not operator provisioning.',
                            'extreme': 'All applicable optionals in chosen paths; low/middle/high combinations; up to eight list entries.'},
               'mixed_policy': 'Shared payloads for mode-independent types; paired FDD/TDD values for exclusive choices.',
               'sib_payload_type_count': len(sib_types()), 'example_count': len(entries), 'examples': entries}
    (OUTPUT / 'catalog.json').write_text(json.dumps(catalog, indent=2) + '\n', encoding='utf-8')
    for row in entries:
        row.pop('hex')
        row.pop('coverage', None)
    (PRODUCT / 'reference/catalog.json').write_text(json.dumps(catalog, indent=2) + '\n', encoding='utf-8')
    print('Validated and saved', len(entries), 'examples covering', len(sib_types()), 'SIB types', flush=True)


if __name__ == '__main__':
    main()
