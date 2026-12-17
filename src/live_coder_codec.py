"""Small adapter for the project's validated RRC UPER value codec.

This module intentionally delegates ASN.1 parsing, constraints, canonical padding,
and release selection to :mod:`asn1_value` rather than implementing a second codec.
"""
from __future__ import annotations

import re

from asn1_value import decode_object, encode_value
from generator_pkg import release_schema
from generator_pkg.formats import render
from uper_trace import field_trace
from uper_edit import edit_value
from live_schemas import PYCRATE_NAMESPACES


def encode(text: str, *, type_name: str | None = None, module: str | None = None,
           schema_release: str = "r19", _parsed_value=None) -> dict:
    """Encode ASN.1 value notation as UPER and return display-ready metadata."""
    try:
        data, metadata = encode_value(text, type_name, module, engine="pycrate",
                                      schema_release=schema_release, _include_trace=True,
                                      _parsed_value=_parsed_value)
    except Exception as exc:
        if isinstance(exc, ValueError):
            raise
        raise ValueError(str(exc)) from exc
    metadata.setdefault("schema_release", schema_release)
    return {**metadata, "hex": data.hex(),
            "c": render(data, metadata["bits"], "message")["c"],
            "bytes": len(data)}


def edit(*, text: str | None = None, hex_text: str | None = None,
         type_name: str | None = None, module: str | None = None,
         schema_release: str = "r19", path: str, value: str) -> dict:
    """Edit one schema path and return a freshly validated UPER encode result."""
    updated_text, resolved_module, resolved_type, parsed = edit_value(
        text=text, hex_text=hex_text, type_name=type_name, module=module,
        schema_release=schema_release, path=path, value=value)
    result = encode(updated_text, type_name=resolved_type, module=resolved_module,
                    schema_release=schema_release, _parsed_value=(resolved_module, parsed))
    result["text"] = updated_text
    return result


def decode(hex_text: str, *, type_name: str, module: str | None = None,
           schema_release: str = "r19") -> dict:
    """Decode a hex UPER string after validating its spelling and value."""
    compact = re.sub(r"\s+", "", hex_text)
    if compact.lower().startswith("0x"):
        compact = compact[2:]
    if not compact or len(compact) % 2 or not re.fullmatch(r"[0-9a-fA-F]+", compact):
        raise ValueError("Enter an even number of hexadecimal digits")
    data = bytes.fromhex(compact)
    try:
        resolved_module, obj = decode_object(data, type_name, module, schema_release=schema_release)
        structure = obj._to_per_ws()
        bits = structure.get_bl()
        try:
            fields = field_trace(obj, bits, structure)
        except Exception:
            if schema_release in PYCRATE_NAMESPACES:
                raise
            fields = []
        notation = f'value {resolved_module}.{obj._name} ::= {obj.to_asn1()}\n'
    except Exception as exc:
        if isinstance(exc, ValueError):
            raise
        raise ValueError(str(exc)) from exc
    return {"module": resolved_module, "type": type_name, "schema_release": schema_release,
            "hex": data.hex(), "bytes": len(data), "bits": bits,
            "padding_bits": len(data) * 8 - bits, "fields": fields, "text": notation}


def types(schema_release: str = "r19") -> list[dict[str, str]]:
    """Return selectable concrete top-level ASN.1 types for the chosen schema."""
    result = []
    for module, namespace in release_schema.namespaces(schema_release).items():
        for name in namespace._type_:
            obj = getattr(namespace, name.replace("-", "_"))
            if not getattr(obj, "_param", None):
                result.append({"module": module, "type": name})
    return sorted(result, key=lambda item: (item["module"].lower(), item["type"].lower()))
