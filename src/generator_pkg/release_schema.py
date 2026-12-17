"""Verify values and meaningful UPER bits against pinned historical schemas."""
from copy import deepcopy
from functools import cache
from importlib import import_module

STANDARDS = {'r11': '3GPP TS 25.331 V11.18.0', 'r14': '3GPP TS 25.331 V14.5.0'}
SCHEMAS = {'r3': '3GPP TS 25.331 V3.21.0', **STANDARDS, 'r19': '3GPP TS 25.331 V19.0.1'}


@cache
def namespaces(release):
    from live_schemas import PYCRATE_NAMESPACES
    if release in PYCRATE_NAMESPACES:
        module_name, class_names = PYCRATE_NAMESPACES[release]
        pycrate_module = import_module(module_name)
        if class_names is None:
            from live_schemas import PYCRATE_CLASS_PREFIXES
            prefix = PYCRATE_CLASS_PREFIXES[release]
            result = {space._name_.removeprefix(prefix): space for space in vars(pycrate_module).values()
                      if hasattr(space, '_type_') and space._name_.startswith(prefix)}
            if release == 'nb-iot-r13':
                result = {name: space for name, space in result.items()
                          if name.startswith('NBIOT-')}
        else:
            result = {getattr(pycrate_module, class_name)._name_: getattr(pycrate_module, class_name)
                      for class_name in class_names}
        return result
    if release not in SCHEMAS:
        from live_schemas import SCHEMA_LABELS
        raise ValueError(f'Unknown live coder schema: {SCHEMA_LABELS.get(release, release)}')
    reference = import_module('rrc_r19' if release == 'r19' else f'rrc_{release}_ref')
    prefix = release.upper() + 'Ref-'
    return {space._name_.removeprefix(prefix): space for space in vars(reference).values()
            if hasattr(space, '_type_')}


def default_engine(release):
    return 'compare' if release == 'r19' else 'pycrate'


def check_extensions(node, value):
    if node.TYPE in ('SEQUENCE', 'SET'):
        for key, item in value.items():
            if key not in node._cont:
                raise ValueError(f'{node._name}.{key} is unknown to the selected schema')
            if key.endswith('-add-ext') and isinstance(item, tuple) and isinstance(item[0], int):
                raise ValueError(f'cannot verify the contents of opaque extension {key}')
            check_extensions(node._cont[key], item)
    elif node.TYPE == 'CHOICE':
        key, item = value
        if key not in node._cont or (key == 'criticalExtensions' and item == {}):
            raise ValueError(f'unsupported {node._name} alternative {key}')
        check_extensions(node._cont[key], item)
    elif node.TYPE in ('SEQUENCE OF', 'SET OF'):
        for item in value:
            check_extensions(node._cont, item)
    elif node.TYPE in ('BIT STRING', 'OCTET STRING') and node._const_cont is not None:
        if not isinstance(value, tuple) or isinstance(value[0], int):
            raise ValueError(f'{node._name} requires a decoded CONTAINING value for release validation')
        check_extensions(node._const_cont, value[1])
    elif node.TYPE == 'ENUMERATED' and value not in node._cont:
        raise ValueError(f'{node._name} value {value} is unknown to the selected schema')


def validate(release, module, name, value, data, bits):
    reference = import_module(f'rrc_{release}_ref')
    namespace = getattr(reference, release.upper() + 'Ref_' + module.replace('-', '_'), None)
    if namespace is None or name not in namespace._type_:
        raise ValueError(f'{module}.{name} is absent from Release {release[1:]}')
    obj = getattr(namespace, name.replace('-', '_'))
    obj.reset_val()
    try:
        check_extensions(obj, value)
        obj.set_val(deepcopy(value))
        if obj.to_uper() != data or obj._to_per_ws().get_bl() != bits:
            raise ValueError('UPER bytes or meaningful bit length differ')
    except Exception as exc:
        raise ValueError(f'{name} is incompatible with Release {release[1:]}: {str(exc)[:400]}') from exc
    return {'standard': STANDARDS[release], 'release': release, 'reference_uper_match': True, 'reference_bits': bits}
