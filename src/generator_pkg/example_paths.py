"""Paths for reference files that mirror the ASN.1 examples tree."""


def reference_path(example):
    examples = next(parent for parent in example.parents if parent.name == 'examples')
    return examples.with_name('reference') / example.relative_to(examples)
