"""Generate connected-mode binary fixtures outside the shipped source tree."""
import json

from asn1_value import ROOT
from generator_pkg.bridge import Bridge
from generator_pkg.rrc_examples import RRC_INDEX, rrc_example_encoding, verify_container_example
from corpus.rrc_examples import verify_buffer
from example_checks import check_wire


def main():
    product = ROOT / 'generator'
    output = ROOT / 'build/generated/procedures'
    rows = json.loads((product / RRC_INDEX).read_text(encoding='utf-8'))['examples']
    native = Bridge(fixed=True)
    count = 0
    for row in rows:
        if row['variant'] not in ('procedure', 'procedure-profile', 'authentication', 'worked',
                                   'hspa-ps', 'hspa-cs-tm', 'hspa-r11', 'hspa-r12', 'r3-authored'):
            continue
        if 'pdu_path' not in row:
            continue
        current = rrc_example_encoding(product, row['path'], include_wire=True)
        verify_container_example((product / row['pdu_path']).read_text(encoding='utf-8'), row)
        for prefix, name in (('', 'type'), ('pdu_', 'container')):
            wire = current.pop(prefix + 'wire')
            check_wire(product / row['path'], wire, pdu=bool(prefix))
            verify_buffer(row['release'], row[name], wire, row[prefix + 'bits'], native)
            target = output / row[prefix + 'path']
            target.parent.mkdir(parents=True, exist_ok=True)
            target.with_suffix('.uper').write_bytes(wire)
        count += 1
    print(f'PASS: generated and cross-decoded {count} payload and PDU pairs in {output}')


if __name__ == '__main__':
    main()
