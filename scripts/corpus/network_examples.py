"""Validate complete network signalling examples and regenerate their reference index."""
import json

from asn1_value import ROOT
from generator_pkg.network_signalling import EXAMPLE_ROOT, INDEX, PROTOCOLS, example_record
from generator_pkg.profiles import PROFILES


def build_index(product):
    rows = []
    for path in sorted((product / EXAMPLE_ROOT).rglob('*')):
        if path.is_file():
            relative = path.relative_to(product)
            try:
                rows.append(example_record(product, relative))
            except Exception as error:
                raise ValueError(f'{relative.as_posix()}: {error}') from error

    protocols = {}
    for protocol, spec in PROTOCOLS.items():
        selected = [row for row in rows if row['protocol'] == protocol]
        profiles = {}
        for row in selected:
            key = row['category'], row['message']
            profiles.setdefault(key, set()).add(row['profile'])
        if not profiles:
            raise ValueError(f'No examples for {protocol.upper()}')
        for (category, message), actual in profiles.items():
            if missing := set(PROFILES) - actual:
                raise ValueError(f'{protocol.upper()} {category} {message} lacks profiles {sorted(missing)}')
        protocols[protocol] = {'specification': spec.specification, 'encoding': spec.encoding,
                               'container': spec.container, 'example_count': len(selected),
                               'message_count': len({row['message'] for row in selected})}
    return {'protocols': protocols, 'example_count': len(rows), 'examples': rows}


def main():
    product = ROOT / 'generator'
    index = build_index(product)
    destination = product / INDEX
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(index, indent=2) + '\n', encoding='utf-8')
    print(f'PASS: {index["example_count"]} network signalling fixtures validated and indexed', flush=True)


if __name__ == '__main__':
    main()
