from functools import cache

from jinja2 import Template, TemplateError, nodes
from jinja2.exceptions import SecurityError
from jinja2.sandbox import (
    UNSAFE_ASYNC_GENERATOR_ATTRIBUTES,
    UNSAFE_COROUTINE_ATTRIBUTES,
    UNSAFE_FUNCTION_ATTRIBUTES,
    UNSAFE_GENERATOR_ATTRIBUTES,
    UNSAFE_METHOD_ATTRIBUTES,
    SandboxedEnvironment,
)

__all__ = [
    "TemplateError",
    "count_plain_insertions",
    "sandboxed_template",
    "validate_sandboxed_template",
]

_UNSAFE_STATIC_ATTRIBUTES: frozenset[str] = frozenset(
    {
        "mro",
        *UNSAFE_FUNCTION_ATTRIBUTES,
        *UNSAFE_METHOD_ATTRIBUTES,
        *UNSAFE_GENERATOR_ATTRIBUTES,
        *UNSAFE_COROUTINE_ATTRIBUTES,
        *UNSAFE_ASYNC_GENERATOR_ATTRIBUTES,
    }
)


@cache
def _sandboxed_environment(*, lstrip_blocks: bool) -> SandboxedEnvironment:
    return SandboxedEnvironment(lstrip_blocks=lstrip_blocks)


def sandboxed_template(source: str, *, lstrip_blocks: bool = False) -> Template:
    """Compile a Jinja template under Jinja's sandbox restrictions.

    Use this for templates that come from configuration. An expression the
    sandbox rejects raises ``jinja2.exceptions.SecurityError``.
    """
    return _sandboxed_environment(lstrip_blocks=lstrip_blocks).from_string(source)


def validate_sandboxed_template(source: str, *, lstrip_blocks: bool = False) -> str:
    """Validate that ``source`` compiles and accesses no sandbox-forbidden attributes.

    Raises ``jinja2.TemplateSyntaxError`` on malformed syntax (and top-level
    unknown filters/tests; filters inside conditionals are resolved by Jinja at
    render time) and ``jinja2.exceptions.SecurityError`` on static dot-access to
    private or internal Python attributes.
    """
    env = _sandboxed_environment(lstrip_blocks=lstrip_blocks)
    ast = env.parse(source)
    for node in ast.find_all(nodes.Getattr):
        if node.attr.startswith("_") or node.attr in _UNSAFE_STATIC_ATTRIBUTES:
            raise SecurityError("access to private or internal attribute is unsafe.")
    env.from_string(source)
    return source


def count_plain_insertions(source: str, variable: str) -> int | None:
    """Count plain ``{{ variable }}`` insertions in a template.

    Returns ``None`` when ``variable`` is used any other way than inserted as
    is or tested in an ``if``, or when an insertion sits anywhere but at the
    top level or inside an ``if`` (a loop, macro or filter block could repeat
    or change it), so callers can require that its value is inserted verbatim.
    """
    ast = _sandboxed_environment(lstrip_blocks=False).parse(source)
    count = 0

    def walk(node: nodes.Node, *, plain_context: bool) -> bool:
        nonlocal count
        if isinstance(node, nodes.Output):
            for child in node.nodes:
                if _is_name(child, variable):
                    if not plain_context:
                        return False
                    count += 1
                elif not walk(child, plain_context=False):
                    return False
            return True
        if isinstance(node, (nodes.If, nodes.CondExpr)) and _is_name(
            node.test, variable
        ):
            children = node.iter_child_nodes(exclude=("test",))
        elif _is_name(node, variable):
            return False
        else:
            children = node.iter_child_nodes()
        # Only the template and if-branches keep an insertion plain.
        keeps_plain = plain_context and isinstance(node, (nodes.Template, nodes.If))
        return all(walk(child, plain_context=keeps_plain) for child in children)

    return count if walk(ast, plain_context=True) else None


def _is_name(node: nodes.Node, variable: str) -> bool:
    return isinstance(node, nodes.Name) and node.name == variable
