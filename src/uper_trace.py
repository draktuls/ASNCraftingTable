"""Build field ranges from Pycrate's structured UPER work structure.

No bits are reconstructed from the rendered ASN.1 text or packed bytes here:
Pycrate's ``_to_per_ws`` tree is the source of each field's bit length.
"""
from __future__ import annotations


def _summary(node, value):
    kind = getattr(node, 'TYPE', '')
    if kind == 'NULL':
        return 'NULL'
    if kind in ('SEQUENCE', 'SET') and isinstance(value, dict):
        return f"{len(value)} component{'s' if len(value) != 1 else ''}"
    if kind in ('SEQUENCE OF', 'SET OF') and isinstance(value, (list, tuple)):
        return f"{len(value)} item{'s' if len(value) != 1 else ''}"
    if kind == 'CHOICE' and isinstance(value, tuple) and value:
        return str(value[0])
    if kind == 'OCTET STRING' and getattr(node, '_const_cont', None) is not None and isinstance(value, tuple) and len(value) == 2:
        type_ref, contents = value
        return '0x' + node._get_val_obj(type_ref).to_uper(contents).hex()
    if kind == 'BIT STRING' and isinstance(value, tuple) and len(value) == 2:
        try:
            number, width = int(value[0]), int(value[1])
        except (TypeError, ValueError, OverflowError):
            pass
        else:
            if width >= 0:
                bits = format(number, f'0{width}b') if width else ''
                return "'" + bits + "'B"
    if isinstance(value, (bytes, bytearray)):
        return '0x' + bytes(value).hex()
    if isinstance(value, tuple):
        # Pycrate represents BIT/OCTET STRINGs and some imported values as
        # tuples; keep the concise representation deterministic.
        return repr(value)
    if value is None:
        return 'present'
    return str(value)


def constraint_bounds(constraints):
    if constraints is None:
        return None, None
    entries = list(getattr(constraints, 'root', ()) or ())
    entries.extend(getattr(constraints, 'ext', ()) or ())
    if not entries:
        return None, None
    lows, highs = [], []
    unbounded_low = unbounded_high = False
    for entry in entries:
        low = getattr(entry, 'lb', entry if isinstance(entry, int) else None)
        high = getattr(entry, 'ub', entry if isinstance(entry, int) else None)
        if low is None:
            unbounded_low = True
        else:
            lows.append(int(low))
        if high is None:
            unbounded_high = True
        else:
            highs.append(int(high))
    return (None if unbounded_low or not lows else min(lows),
            None if unbounded_high or not highs else max(highs))


def constraint_ranges(constraints):
    if constraints is None:
        return []
    entries = list(getattr(constraints, 'root', ()) or ())
    entries.extend(getattr(constraints, 'ext', ()) or ())
    result = []
    for entry in entries:
        low = getattr(entry, 'lb', entry if isinstance(entry, int) else None)
        high = getattr(entry, 'ub', entry if isinstance(entry, int) else None)
        if low is None or high is None:
            return []
        pair = [str(int(low)), str(int(high))]
        if pair not in result:
            result.append(pair)
    return result


def edit_metadata(node, value):
    """Return a conservative, schema-derived editing description."""
    kind = getattr(node, 'TYPE', '')
    current = _summary(node, value)
    result = {'current': current}
    if kind == 'INTEGER':
        result['kind'] = 'integer'
        constraints = getattr(node, '_const_val', None)
        low, high = constraint_bounds(constraints)
        if low is not None:
            result['min'] = str(low)
        if high is not None:
            result['max'] = str(high)
        ranges = constraint_ranges(constraints)
        if len(ranges) > 1:
            result['ranges'] = ranges
        return result
    if kind == 'ENUMERATED':
        options = list(getattr(node, '_root', ()) or ())
        options.extend(option for option in (getattr(node, '_ext', ()) or ()) if option not in options)
        if options:
            result.update(kind='enum', options=[str(option) for option in options])
            return result
    elif kind == 'BOOLEAN':
        result['kind'] = 'boolean'
        result['current'] = str(bool(value)).lower()
        return result
    elif kind == 'CHOICE':
        options = list(getattr(node, '_root', ()) or ())
        options.extend(option for option in (getattr(node, '_ext', ()) or ()) if option not in options)
        if options:
            result.update(kind='choice', options=[str(option) for option in options])
            return result
    elif kind == 'BIT STRING':
        if isinstance(value, tuple) and len(value) == 2 and isinstance(value[0], int) and isinstance(value[1], int):
            result['kind'] = 'bits'
            low, high = constraint_bounds(getattr(node, '_const_sz', None))
            if low is not None:
                result['min_length'] = str(low)
            if high is not None:
                result['max_length'] = str(high)
            result['input_hint'] = "'0101'B or 'A0'H"
            return result
    elif kind == 'OCTET STRING':
        if isinstance(value, (bytes, bytearray)) or (getattr(node, '_const_cont', None) is not None
                                                     and isinstance(value, tuple) and len(value) == 2):
            result['kind'] = 'octets'
            low, high = constraint_bounds(getattr(node, '_const_sz', None))
            if low is not None:
                result['min_length'] = str(low)
            if high is not None:
                result['max_length'] = str(high)
            result['input_hint'] = '0xA1B2 or \'A1B2\'H'
            return result
    elif isinstance(value, str):
        result['kind'] = 'text'
        low, high = constraint_bounds(getattr(node, '_const_sz', None))
        if low is not None:
            result['min_length'] = str(low)
        if high is not None:
            result['max_length'] = str(high)
        return result
    return None


def field_trace(obj, bits, structure=None):
    """Return preorder semantic fields with zero-based MSB bit offsets.

    Semantic ranges include their own UPER selector bits. Extra
    ``.$present`` and ``.$choice-selector`` entries make those control bits
    selectable; present OPTIONAL fields also carry both pieces in ``ranges``.
    """
    if structure is None:
        structure = obj._to_per_ws()
    fields = []
    cursor = [0]

    def add(node, path, name, depth, value, start, end):
        result = {'path': path, 'name': name, 'depth': depth,
                  'value': _summary(node, value), 'start': start, 'end': end}
        editable = edit_metadata(node, value)
        if editable is not None:
            result['edit'] = editable
        fields.append(result)
        return result

    def walk(node, env, path, depth, name, value):
        start = cursor[0]
        field = add(node, path, name, depth, value, start, start)
        # Build a descriptor lookup only for semantic children; trace Envelopes
        # with names such as _item_ and Uint control atoms are handled below.
        typ = getattr(node, 'TYPE', '')
        children = list(env)
        if typ == 'CHOICE':
            pair = value
            selected = pair[0] if isinstance(pair, tuple) and pair else None
            child_node = node._cont[selected] if selected is not None and selected in node._cont else None
            v_segments = [item for item in children
                          if item.__class__.__name__ != 'Envelope' and item._name == 'V']
            for child in children:
                child_start = cursor[0]
                if child.__class__.__name__ == 'Envelope' and child_node is not None and child._name == selected:
                    walk(child_node, child, path + '.' + str(selected), depth + 1,
                         str(selected), pair[1])
                elif (child.__class__.__name__ != 'Envelope' and child._name == 'V'
                      and child_node is not None and child_node is not node
                      and len(v_segments) == 1):
                    # Pycrate emits known CHOICE extensions as open-type bytes.
                    # Rebuild the selected schema value's work structure and
                    # overlay its semantic fields on the byte-aligned payload.
                    raw = child.get_val()
                    child_length = _wire_length(child)
                    child_end = child_start + child_length
                    if isinstance(raw, (bytes, bytearray)):
                        payload_start = child_start
                        previous = child_node.get_val()
                        try:
                            child_node.set_val(pair[1])
                            nested = child_node._to_per_ws()
                            nested_bits = nested.get_bl()
                            encoded = nested.to_bytes() or b'\0'
                            if nested_bits > child_length or encoded != bytes(raw):
                                raise ValueError(f'Open type payload differs from {selected} UPER')
                            cursor[0] = payload_start
                            walk(child_node, nested, path + '.' + str(selected), depth + 1,
                                 str(selected), pair[1])
                            # The open type may contain trailing padding to
                            # its octet length; account for it at the wire end.
                            if cursor[0] > child_end:
                                raise ValueError(f'{selected} trace exceeds its open type')
                            cursor[0] = child_end
                        finally:
                            if previous is None:
                                child_node.reset_val()
                            else:
                                child_node.set_val(previous)
                    else:
                        cursor[0] = child_end
                elif (child.__class__.__name__ != 'Envelope' and child._name == 'V'
                      and len(v_segments) > 1):
                    # Fragmented open types are represented by multiple V
                    # atoms; their payload-to-schema mapping is not one range.
                    child_length = _wire_length(child)
                    child_end = child_start + child_length
                    cursor[0] = child_end
                else:
                    child_length = _wire_length(child)
                    child_end = child_start + child_length
                    if child.__class__.__name__ != 'Envelope' and child._name in ('I', 'E'):
                        label = '$choice-selector' if child._name == 'I' else '$extension'
                        selector_value = pair[0] if child._name == 'I' else child.get_val()
                        fields.append({'path': path + '.' + label, 'name': label,
                                       'depth': depth + 1, 'value': str(selector_value),
                                       'start': child_start, 'end': child_end})
                    cursor[0] = child_end
        elif typ in ('SEQUENCE OF', 'SET OF'):
            item_node = getattr(node, '_cont', None)
            item_index = 0
            for child in children:
                child_start = cursor[0]
                if child.__class__.__name__ == 'Envelope' and child._name == '_item_' and item_node is not None:
                    vals = value or []
                    item_val = vals[item_index] if item_index < len(vals) else None
                    child_path = f'{path}[{item_index}]'
                    walk(item_node, child, child_path, depth + 1,
                         f'[{item_index}]', item_val)
                    item_index += 1
                else:
                    child_length = _wire_length(child)
                    child_end = child_start + child_length
                    if child.__class__.__name__ != 'Envelope' and child._name in ('C', 'E'):
                        label = '$length' if child._name == 'C' else '$extension'
                        fields.append({'path': path + '.' + label, 'name': label,
                                       'depth': depth + 1, 'value': str(child.get_val()),
                                       'start': child_start, 'end': child_end})
                    cursor[0] = child_end
        elif typ in ('SEQUENCE', 'SET'):
            vals = value or {}
            cont = getattr(node, '_cont', {})
            optional_ranges = {}
            ext_positions = {}
            ext_bitmap_child = None
            ext_nest = getattr(node, '_ext_nest', ()) or ()
            ext_group_names = {}
            for idx, entry in enumerate(ext_nest):
                if isinstance(entry, list) and entry:
                    group_id = node._ext_ident[entry[0]]
                    ext_group_names[node._ext_group_obj[group_id]._name] = idx
            # The second B after extension marker E, root-option bitmap B,
            # and `big` is Pycrate's extension-presence map.
            big_index = next((i for i, item in enumerate(children)
                              if item.__class__.__name__ != 'Envelope' and item._name == 'big'), None)
            if big_index is not None:
                bitmap = next((item for item in children[big_index + 1:]
                               if item.__class__.__name__ != 'Envelope' and item._name == 'B'), None)
                if bitmap is not None:
                    ext_bitmap_child = bitmap
                    width, value_bits = bitmap.get_bl(), bitmap.get_val()
                    ext_positions = {i: bool((value_bits >> (width - i - 1)) & 1)
                                     for i in range(min(width, len(ext_nest)))}
            for child in children:
                child_start = cursor[0]
                if child.__class__.__name__ == 'Envelope' and child._name in cont and child._name in vals:
                    key = child._name
                    child_field = walk(cont[key], child, path + '.' + key, depth + 1,
                                       key, vals[key])
                    if key in optional_ranges:
                        child_field['ranges'] = [optional_ranges[key],
                                                 [child_field['start'], child_field['end']]]
                elif child.__class__.__name__ == 'Envelope' and ext_positions:
                    ext_index = ext_group_names.get(child._name, -1)
                    if ext_index in ext_positions and ext_positions[ext_index]:
                        entry = ext_nest[ext_index]
                        if isinstance(entry, list):
                            names = entry
                            present = {key: vals[key] for key in names if key in vals}
                            group_id = node._ext_ident[names[0]]
                            group_node = node._ext_group_obj[group_id]
                            field_start = len(fields)
                            walk(group_node, child, path, depth, name, present)
                            # Drop just the artificial group root; the group
                            # components keep their ASN.1 paths and real bits.
                            del fields[field_start]
                        else:
                            cursor[0] += _wire_length(child)
                    else:
                        cursor[0] += _wire_length(child)
                else:
                    child_length = _wire_length(child)
                    child_end = child_start + child_length
                    if (child.__class__.__name__ != 'Envelope' and child._name == 'B'
                            and child is not ext_bitmap_child and getattr(node, '_root_opt', None)):
                        optional = node._root_opt
                        width = child_length
                        bits_value = child.get_val()
                        if width == len(optional):
                            for index, key in enumerate(optional):
                                flag = bool((bits_value >> (width - index - 1)) & 1)
                                flag_start = child_start + index
                                if flag:
                                    optional_ranges[key] = [flag_start, flag_start + 1]
                                fields.append({'path': path + '.' + key + '.$present',
                                               'name': key + ' presence', 'depth': depth + 1,
                                               'value': str(flag).lower(), 'start': flag_start,
                                               'end': flag_start + 1,
                                               'edit': {'kind': 'boolean',
                                                        'current': str(flag).lower()}})
                    elif child.__class__.__name__ != 'Envelope' and child._name == 'E':
                        fields.append({'path': path + '.$extension', 'name': '$extension',
                                       'depth': depth + 1, 'value': str(child.get_val()),
                                       'start': child_start, 'end': child_end})
                    cursor[0] = child_end
        else:
            # Primitive fields are represented by their named Envelope. Walk
            # its wire children directly, including zero-bit NULL values.
            for child in children:
                cursor[0] += _wire_length(child)
        field['end'] = cursor[0]
        return field

    walk(obj, structure, str(obj._name), 0, str(obj._name), obj.get_val())
    if cursor[0] != bits:
        raise ValueError('Pycrate trace does not cover the complete UPER value')
    return fields


def _wire_length(element):
    """Consume unmodeled work-structure elements without recursive get_bl()."""
    if element.__class__.__name__ == 'Envelope':
        if element.get_trans():
            return 0
        return sum(_wire_length(child) for child in element)
    return element.get_bl()
