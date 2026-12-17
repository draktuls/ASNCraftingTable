"""Schema-guided editing of parsed ASN.1 values for the live coder."""
from __future__ import annotations

import copy
import re

from asn1_value import decode_object, parse_value
from uper_trace import constraint_bounds, constraint_ranges, edit_metadata


_INTEGER = re.compile(r'^[+-]?(?:0|[1-9][0-9]*)$')
_PATH_PARTS = re.compile(r'[^.\[\]]+|\[[0-9]+\]')
_ASSIGNMENT = re.compile(
    r'^[ \t]*(?:[a-z][A-Za-z0-9-]*\s+)?'
    r'(?:(?:[A-Za-z][A-Za-z0-9-]*)\.)?'
    r'[A-Z][A-Za-z0-9-]*\s*::=', re.MULTILINE)


def _options(node):
    values = list(getattr(node, '_root', ()) or ())
    values.extend(value for value in (getattr(node, '_ext', ()) or ()) if value not in values)
    return [str(value) for value in values]


def _default_value(node, depth=0):
    """Make a simple schema-valid candidate for a newly-present optional."""
    if depth > 30:
        raise ValueError('This optional field cannot be initialized safely')
    kind = getattr(node, 'TYPE', '')
    if kind == 'NULL':
        return 0
    if kind == 'BOOLEAN':
        return False
    if kind == 'INTEGER':
        low, _ = constraint_bounds(getattr(node, '_const_val', None))
        return 0 if low is None else low
    if kind == 'ENUMERATED':
        values = _options(node)
        if values:
            return values[0]
    if kind == 'CHOICE':
        values = _options(node)
        if values:
            ident = values[0]
            return ident, _default_value(node._cont[ident], depth + 1)
    if kind in ('SEQUENCE', 'SET'):
        required = set(getattr(node, '_root_mand', ()) or ())
        result = {key: _default_value(node._cont[key], depth + 1)
                  for key in required if key in node._cont}
        # Extension groups can require companion components when one member is
        # supplied. Avoid inventing an incomplete group here; later validation
        # can still reject the candidate with the exact constraint message.
        return result
    if kind in ('SEQUENCE OF', 'SET OF'):
        low, _ = constraint_bounds(getattr(node, '_const_sz', None))
        count = low or 0
        if count > 256:
            raise ValueError('This list minimum is too large to initialize safely')
        return [_default_value(node._cont, depth + 1) for _ in range(count)]
    if kind == 'BIT STRING':
        low, _ = constraint_bounds(getattr(node, '_const_sz', None))
        width = low or 0
        if width > 4096:
            raise ValueError('This bit string minimum is too large to initialize safely')
        return 0, width
    if kind == 'OCTET STRING':
        low, _ = constraint_bounds(getattr(node, '_const_sz', None))
        size = low or 0
        if size > 4096:
            raise ValueError('This octet string minimum is too large to initialize safely')
        return bytes(size)
    if isinstance(getattr(node, '_val', None), str):
        low, _ = constraint_bounds(getattr(node, '_const_sz', None))
        return 'a' * min(low or 0, 256)
    raise ValueError(f'No safe default is available for {getattr(node, "_name", kind)}')


def _path_tokens(path, root_name):
    if not isinstance(path, str) or not path:
        raise ValueError('A field path is required')
    parts = _PATH_PARTS.findall(path)
    rebuilt = ''
    for part in parts:
        if part.startswith('['):
            rebuilt += part
        else:
            rebuilt += ('.' if rebuilt else '') + part
    if not parts or parts[0] != root_name or rebuilt != path:
        raise ValueError('Field path does not match the selected ASN.1 type')
    return parts[1:]


def _parse_boolean(raw):
    value = raw.strip().lower()
    if value not in ('true', 'false'):
        raise ValueError('Enter true or false')
    return value == 'true'


def _parse_bits(raw):
    value = raw.strip()
    binary = re.fullmatch(r"'([01\s]*)'B", value, re.IGNORECASE)
    if binary:
        bits = re.sub(r'\s+', '', binary.group(1))
        return (int(bits, 2) if bits else 0), len(bits)
    hexadecimal = re.fullmatch(r"'([0-9A-Fa-f\s]*)'H", value)
    if hexadecimal:
        digits = re.sub(r'\s+', '', hexadecimal.group(1))
        return (int(digits, 16) if digits else 0), len(digits) * 4
    raise ValueError("Enter a BIT STRING such as '101'B or 'A0'H")


def _parse_octets(raw):
    value = raw.strip()
    if re.fullmatch(r'0[xX](?:[0-9A-Fa-f]{2})*', value):
        return bytes.fromhex(value[2:])
    hexadecimal = re.fullmatch(r"'([0-9A-Fa-f\s]*)'H", value)
    if hexadecimal:
        digits = re.sub(r'\s+', '', hexadecimal.group(1))
        if len(digits) % 2:
            raise ValueError('OCTET STRING hex values must have an even number of digits')
        return bytes.fromhex(digits)
    raise ValueError("Enter OCTET STRING bytes as 0xA1B2 or 'A1B2'H")


def _replacement(node, current, raw):
    editable = edit_metadata(node, current)
    if not editable:
        raise ValueError('This ASN.1 field cannot be edited directly')
    kind = editable['kind']
    if kind == 'integer':
        value = raw.strip()
        if not _INTEGER.fullmatch(value):
            raise ValueError('Enter a whole number')
        value = int(value)
        ranges = constraint_ranges(getattr(node, '_const_val', None))
        if ranges and not any(int(low) <= value <= int(high) for low, high in ranges):
            raise ValueError('Value is outside the INTEGER constraint ranges')
        return value
    if kind == 'enum':
        if raw not in editable['options']:
            raise ValueError('Select one of the listed ENUMERATED values')
        return raw
    if kind == 'boolean':
        return _parse_boolean(raw)
    if kind == 'choice':
        if raw not in editable['options']:
            raise ValueError('Select one of the listed CHOICE alternatives')
        if isinstance(current, tuple) and current[0] == raw:
            return current
        return raw, _default_value(node._cont[raw])
    if kind == 'bits':
        return _parse_bits(raw)
    if kind == 'octets':
        return _parse_octets(raw)
    if kind == 'text':
        return raw
    raise ValueError(f'Unsupported edit kind: {kind}')


def _replace(node, current, parts, raw):
    if not parts:
        return _replacement(node, current, raw)
    if node.TYPE in ('SEQUENCE', 'SET'):
        key = parts[0]
        values = dict(current)
        components = node._cont
        if key not in components:
            raise ValueError(f'Unknown ASN.1 component: {key}')
        if len(parts) == 2 and parts[1] == '$present':
            if key not in (getattr(node, '_root_opt', ()) or ()) and key not in (getattr(node, '_ext', ()) or ()):
                raise ValueError(f'{key} is not an optional component')
            present = _parse_boolean(raw)
            if present and key not in values:
                values[key] = _default_value(components[key])
            elif not present:
                values.pop(key, None)
            return values
        if key not in values:
            raise ValueError(f'{key} is absent; set its presence flag first')
        if len(parts) > 1 and parts[1] == '$present':
            raise ValueError('A presence flag cannot have child fields')
        values[key] = _replace(components[key], values[key], parts[1:], raw)
        return values
    if node.TYPE == 'CHOICE':
        selected, payload = current
        if parts[0] != selected:
            raise ValueError('Field path does not match the active CHOICE alternative')
        return selected, _replace(node._cont[selected], payload, parts[1:], raw)
    if node.TYPE in ('SEQUENCE OF', 'SET OF'):
        match = re.fullmatch(r'\[([0-9]+)\]', parts[0])
        if not match:
            raise ValueError('A list field path must include an item index')
        index = int(match.group(1))
        if index >= len(current):
            raise ValueError(f'List item index is out of range: {index}')
        values = list(current)
        values[index] = _replace(node._cont, values[index], parts[1:], raw)
        return values
    raise ValueError('Field path continues beyond an ASN.1 value')


def _updated_text(source, module, type_name, notation):
    if source:
        assignment = _ASSIGNMENT.search(source)
        if assignment:
            prefix = source[:assignment.end()]
            newline = '\n' if source.endswith('\n') else ''
            return prefix + ' ' + notation + newline
        return notation
    return f'value {module}.{type_name} ::= {notation}\n'


def _skip_trivia(source, offset):
    length = len(source)
    while offset < length:
        if source[offset].isspace():
            offset += 1
        elif source.startswith('--', offset):
            offset = _comment_end(source, offset)
        elif source.startswith('/*', offset):
            end = source.find('*/', offset + 2)
            offset = length if end < 0 else end + 2
        else:
            break
    return offset


def _comment_end(source, offset):
    close = source.find('--', offset + 2)
    newline = source.find('\n', offset + 2)
    if close >= 0 and (newline < 0 or close < newline):
        return close + 2
    return len(source) if newline < 0 else newline + 1


def _value_end(source, offset):
    """Find one ASN.1 value's end, stopping at its containing comma/brace."""
    i, length = offset, len(source)
    braces = parens = brackets = 0
    last = offset
    while i < length:
        if source.startswith('--', i):
            i = _comment_end(source, i)
            continue
        if source.startswith('/*', i):
            end = source.find('*/', i + 2)
            i = length if end < 0 else end + 2
            continue
        char = source[i]
        if char == '"':
            i += 1
            while i < length:
                if source[i] == '"':
                    if i + 1 < length and source[i + 1] == '"':
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            last = i
            continue
        if char == "'":
            close = source.find("'", i + 1)
            if close >= 0:
                i = close + 1
                if i < length and source[i] in 'BbHh':
                    i += 1
                last = i
                continue
        if char == '{':
            braces += 1
        elif char == '}':
            if braces == 0 and parens == 0 and brackets == 0:
                break
            braces -= 1
        elif char == '(':
            parens += 1
        elif char == ')':
            parens = max(0, parens - 1)
        elif char == '[':
            brackets += 1
        elif char == ']':
            brackets = max(0, brackets - 1)
        elif char == ',' and braces == 0 and parens == 0 and brackets == 0:
            break
        if not char.isspace():
            last = i + 1
        i += 1
    return offset, last


def _sequence_value_span(source, offset, node, current, key, rest):
    i = _skip_trivia(source, offset)
    if i >= len(source) or source[i] != '{':
        raise ValueError('Could not locate the ASN.1 sequence value in source text')
    i += 1
    while True:
        i = _skip_trivia(source, i)
        if i >= len(source) or source[i] == '}':
            raise ValueError(f'Could not locate component {key} in source text')
        match = re.match(r'[A-Za-z_][A-Za-z0-9_-]*', source[i:])
        if not match:
            raise ValueError('Could not read an ASN.1 component name in source text')
        ident = match.group(0)
        start = _skip_trivia(source, i + len(ident))
        end_start, end = _value_end(source, start)
        if ident == key:
            return _value_span(source, start, node._cont[ident], current[ident], rest)
        i = _skip_trivia(source, end)
        if i < len(source) and source[i] == ',':
            i += 1
        elif i < len(source) and source[i] == '}':
            raise ValueError(f'Could not locate component {key} in source text')
        else:
            raise ValueError('Malformed ASN.1 sequence in source text')


def _list_value_span(source, offset, node, current, index, rest):
    i = _skip_trivia(source, offset)
    if i >= len(source) or source[i] != '{':
        raise ValueError('Could not locate the ASN.1 list value in source text')
    i += 1
    item_index = 0
    while True:
        i = _skip_trivia(source, i)
        if i >= len(source) or source[i] == '}':
            raise ValueError(f'Could not locate list item [{index}] in source text')
        start = i
        _, end = _value_end(source, start)
        if item_index == index:
            return _value_span(source, start, node._cont, current[item_index], rest)
        item_index += 1
        i = _skip_trivia(source, end)
        if i < len(source) and source[i] == ',':
            i += 1
        elif i < len(source) and source[i] == '}':
            raise ValueError(f'Could not locate list item [{index}] in source text')
        else:
            raise ValueError('Malformed ASN.1 list in source text')


def _value_span(source, offset, node, current, parts):
    offset = _skip_trivia(source, offset)
    if not parts:
        return _value_end(source, offset)
    if node.TYPE in ('SEQUENCE', 'SET'):
        key = parts[0]
        if key not in node._cont or key not in current:
            raise ValueError(f'Could not locate present field {key} in source text')
        return _sequence_value_span(source, offset, node, current, key, parts[1:])
    if node.TYPE == 'CHOICE':
        selected, payload = current
        if parts[0] != selected:
            raise ValueError('Field path does not match the active CHOICE alternative')
        match = re.match(r'[A-Za-z_][A-Za-z0-9_-]*', source[offset:])
        if not match or match.group(0) != selected:
            raise ValueError('Could not locate the active CHOICE alternative in source text')
        colon = _skip_trivia(source, offset + len(selected))
        if colon >= len(source) or source[colon] != ':':
            raise ValueError('Could not locate the CHOICE separator in source text')
        value_start = _skip_trivia(source, colon + 1)
        return _value_span(source, value_start, node._cont[selected], payload, parts[1:])
    if node.TYPE in ('SEQUENCE OF', 'SET OF'):
        match = re.fullmatch(r'\[([0-9]+)\]', parts[0])
        if not match:
            raise ValueError('List path must include an item index')
        return _list_value_span(source, offset, node, current, int(match.group(1)), parts[1:])
    raise ValueError('Field path continues beyond an ASN.1 leaf')


def _assignment_value_start(source):
    # Locate ::= outside ASN.1/C comments and quoted values.
    i = 0
    while i < len(source):
        if source.startswith('--', i):
            i = _comment_end(source, i)
        elif source.startswith('/*', i):
            end = source.find('*/', i + 2)
            i = len(source) if end < 0 else end + 2
        elif source[i] == '"':
            _, i = _value_end(source, i)
        elif source.startswith('::=', i):
            return _skip_trivia(source, i + 3)
        else:
            i += 1
    return _skip_trivia(source, 0)


def _preserve_source(source, obj, old_value, updated_value, notation, path_parts):
    """Patch just the selected source span when it is a present value field."""
    try:
        original_start = _assignment_value_start(source)
        original_span = _value_span(source, original_start, obj, old_value, path_parts)
        canonical_span = _value_span(notation, 0, obj, updated_value, path_parts)
        return (source[:original_span[0]] + notation[canonical_span[0]:canonical_span[1]] +
                source[original_span[1]:])
    except (ValueError, IndexError, KeyError, TypeError):
        return None


def edit_value(*, text=None, hex_text=None, type_name=None, module=None,
               schema_release='r19', path, value):
    """Edit one schema-resolved field and return updated ASN.1 notation.

    Exactly one source is accepted: raw ASN.1 text or canonical UPER hex.
    The operation always starts from a parsed value tree, changes one path,
    then serializes and validates patched text through Pycrate. The returned
    tuple also carries that already-validated parsed value so the live adapter
    can encode it without parsing the same updated text again.
    """
    if (text is None) == (hex_text is None):
        raise ValueError('Provide exactly one of text or hex_text')
    if not isinstance(value, str):
        raise ValueError('Edited field value must be text')
    try:
        if text is not None:
            module, obj = parse_value(text, type_name, module, schema_release=schema_release)
            type_name = obj._name
        else:
            if not type_name:
                raise ValueError('A type is required when editing UPER hex')
            compact = re.sub(r'\s+', '', hex_text)
            if compact.lower().startswith('0x'):
                compact = compact[2:]
            if not compact or len(compact) % 2 or not re.fullmatch(r'[0-9a-fA-F]+', compact):
                raise ValueError('Enter an even number of hexadecimal digits')
            module, obj = decode_object(bytes.fromhex(compact), type_name, module,
                                        schema_release=schema_release)
            type_name = obj._name
        # `_replace` copies only the containers along the selected path, so
        # the parsed source tree remains untouched and needs no full deepcopy.
        original = obj.get_val()
        parts = _path_tokens(path, obj._name)
        updated = _replace(obj, original, parts, value)
        obj.set_val(updated)
        expected = copy.deepcopy(obj.get_val())
        notation = obj.to_asn1()
        updated_text = (_preserve_source(text, obj, original, updated, notation, parts)
                        if text is not None else None)
        if updated_text is None:
            updated_text = _updated_text(text, module, type_name, notation)
        _, check = parse_value(updated_text, type_name, module, schema_release=schema_release)
        if check.get_val() != expected:
            updated_text = _updated_text(text, module, type_name, notation)
            _, check = parse_value(updated_text, type_name, module, schema_release=schema_release)
            if check.get_val() != expected:
                raise ValueError('Edited text does not preserve the requested ASN.1 value')
        return updated_text, module, type_name, check
    except Exception as exc:
        if isinstance(exc, ValueError):
            raise
        raise ValueError(str(exc)) from exc
