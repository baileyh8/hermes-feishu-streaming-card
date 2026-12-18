"""Issue 592: Python 3.14 method flags must not hide the exact Base hook."""
from __future__ import annotations

import sys
from types import FunctionType, ModuleType

from hermes_feishu_card import hook_runtime


_PY314_CO_HAS_DOCSTRING = 0x04000000
_PY314_CO_METHOD = 0x08000000


def test_exact_base_hook_available_with_python314_class_method_flags(monkeypatch):
    namespace = {}
    exec(
        compile(
            '''
class BasePlatformAdapter:
    async def _process_message_background(self, event, session_key):
        """Route through the split task body."""
        await self._process_message_in_task(event, session_key)

    async def _process_message_in_task(self, event, session_key):
        return (
            capture_decomposed_base_context,
            finalize_exact_base_no_text,
            self._send_final_text,
        )

    async def _send_final_text(self, *args, **kwargs):
        return (
            prepare_decomposed_base_final_delivery,
            self._record_delivery_obligation,
            self._send_with_retry,
            self._finalize_delivery_obligation,
        )
''',
            "<issue-592-base-adapter>",
            "exec",
        ),
        namespace,
    )
    adapter = namespace["BasePlatformAdapter"]
    background = adapter._process_message_background
    flagged_wrapper = FunctionType(
        background.__code__.replace(
            co_flags=background.__code__.co_flags
            | _PY314_CO_HAS_DOCSTRING
            | _PY314_CO_METHOD
        ),
        background.__globals__,
        background.__name__,
        background.__defaults__,
        background.__closure__,
    )
    adapter._process_message_background = flagged_wrapper

    for package_name in ("gateway", "gateway.platforms"):
        package = ModuleType(package_name)
        package.__path__ = []
        monkeypatch.setitem(sys.modules, package_name, package)
    base_module = ModuleType("gateway.platforms.base")
    base_module.BasePlatformAdapter = adapter
    monkeypatch.setitem(sys.modules, base_module.__name__, base_module)

    assert hook_runtime._exact_base_delivery_hook_available() is True
