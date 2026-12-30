"""
Read and write the fields of a chapter without changing what a value says.

A YAML library reads `01234567` as 342391, `22:45` as 1365 and `no` as false,
and writes that. Here such a value stays the text the writer typed.
"""

import json
import re

import yaml

from keep_copy import FRONT, Stop


class AsTyped(str):
    """A value that would come out different. It is written as it was typed."""


class Loader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        names = [key.value for key, _ in node.value if key.value != '<<']
        for name in names:
            if names.count(name) > 1:
                raise Stop(f'There are two fields called {name} in one place. '
                           f'Look at line {node.start_mark.line + 1}.')
        return super().construct_mapping(node, deep)


class Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return isinstance(data, AsTyped) or super().ignore_aliases(data)


def _as_typed(construct):
    def value(loader, node):
        try:
            read = construct(loader, node)
        except ValueError:  # A date of a calendar that the writer made up.
            return AsTyped(node.value)
        same = yaml.safe_dump(read).splitlines()[0] == node.value
        return read if same else AsTyped(node.value)
    return value


for _kind in ('int', 'float', 'bool', 'timestamp'):
    _tag = f'tag:yaml.org,2002:{_kind}'
    Loader.add_constructor(_tag, _as_typed(yaml.SafeLoader.yaml_constructors[_tag]))


Loader.add_constructor('tag:yaml.org,2002:value', lambda loader, node: AsTyped(node.value))


def _text(dumper, text):
    long = '\n' in text or len(text) > 80
    return dumper.represent_scalar('tag:yaml.org,2002:str', text, style='|' if long else None)


Dumper.add_representer(str, _text)
Dumper.add_representer(AsTyped, lambda dumper, text: yaml.ScalarNode(
    dumper.resolve(yaml.ScalarNode, str(text), (True, False)), str(text)))


def load(text):
    return yaml.load(text, Loader)


def dump(data):
    return yaml.dump(data, Dumper=Dumper, default_flow_style=False, allow_unicode=True,
                     sort_keys=False, width=120)


def load_json(text):
    def fields(pairs):
        names = [name for name, _ in pairs]
        for name in names:
            if names.count(name) > 1:
                raise Stop(f'There are two fields called {name} in one place.')
        return dict(pairs)

    def number(typed):
        if repr(float(typed)) != typed:
            raise Stop(f'The number {typed} would be written in another way.')
        return float(typed)

    return json.loads(text, object_pairs_hook=fields, parse_float=number)


def split_markdown(text):
    """The fields of a Markdown chapter, or None without any, and all text under them."""
    found = FRONT.match(text)
    try:
        fields = load(found[2]) if found else None
    except yaml.YAMLError:
        raise Stop('The fields at the top cannot be read.')
    if isinstance(fields, dict):
        return fields, text[found.end():]
    if found and fields is None:
        return {}, text[found.end():]
    if not found and re.match(r'\ufeff?\s*---[ \t]*\r?\n[\w-]+:', text):
        raise Stop('The fields at the top have no line --- under them.')
    return None, text  # A --- at the top is then a line across the page.


def join_markdown(fields, rest):
    """The other way. The text under the fields is not touched."""
    top = f'---\n{dump(fields)}---'
    return (top.replace('\n', '\r\n') if '\r\n' in rest else top) + rest
