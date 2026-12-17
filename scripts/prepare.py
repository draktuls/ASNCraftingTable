"""Prepare both codecs from the same R19 schema (no changes outside this directory)."""
import argparse
import difflib
import hashlib
import importlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
R19 = ROOT / 'src/asn1'
CODEC_SHA256 = '2b61ce3c275b377f1118cf5b67114bfed1b97f1346827260e94b802a8228cd04'


def write_if_changed(path, text):
    """Preserve timestamps for unchanged generated files so Ninja can reuse objects."""
    if not path.is_file() or path.read_text(encoding='utf-8') != text:
        path.write_text(text, encoding='utf-8')


def unpack_codec(destination, schema_hash):
    bundle = (R19 / 'rrcR19.codec.tar.gz').read_bytes()
    if hashlib.sha256(bundle).hexdigest() != CODEC_SHA256:
        raise ValueError('Bundled R19 codec archive SHA-256 mismatch')
    with tarfile.open(fileobj=io.BytesIO(bundle), mode='r:gz') as archive:
        manifest = json.load(archive.extractfile('manifest.json'))
        inputs = manifest['inputs']
        if inputs['schema_lf_sha256'] != schema_hash:
            raise ValueError('R19 schema does not match the bundled C codec')
        destination.mkdir(parents=True, exist_ok=True)
        stale = {p.name for p in destination.iterdir() if p.suffix in ('.c', '.h')} - manifest['files'].keys()
        if stale:
            raise ValueError(f'Stale generated codec files in {destination}: {sorted(stale)}')
        for member in archive:
            if not member.isfile() or Path(member.name).name != member.name:
                raise ValueError(f'Unexpected codec archive member: {member.name}')
            data = archive.extractfile(member).read()
            path = destination / member.name
            if not path.is_file() or path.read_bytes() != data:
                path.write_bytes(data)
    return inputs


def prepare_reference(release):
    text = (R19 / f'reference/rrc-{release}.asn1').read_text(encoding='utf-8')
    meta = json.loads((R19 / f'reference/{release}-provenance.json').read_text(encoding='utf-8'))
    digest = hashlib.sha256(text.encode()).hexdigest()
    if digest != meta['asn1_lf_sha256']:
        raise ValueError(f'{release} reference schema hash mismatch')
    stamp = ROOT / f'build/{release}-reference.sha256'
    output = ROOT / f'build/rrc_{release.replace("-", "_")}_ref.py'
    from live_schemas import PYCRATE_CLASS_PREFIXES
    prefix = PYCRATE_CLASS_PREFIXES.get(release, release.upper() + 'Ref-')
    declarations = re.findall(r'^\s*([A-Za-z][A-Za-z0-9-]*)\s+DEFINITIONS\s+AUTOMATIC\s+TAGS\s*::=', text, re.M)
    if release in PYCRATE_CLASS_PREFIXES and declarations != meta['modules']:
        raise ValueError(f'{release} provenance module list mismatch: {declarations}')
    fingerprint = digest
    if release in PYCRATE_CLASS_PREFIXES:
        reference_inputs = json.dumps(
            {'schema_sha256': digest, 'class_prefix': prefix, 'declarations': declarations},
            sort_keys=True, separators=(',', ':')).encode()
        fingerprint = hashlib.sha256(reference_inputs).hexdigest()
    if output.exists() and stamp.exists() and stamp.read_text() == fingerprint + '\n':
        print(f'Verified {release} reference schema')
        return
    for name in meta['modules']:
        text = re.sub(r'(?<![A-Za-z0-9-])' + re.escape(name) + r'(?![A-Za-z0-9-])',
                      prefix + name, text)
    from pycrate_asn1c.asnproc import compile_text, generate_modules, PycrateGenerator
    compile_text(text)
    generate_modules(PycrateGenerator, str(output))
    stamp.write_text(fingerprint + '\n')
    print(f'Compiled {release} reference schema')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from live_schemas import PYCRATE_CLASS_PREFIXES
    parser.add_argument('--reference', choices=('r3', 'r11', 'r14', *PYCRATE_CLASS_PREFIXES), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.reference:
        prepare_reference(args.reference)
        return
    schema = R19 / 'rrcR19.asn1'
    build = ROOT / 'build'
    build.mkdir(exist_ok=True)
    schema_text = schema.read_text(encoding='utf-8-sig')
    schema_hash = hashlib.sha256(schema_text.encode()).hexdigest()
    codec = build / 'asn1c'
    inputs = unpack_codec(codec, schema_hash)
    stamp = build / 'schema.sha256'
    if not (build / 'rrc_r19.py').is_file() or not stamp.exists() or stamp.read_text().strip() != schema_hash:
        from pycrate_asn1c.asnproc import compile_text, generate_modules, PycrateGenerator
        compile_text(schema_text)
        generate_modules(PycrateGenerator, str(build / 'rrc_r19.py'))
        stamp.write_text(schema_hash + '\n')
    for release in ('r3', 'r11', 'r14', *PYCRATE_CLASS_PREFIXES):
        # PyCrate's compiler keeps process-wide state, so compile each schema separately.
        subprocess.run([sys.executable, str(Path(__file__).resolve()), '--reference', release], check=True)
    if str(build) not in sys.path:
        sys.path.insert(0, str(build))
    importlib.invalidate_caches()
    # Include the generated headers and sources reachable from the generator's types.
    # Runtime files are added explicitly: their descriptors use function pointers.
    catalog = ['MasterInformationBlock', 'SysInfoTypeSB1', 'SysInfoTypeSB2', 'SysInfoTypeSB3',
               'RRCConnectionSetup', 'RadioBearerSetup', 'UL-DCCH-MessageType-ext',
               'BCCH-BCH-Message', 'BCCH-BCH2-Message', 'SystemInformation-BCH', 'SystemInformation2-BCH']
    from generator_pkg.profiles import sib_types
    catalog += sib_types()
    from generator_pkg.downlink import CONTAINERS, message_types
    from generator_pkg.rrc_examples import TRANSPARENT_TYPES
    catalog.extend(CONTAINERS.values())
    catalog.extend(TRANSPARENT_TYPES)
    for channel in CONTAINERS:
        catalog.extend(message_types(channel))
    catalog = list(dict.fromkeys(catalog))
    pending = [name + '.h' for name in catalog]
    existing = {'SysInfoType5'}
    write_if_changed(build / 'generator_types.h', '/* Generated from the R19 message catalog. */\n' +
        ''.join(f'#include "{name}.h"\n' for name in catalog if name not in existing) +
        '#define GENERATOR_TYPE_DESCRIPTORS ' + ', '.join(
            '&asn_DEF_' + name.replace('-', '_') for name in catalog if name not in existing) + '\n')
    pending += [p.name for p in codec.glob('*.c')
                if 'Generated by asn1c-' not in p.read_text(encoding='utf-8')[:300]]
    visited = set()
    while pending:
        name = pending.pop()
        if name in visited or not (codec / name).exists():
            continue
        visited.add(name)
        content = (codec / name).read_text(encoding='utf-8')
        pending.extend(re.findall(r'#include\s*[<"]([^">]+)[">]', content))
        if name.endswith('.h'):
            pending.append(name[:-2] + '.c')
    sources = sorted(name for name in visited if name.endswith('.c'))
    write_if_changed(build / 'sources.cmake', 'set(ASN1_SOURCES\n' + ''.join(
        '  "${CMAKE_SOURCE_DIR}/build/asn1c/' + name + '"\n' for name in sources) + ')\n')
    metadata = {'schema': schema.relative_to(ROOT).as_posix(), 'schema_lf_sha256': schema_hash,
                'asn1c': inputs,
                'c_source_count': len(sources)}
    write_if_changed(build / 'provenance.json', json.dumps(metadata, indent=2) + '\n')
    # Keep the reference codec byte-for-byte intact; build the decoder-only
    # correction as a separate shared library for regression verification.
    original = (codec / 'constr_SET_OF.c').read_text(encoding='utf-8')
    fixed = original.replace('''			void *ptr = 0;
			ASN_DEBUG("SET OF %s decoding", elm->type->name);''', '''			void *ptr = 0;
			size_t moved_before = pd->moved;
			ASN_DEBUG("SET OF %s decoding", elm->type->name);''')
    fixed = fixed.replace('if(rv.consumed == 0 && nelems > 200)',
                          'if(pd->moved == moved_before && nelems > 200)')
    if fixed == original or fixed.count('size_t moved_before = pd->moved;') != 1:
        raise RuntimeError('Unexpected asn1c SET OF source; review patch')
    write_if_changed(build / 'constr_SET_OF-fixed.c', fixed)
    patches = build / 'patches'
    patches.mkdir(parents=True, exist_ok=True)
    write_if_changed(patches / 'asn1c-0.9.29-set-of-progress.patch', ''.join(difflib.unified_diff(
        original.splitlines(True), fixed.splitlines(True),
        fromfile='a/constr_SET_OF.c', tofile='b/constr_SET_OF.c')))
    original = (codec / 'NativeInteger.c').read_text(encoding='utf-8')
    anchor = '\tINTEGER_t tmp;\n\n#ifdef\tWORDS_BIGENDIAN'
    correction = '''\tINTEGER_t tmp;
    const asn_INTEGER_specifics_t *specs =
        (const asn_INTEGER_specifics_t *)sd->specifics;
    if(specs && specs->field_unsigned) {
        /* DER INTEGER is signed: preserve the leading zero for unsigned long. */
        memset(&tmp, 0, sizeof(tmp));
        if(asn_ulong2INTEGER(&tmp, native)) {
            erval.encoded = -1; erval.failed_type = sd; erval.structure_ptr = ptr;
            return erval;
        }
        erval = INTEGER_encode_der(sd, &tmp, tag_mode, tag, cb, app_key);
        if(erval.structure_ptr == &tmp) erval.structure_ptr = ptr;
        ASN_STRUCT_FREE_CONTENTS_ONLY(asn_DEF_INTEGER, &tmp);
        return erval;
    }

#ifdef\tWORDS_BIGENDIAN'''
    if original.count(anchor) != 1:
        raise RuntimeError('Unexpected NativeInteger DER encoder source')
    fixed = original.replace(anchor, correction)
    write_if_changed(build / 'NativeInteger-fixed.c', fixed)
    write_if_changed(patches / 'asn1c-0.9.29-native-unsigned-der.patch', ''.join(difflib.unified_diff(
        original.splitlines(True), fixed.splitlines(True), fromfile='a/NativeInteger.c',
        tofile='b/NativeInteger.c')))
    print(f'Prepared {len(sources)} C sources and the same-schema PyCrate module.')


if __name__ == '__main__':
    main()
