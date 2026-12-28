"""Single-use presentation handoff on Hermes' own admitted events.

No execution registry: the original admission maps, marker moves and Base ledger
remain authoritative. Only the pinned native topology may transfer a frozen
terminal payload across Tasks; ordinary task-local staging is unchanged.
"""

from __future__ import annotations

import asyncio
from contextvars import ContextVar
from dataclasses import dataclass, field, fields, is_dataclass
import dis
from functools import wraps
from hashlib import sha256
import importlib
import inspect
import json
import os
from pathlib import Path
import stat
import sys
from time import monotonic
from types import CodeType, ModuleType
from typing import Any, Awaitable, Callable
import weakref

from . import completion_diagnostics
from .admission_topology_0226 import (
    CORE_HASHES as _V0226_CORE_HASHES,
    CORE_HASHES_0227 as _V0227_CORE_HASHES,
    CORE_HASHES_0230 as _V0230_CORE_HASHES,
    CORE_HASHES_0231 as _V0231_CORE_HASHES,
    CORE_HASHES_0232 as _V0232_CORE_HASHES,
    CORE_HASHES_0233 as _V0233_CORE_HASHES,
    CORE_HASHES_0234 as _V0234_CORE_HASHES,
    CORE_HASHES_0235 as _V0235_CORE_HASHES,
    CORE_HASHES_0236 as _V0236_CORE_HASHES,
    CORE_HASHES_103 as _V103_CORE_HASHES,
    CORE_HASHES_104 as _V104_CORE_HASHES,
    CORE_HASHES_108 as _V108_CORE_HASHES,
    CORE_HASHES_110 as _V110_CORE_HASHES,
    CORE_HASHES_111 as _V111_CORE_HASHES,
    CORE_HASHES_112 as _V112_CORE_HASHES,
    CORE_HASHES_102 as _V102_CORE_HASHES,
    CORE_HASHES_100 as _V100_CORE_HASHES,
    DECORATED_0230 as _V0230_DECORATED,
    DECORATED_0231 as _V0231_DECORATED,
    DECORATED_0232 as _V0232_DECORATED,
    DECORATED_0233 as _V0233_DECORATED,
    DECORATED_0234 as _V0234_DECORATED,
    DECORATED_0235 as _V0235_DECORATED,
    DECORATED_0236 as _V0236_DECORATED,
    DECORATED_103 as _V103_DECORATED,
    DECORATED_104 as _V104_DECORATED,
    DECORATED_108 as _V108_DECORATED,
    DECORATED_110 as _V110_DECORATED,
    DECORATED_111 as _V111_DECORATED,
    DECORATED_112 as _V112_DECORATED,
    DECORATED_102 as _V102_DECORATED,
    DECORATED_100 as _V100_DECORATED,
    FUNCTIONS_0230 as _V0230_FUNCTIONS,
    FUNCTIONS_0231 as _V0231_FUNCTIONS,
    FUNCTIONS_0232 as _V0232_FUNCTIONS,
    FUNCTIONS_0233 as _V0233_FUNCTIONS,
    FUNCTIONS_0234 as _V0234_FUNCTIONS,
    FUNCTIONS_0235 as _V0235_FUNCTIONS,
    FUNCTIONS_0236 as _V0236_FUNCTIONS,
    FUNCTIONS_103 as _V103_FUNCTIONS,
    FUNCTIONS_104 as _V104_FUNCTIONS,
    FUNCTIONS_108 as _V108_FUNCTIONS,
    FUNCTIONS_110 as _V110_FUNCTIONS,
    FUNCTIONS_111 as _V111_FUNCTIONS,
    FUNCTIONS_112 as _V112_FUNCTIONS,
    FUNCTIONS_102 as _V102_FUNCTIONS,
    FUNCTIONS_100 as _V100_FUNCTIONS,
    OPTIONAL_MODULES_0230 as _V0230_OPTIONAL_MODULES,
    OPTIONAL_MODULES_0231 as _V0231_OPTIONAL_MODULES,
    OPTIONAL_MODULES_0232 as _V0232_OPTIONAL_MODULES,
    OPTIONAL_MODULES_0233 as _V0233_OPTIONAL_MODULES,
    OPTIONAL_MODULES_0234 as _V0234_OPTIONAL_MODULES,
    OPTIONAL_MODULES_0235 as _V0235_OPTIONAL_MODULES,
    OPTIONAL_MODULES_0236 as _V0236_OPTIONAL_MODULES,
    OPTIONAL_MODULES_103 as _V103_OPTIONAL_MODULES,
    OPTIONAL_MODULES_104 as _V104_OPTIONAL_MODULES,
    OPTIONAL_MODULES_108 as _V108_OPTIONAL_MODULES,
    OPTIONAL_MODULES_110 as _V110_OPTIONAL_MODULES,
    OPTIONAL_MODULES_111 as _V111_OPTIONAL_MODULES,
    OPTIONAL_MODULES_112 as _V112_OPTIONAL_MODULES,
    OPTIONAL_MODULES_102 as _V102_OPTIONAL_MODULES,
    OPTIONAL_MODULES_100 as _V100_OPTIONAL_MODULES,
    SOURCE_HASHES_0227 as _V0227_SOURCE_HASHES,
    SOURCE_HASHES_0230 as _V0230_SOURCE_HASHES,
    SOURCE_HASHES_0231 as _V0231_SOURCE_HASHES,
    SOURCE_HASHES_0232 as _V0232_SOURCE_HASHES,
    SOURCE_HASHES_0233 as _V0233_SOURCE_HASHES,
    SOURCE_HASHES_0234 as _V0234_SOURCE_HASHES,
    SOURCE_HASHES_0235 as _V0235_SOURCE_HASHES,
    SOURCE_HASHES_0236 as _V0236_SOURCE_HASHES,
    SOURCE_HASHES_103 as _V103_SOURCE_HASHES,
    SOURCE_HASHES_104 as _V104_SOURCE_HASHES,
    SOURCE_HASHES_108 as _V108_SOURCE_HASHES,
    SOURCE_HASHES_110 as _V110_SOURCE_HASHES,
    SOURCE_HASHES_111 as _V111_SOURCE_HASHES,
    SOURCE_HASHES_112 as _V112_SOURCE_HASHES,
    SOURCE_HASHES_102 as _V102_SOURCE_HASHES,
    SOURCE_HASHES_100 as _V100_SOURCE_HASHES,
)

# Public provenance names for pinned-source contract tests.
CORE_HASHES_0227 = _V0227_CORE_HASHES
CORE_HASHES_0230 = _V0230_CORE_HASHES


_ATTR = "_hfc_admission_display_completion"
TTL_SECONDS = 75.0
SOURCE_HASHES: dict[str, str] = {
    "gateway.session_ingress": "fc8b666f74aa430c832c973e64a6b6332ae8c0c43ac5d3b69766debf31fb8dd4",
    "gateway.session_authority": "e5f3f9b24ccb765dc7fccb98d9c61bed359e3b1da3a73c855c713be425df5d7c",
}
# Whole-file cohorts, never independent per-file allowlists. The second pair is
# byte-identical at cf4f3a7396, rc.2-v0.22.3, v0.22.4 (4d04303818b6), and
# main 4e58c721c8cf. Loaded functions are still checked against these exact bytes.
SOURCE_COHORTS: tuple[dict[str, str], ...] = (
    SOURCE_HASHES,
    {
        "gateway.session_ingress": "65013d22cda6f8d8ced1be8634b03ba38ea44c3381e3bf2cf41830e19cfdd5ad",
        "gateway.session_authority": "7c48eb3639cc37121fd1b6f48cdad862f013396080a900c39dd4f7fbf18249a7",
    },
    {
        # v0.22.5 (bf0203a7): only the managed-worker call name and the
        # post-history keep_from_discard await changed; the verified admission
        # functions and Base extraction seam remain byte-for-byte compatible.
        "gateway.session_ingress": "e8b038cbaff9eaced033051b14cf6973395b16106c23c1af1034d281bae467b8",
        "gateway.session_authority": "f6eba4d4e17f35e9bcaaf664d1dece93bca8ceccddba3d6d2ad99aa7983bb15f",
    },
    {
        # Issue 471: 9b904dcc22 changes route/claim refusal and automation
        # ownership upstream. Accept only this complete source pair; the
        # original row, live owner, generation, epoch and ACK gates still apply.
        "gateway.session_ingress": "06b27f2312014adbfb98dccda06c3e69ccdb9182d8103d29d858631722acdd2e",
        "gateway.session_authority": "c8bd11dbdda29b04a8ebf54e6471be197602615c9549e9dd5cea7e01c6df4f59",
    },
)
# v0.22.6 also requires its producer/callback dependency closure at runtime.
SOURCE_COHORTS += (_V0226_CORE_HASHES,)
# v0.22.7 changes the authority/producer/Base files while retaining the same
# admission extraction seam. Its own whole-file closure is verified below.
SOURCE_COHORTS += (_V0227_CORE_HASHES,)
# v0.23.0 keeps the v0.22.7 ingress, changes authority's settlement/delivery
# topology and adds the bot-loop guard. Its whole-file closure is verified at
# detection time and its loaded helpers are bound again at runtime.
SOURCE_COHORTS += (_V0230_CORE_HASHES,)
# v0.23.1 (3b42157858) drifts 17 of the 31 closure files while the admission
# functions, the Base extraction seam and the settlement/delivery topology
# stay byte-compatible (issue #520). Its own whole-file closure and loaded
# bindings are verified through the same 0.23 topology contract as 0.23.0.
SOURCE_COHORTS += (_V0231_CORE_HASHES,)
# v0.23.2 keeps the same admission function names while pinning the
# extracted ledger and bind_turn source closure (issue #532).
SOURCE_COHORTS += (_V0232_CORE_HASHES,)
# v0.23.3 replaces hermes_state_runtime and authority.db with the
# persistence_assembly.Persistence handle and repository interfaces (#537).
SOURCE_COHORTS += (_V0233_CORE_HASHES,)
# v0.23.4 keeps the v0.23.3 Persistence handle and SQLite repository layout
# while adding retry_input in persistence.authority.vocabulary (#553).
SOURCE_COHORTS += (_V0234_CORE_HASHES,)
SOURCE_COHORTS += (_V0235_CORE_HASHES,)
# v0.23.6 keeps the v0.23.5 admission functions and Persistence owner while
# updating the exact Gateway/Persistence source bytes and display carriers.
SOURCE_COHORTS += (_V0236_CORE_HASHES,)
# v1.0.3 keeps the same admission ownership and loaded bindings.
SOURCE_COHORTS += (_V103_CORE_HASHES,)
# v1.0.4 keeps the same admission ownership and loaded bindings.
SOURCE_COHORTS += (_V104_CORE_HASHES,)
# v1.0.8 keeps the same admission ownership and loaded bindings.
SOURCE_COHORTS += (_V108_CORE_HASHES,)
# v1.1.0 keeps the same admission ownership and loaded bindings.
SOURCE_COHORTS += (_V110_CORE_HASHES,)
# v1.1.1 keeps the same admission ownership and loaded bindings.
SOURCE_COHORTS += (_V111_CORE_HASHES,)
# v1.1.2 keeps the same admission ownership and loaded bindings.
SOURCE_COHORTS += (_V112_CORE_HASHES,)
# v1.0.2 predates the v1.0.3 config migration but keeps the admission topology.
SOURCE_COHORTS += (_V102_CORE_HASHES,)
# v1.0.0 keeps the v0.23.6 admission functions and Persistence owner while
# updating the exact Gateway/Persistence bytes for the released 1.x line.
SOURCE_COHORTS += (_V100_CORE_HASHES,)

Finish = Callable[[Any, bool], Awaitable[None]]


def _shape(code: CodeType) -> Any:
    return (
        code.co_code,
        code.co_names,
        code.co_varnames,
        code.co_argcount,
        code.co_kwonlyargcount,
        code.co_posonlyargcount,
        code.co_flags,
        code.co_freevars,
        code.co_cellvars,
        code.co_stacksize,
        code.co_nlocals,
        getattr(code, "co_exceptiontable", b""),
        tuple(_shape(v) if isinstance(v, CodeType) else v for v in code.co_consts),
    )


def _source_code(
    source: str | bytes, filename: str, name: str, owner: str | None = None
) -> CodeType:
    # Compile the complete module without executing imports. CPython's symbol
    # table distinguishes imported globals; isolated function ASTs lose that.
    code = compile(source, filename, "exec", dont_inherit=True)
    return _compiled_code(code, name, owner)


def _is_overload_stub(code: CodeType) -> bool:
    """True for a ``...``/``return None`` typing stub, not a concrete body."""
    ignored = {"RESUME", "CACHE", "NOP", "EXTENDED_ARG", "COPY_FREE_VARS", "MAKE_CELL"}
    instructions = [
        instruction for instruction in dis.get_instructions(code)
        if instruction.opname not in ignored
    ]
    if (
        len(instructions) >= 2
        and instructions[0].opname == "LOAD_CONST"
        and instructions[0].argval is Ellipsis
        and instructions[1].opname == "POP_TOP"
    ):
        instructions = instructions[2:]
    if len(instructions) == 1:
        instruction = instructions[0]
        return instruction.opname == "RETURN_CONST" and instruction.argval is None
    return (
        len(instructions) == 2
        and instructions[0].opname == "LOAD_CONST"
        and instructions[0].argval is None
        and instructions[1].opname == "RETURN_VALUE"
    )


def _is_overload_stub_code(code: CodeType) -> bool:
    return _is_overload_stub(code)


def _compiled_code(code: CodeType, name: str, owner: str | None = None) -> CodeType:
    if owner is not None:
        code = next(
            v for v in code.co_consts if isinstance(v, CodeType) and v.co_name == owner
        )
    found = [
        v for v in code.co_consts if isinstance(v, CodeType) and v.co_name == name
    ]
    if len(found) != 1:
        # Drop typing-only overload stubs; two real bodies stay ambiguous.
        found = [v for v in found if not _is_overload_stub(v)]
    if len(found) != 1:
        raise StopIteration(name)
    return found[0]


def _original(function: Any) -> Any:
    return getattr(function, "_hfc_completion_original", function)


def _verified() -> tuple[ModuleType, ModuleType] | None:
    modules = []
    cohorts = SOURCE_COHORTS
    root = None
    for name, functions in (
        (
            "gateway.session_ingress",
            (
                "_hand_over_turn_marker",
                "_move_marker",
                "deliver_response",
                "deliver_settled",
                "execute_admission",
                "dispatch_shared_busy",
            ),
        ),
        (
            "gateway.session_authority",
            (
                "_schedule",
                "_drain",
                "_resolve_settled_waiter",
                "_execute_claimed",
                "_stamp_claim",
            ),
        ),
    ):
        module = sys.modules.get(name)
        if module is None:
            return None
        try:
            filename = module.__file__
            if not isinstance(filename, str):
                return None
            path = Path(filename)
            before = path.lstat()
            if not stat.S_ISREG(before.st_mode) or before.st_size > 256 * 1024:
                return None
            raw = path.read_bytes()
            after = path.lstat()
            if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev,
                after.st_ino,
                after.st_size,
                after.st_mtime_ns,
            ):
                return None
            digest = sha256(raw).hexdigest()
            cohorts = tuple(cohort for cohort in cohorts if cohort[name] == digest)
            if not cohorts:
                return None
            current_root = path.resolve().parent.parent
            if root is not None and current_root != root:
                return None
            root = current_root
            compiled_module = compile(raw, str(path), "exec", dont_inherit=True)
            for function_name in functions:
                owner = (
                    module.SessionAuthority
                    if name == "gateway.session_authority"
                    else module
                )
                original = _original(getattr(owner, function_name, None))
                if not inspect.iscoroutinefunction(original) and function_name not in {
                    "_move_marker",
                    "_schedule",
                    "_resolve_settled_waiter",
                    "_stamp_claim",
                }:
                    return None
                if (
                    not callable(original)
                    or Path(original.__code__.co_filename).resolve() != path.resolve()
                ):
                    return None
                scope = (
                    "SessionAuthority" if name == "gateway.session_authority" else None
                )
                expected = _compiled_code(compiled_module, function_name, scope)
                if _shape(original.__code__) != _shape(expected):
                    return None
        except (
            OSError,
            AttributeError,
            KeyError,
            StopIteration,
            SyntaxError,
            TypeError,
            ValueError,
        ):
            return None
        modules.append(module)
    if _V0226_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(root, modules[0], modules[1]):
            return None
    elif _V0227_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V0227_SOURCE_HASHES
        ):
            return None
    elif _V0230_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V0230_SOURCE_HASHES,
            functions=_V0230_FUNCTIONS,
            decorated=_V0230_DECORATED,
            optional_modules=_V0230_OPTIONAL_MODULES,
        ):
            return None
    elif _V0231_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V0231_SOURCE_HASHES,
            functions=_V0231_FUNCTIONS,
            decorated=_V0231_DECORATED,
            optional_modules=_V0231_OPTIONAL_MODULES,
        ):
            return None
    elif _V0232_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V0232_SOURCE_HASHES,
            functions=_V0232_FUNCTIONS,
            decorated=_V0232_DECORATED,
            optional_modules=_V0232_OPTIONAL_MODULES,
        ):
            return None
    elif _V0233_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V0233_SOURCE_HASHES,
            functions=_V0233_FUNCTIONS,
            decorated=_V0233_DECORATED,
            optional_modules=_V0233_OPTIONAL_MODULES,
        ):
            return None
    elif _V0234_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V0234_SOURCE_HASHES,
            functions=_V0234_FUNCTIONS,
            decorated=_V0234_DECORATED,
            optional_modules=_V0234_OPTIONAL_MODULES,
        ):
            return None
    elif _V0235_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V0235_SOURCE_HASHES,
            functions=_V0235_FUNCTIONS,
            decorated=_V0235_DECORATED,
            optional_modules=_V0235_OPTIONAL_MODULES,
        ):
            return None
    elif _V0236_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V0236_SOURCE_HASHES,
            functions=_V0236_FUNCTIONS,
            decorated=_V0236_DECORATED,
            optional_modules=_V0236_OPTIONAL_MODULES,
        ):
            return None
    elif _V103_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V103_SOURCE_HASHES,
            functions=_V103_FUNCTIONS,
            decorated=_V103_DECORATED,
            optional_modules=_V103_OPTIONAL_MODULES,
        ):
            return None
    elif _V104_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V104_SOURCE_HASHES,
            functions=_V104_FUNCTIONS,
            decorated=_V104_DECORATED,
            optional_modules=_V104_OPTIONAL_MODULES,
        ):
            return None
    elif _V108_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V108_SOURCE_HASHES,
            functions=_V108_FUNCTIONS,
            decorated=_V108_DECORATED,
            optional_modules=_V108_OPTIONAL_MODULES,
        ):
            return None
    elif _V110_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V110_SOURCE_HASHES,
            functions=_V110_FUNCTIONS,
            decorated=_V110_DECORATED,
            optional_modules=_V110_OPTIONAL_MODULES,
        ):
            return None
    elif _V111_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V111_SOURCE_HASHES,
            functions=_V111_FUNCTIONS,
            decorated=_V111_DECORATED,
            optional_modules=_V111_OPTIONAL_MODULES,
        ):
            return None
    elif _V112_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V112_SOURCE_HASHES,
            functions=_V112_FUNCTIONS,
            decorated=_V112_DECORATED,
            optional_modules=_V112_OPTIONAL_MODULES,
        ):
            return None
    elif _V102_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V102_SOURCE_HASHES,
            functions=_V102_FUNCTIONS,
            decorated=_V102_DECORATED,
            optional_modules=_V102_OPTIONAL_MODULES,
        ):
            return None
    elif _V100_CORE_HASHES in cohorts:
        from .admission_topology_0226 import verified
        if root is None or not verified(
            root, modules[0], modules[1], _V100_SOURCE_HASHES,
            functions=_V100_FUNCTIONS,
            decorated=_V100_DECORATED,
            optional_modules=_V100_OPTIONAL_MODULES,
        ):
            return None
    return modules[0], modules[1]


def _verified_with_mode() -> tuple[ModuleType, ModuleType, bool] | None:
    verified = _verified()
    if verified is None:
        return None
    authority_mod = verified[1]
    persistence_mode = (
        callable(getattr(authority_mod, "admission_row", None))
        and callable(getattr(authority_mod, "authority_persistence", None))
    )
    return verified[0], authority_mod, persistence_mode


def mode(values: dict[str, Any]) -> str:
    """ordinary, handoff, or native (unknown admitted execution must fail open)."""
    ingress = sys.modules.get("gateway.session_ingress")
    if ingress is None:
        return "ordinary"
    flag = getattr(ingress, "executing_admission", None)
    try:
        active = isinstance(flag, ContextVar) and flag.get() is True
    except LookupError:
        active = False
    if not active:
        return (
            "native"
            if getattr(values.get("event"), "_claimed_owner", None)
            else "ordinary"
        )
    return "handoff" if _verified() is not None else "native"


def _text(value: Any, *, empty: bool = False) -> str | None:
    return (
        value
        if isinstance(value, str)
        and len(value) <= 256
        and (empty or bool(value.strip()))
        else None
    )


def _route(event: Any, profile: str) -> tuple[str, ...] | None:
    source = getattr(event, "source", None)
    platform = getattr(source, "platform", None)
    if str(getattr(platform, "value", platform)) != "feishu":
        return None
    source_profile = getattr(source, "profile_id", None) or getattr(
        source, "profile", None
    )
    if source_profile and source_profile != profile:
        return None
    values = (
        _text(profile),
        _text(getattr(source, "chat_id", None)),
        _text(getattr(source, "thread_id", "") or "", empty=True),
        _text(getattr(source, "user_id", None)),
        _text(getattr(event, "message_id", None)),
    )
    return (
        tuple(v for v in values if v is not None)
        if all(v is not None for v in values)
        else None
    )


@dataclass(repr=False)
class Completion:
    stage: dict[str, Any]
    route: tuple[str, ...]
    runner: Any
    adapter: Any
    producer: Any
    source_event: Any
    authority_owner: tuple[str, int]
    runtime_generation: int
    session_key: str
    physical_session: str
    native_response: str
    expires: float
    state: str = "prepared"
    admission_id: str = ""
    authority: Any = None
    epoch: Any = None
    live: Any = None
    app_id: str = ""
    profile_source: str = ""
    turn_outcome: Any = None
    instance_id: str = ""
    authority_profile: str = ""
    db: Any = None
    target: Any = None
    diagnostic_emitted: bool = False
    persistence_mode: bool = field(default=False, repr=False)
    bound_store: Any = field(default=None, repr=False)
    holder: Any = field(default=None, repr=False)

    def abort(self) -> None:
        self.state = "closed"
        self.stage.clear()

    def fresh(self) -> bool:
        return self.state in {"prepared", "offered"} and monotonic() < self.expires


def _current(offer: Completion) -> bool:
    runner = offer.runner()
    try:
        return (
            runner is not None
            and runner._is_session_run_current(
                offer.session_key, offer.runtime_generation
            )
            is True
        )
    except Exception:
        return False


def _base_extractor(adapter: Any) -> CodeType | None:
    """Bind the actual post-extraction caller to the reversible exact seam."""
    from .install import admission_extraction

    try:
        function = adapter._extract_response_content
        code = function.__func__.__code__
        ingress = sys.modules["gateway.session_ingress"]
        path = Path(code.co_filename)
        if (
            function.__self__ is not adapter
            or path.resolve()
            != Path(str(ingress.__file__)).resolve().parent / "platforms" / "base.py"
        ):
            return None
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_size > 1024 * 1024:
            return None
        source = path.read_text(encoding="utf-8")
        after = path.lstat()
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
        ):
            return None
        expected_source = admission_extraction.apply(source)
        if "capture_admission_base_extraction" not in code.co_names:
            return None
        expected = _source_code(
            expected_source,
            str(path),
            "_extract_response_content",
            "BasePlatformAdapter",
        )
        return code if _shape(code) == _shape(expected) else None
    except (
        OSError,
        AttributeError,
        KeyError,
        StopIteration,
        SyntaxError,
        TypeError,
        ValueError,
    ):
        return None


def _on_stack(code: CodeType | None) -> bool:
    if code is None:
        return False
    frame = inspect.currentframe()
    try:
        while frame is not None:
            if frame.f_code is code:
                return True
            frame = frame.f_back
    finally:
        del frame
    return False


def _claim_frame(ingress: ModuleType) -> dict[str, Any] | None:
    frame = inspect.currentframe()
    try:
        claimed_code = getattr(
            getattr(ingress, "_execute_claimed", None), "__code__", None
        )
        while frame is not None:
            code = frame.f_code
            if code is ingress.execute_admission.__code__:
                return dict(frame.f_locals)
            if claimed_code is not None and code is claimed_code:
                caller = frame.f_back
                if caller is None or caller.f_code is not ingress.execute_admission.__code__:
                    return None
                if any(
                    frame.f_locals.get(name) is not caller.f_locals.get(name)
                    for name in ("authority", "ref", "row")
                ):
                    return None
                claim = dict(caller.f_locals)
                claim["event"] = frame.f_locals.get("event")
                return claim
            frame = frame.f_back
    finally:
        del frame
    return None


def _authority_store(authority: Any, *, persistence_mode: bool) -> Any:
    if not persistence_mode:
        return getattr(authority, "db", None)
    persistence_mod = sys.modules.get("gateway.session_persistence")
    assembly_mod = sys.modules.get("persistence_assembly")
    context_mod = sys.modules.get("persistence.core.context")
    admissions_mod = sys.modules.get("persistence.authority.admissions")
    sqlite_backend_mod = sys.modules.get("persistence.sqlite._backend")
    sqlite_admissions_mod = sys.modules.get("persistence.sqlite.authority.admissions")
    sqlite_runtime_mod = sys.modules.get("persistence.sqlite.authority.runtime")
    sqlite_admission_store_mod = sys.modules.get("persistence.sqlite.authority._admission_store")
    sqlite_runtime_helper_mod = sys.modules.get("persistence.sqlite.authority._runtime")
    sqlite_ends_mod = sys.modules.get("persistence.sqlite.authority._runtime_ends")
    if (
        persistence_mod is None
        or assembly_mod is None
        or context_mod is None
        or admissions_mod is None
        or sqlite_backend_mod is None
        or sqlite_admissions_mod is None
        or sqlite_runtime_mod is None
        or sqlite_admission_store_mod is None
        or sqlite_runtime_helper_mod is None
        or sqlite_ends_mod is None
    ):
        return None
    store = persistence_mod.authority_persistence(authority)
    if (
        type(store) is not assembly_mod.Persistence
        or getattr(store, "read_only", None) is not False
        or getattr(store, "_release", None) is None
        or type(getattr(store, "scope", None)) is not context_mod.ProfileScope
        or "runtime" in vars(store)
        or "admissions" in vars(store)
        or "_bound_store" in vars(store)
        or "serves_same_store" in vars(store)
    ):
        return None
    bound_store: Any = getattr(store, "_store", None)
    if bound_store is None:
        return None
    if (
        type(bound_store) is not sqlite_backend_mod.SQLiteStore
        or getattr(bound_store, "read_only", None) is not False
        or type(getattr(bound_store, "scope", None)) is not context_mod.ProfileScope
        or bound_store.scope != store.scope
        or bound_store.scope.hermes_home_key != store.scope.hermes_home_key
        or Path(bound_store.scope.profile_dir).resolve() != Path(store.scope.profile_dir).resolve()
        or Path(bound_store.store_path).resolve() != Path(store.scope.profile_dir).resolve() / "state.db"
    ):
        return None
    admissions_repo = store.admissions
    runtime_repo = store.runtime
    if (
        type(admissions_repo) is not sqlite_admissions_mod.SQLiteAdmissionRepository
        or type(runtime_repo) is not sqlite_runtime_mod.SQLiteSessionRuntimeRepository
        or admissions_repo._store is not bound_store
        or runtime_repo._store is not bound_store
        or "get" in vars(admissions_repo)
        or "current_epoch" in vars(runtime_repo)
    ):
        return None
    holder = getattr(bound_store, "_held", None)
    if (
        holder is None
        or bound_store.holder(reacquire=False) is not holder
        or getattr(holder, "read_only", True) is not False
        or getattr(holder, "_db_replaced", False)
        or getattr(holder, "_db_wal_generation_lost", False)
        or getattr(holder, "_read_conns_closed", False)
        or Path(holder.db_path).resolve() != Path(bound_store.store_path).resolve()
        or holder._db_file_was_replaced()
    ):
        return None
    return store


def _get_admission_row(
    store_or_db: Any, admission_id: str, *, persistence_mode: bool = False
) -> dict[str, Any] | None:
    if not persistence_mode:
        get_session_admission = importlib.import_module(
            "hermes_state_runtime"
        ).get_session_admission
        row = get_session_admission(store_or_db, admission_id=admission_id)
        return row if isinstance(row, dict) else None
    record = store_or_db.admissions.get(admission_id=admission_id)
    if record is None:
        return None
    admissions_mod = sys.modules.get("persistence.authority.admissions")
    authority_mod = sys.modules.get("gateway.session_authority")
    if (
        admissions_mod is None
        or authority_mod is None
        or type(record) is not admissions_mod.AdmissionRecord
    ):
        return None
    row = authority_mod.admission_row(record)
    return row if isinstance(row, dict) else None


def _runtime_epoch_current(
    db: Any, epoch: Any, instance_id: str
) -> bool:
    """Read the current native owner; terminal rows retain their historical epoch."""
    try:
        assembly_mod = sys.modules.get("persistence_assembly")
        if assembly_mod is not None and type(db) is getattr(assembly_mod, "Persistence", None):
            if type(epoch) is not int or _text(instance_id) is None:
                return False
            holder = db._store._held
            if holder._db_file_was_replaced():
                return False
            current = db.runtime.current_epoch()
            if holder._db_file_was_replaced():
                return False
            return type(current) is int and current == epoch
        with db._read_ctx() as connection:
            row = connection.execute(
                "SELECT epoch, instance_id FROM runtime_epoch WHERE singleton=1"
            ).fetchone()
        return (
            row is not None
            and type(epoch) is int
            and row[0] == epoch
            and _text(instance_id) is not None
            and row[1] == instance_id
        )
    except Exception:
        return False


def _authority_current(
    offer: Completion, *, started: bool, producer_task: Any = None
) -> bool:
    authority = offer.authority() if offer.authority is not None else None
    live = offer.live() if offer.live is not None else None
    verified_info = _verified_with_mode()
    if authority is None or live is None or verified_info is None:
        return False
    _, authority_mod, persistence_mode = verified_info
    if bool(getattr(offer, "persistence_mode", False)) is not persistence_mode:
        return False
    try:
        cls = authority_mod.SessionAuthority
        if any(
            getattr(authority, name).__func__ is not getattr(cls, name)
            for name in (
                "_schedule",
                "_drain",
                "_resolve_settled_waiter",
                "_execute_claimed",
                "_stamp_claim",
            )
        ):
            return False
        store_or_db = _authority_store(authority, persistence_mode=persistence_mode)
        if (
            authority.epoch != offer.epoch
            or authority.runner is not offer.runner()
            or authority.retiring
            or authority.instance_id != offer.instance_id
            or authority.profile_id != offer.authority_profile
            or store_or_db is None
            or offer.db is None
            or store_or_db is not offer.db()
            or (
                persistence_mode
                and (
                    offer.bound_store is None
                    or store_or_db._store is not offer.bound_store()
                    or offer.holder is None
                    or store_or_db._store._held is not offer.holder()
                )
            )
            or not _runtime_epoch_current(
                store_or_db, offer.epoch, offer.instance_id
            )
            or authority.sessions.get(offer.authority_owner[0]) is not live
            or not _live_route_matches(live.source, offer.route)
            or live.route != offer.session_key
            or getattr(live, "superseded", False)
            or getattr(offer.adapter(), "_app_id", None) != offer.app_id
            or not _current(offer)
        ):
            return False
        row = _get_admission_row(
            store_or_db, offer.admission_id, persistence_mode=persistence_mode
        )
        if (
            not isinstance(row, dict)
            or row.get("admission_id") != offer.admission_id
            or row.get("target_session_id") != offer.authority_owner[0]
            or row.get("generation") != offer.authority_owner[1]
            or row.get("owner_epoch") != offer.epoch
            or not _row_route_matches(row, offer)
        ):
            return False
        if started:
            execution = live.event_stream.execution
            active_task = producer_task if producer_task is not None else asyncio.current_task()
            return (
                row.get("status") == "started"
                and active_task is not None
                and live.task is active_task
                and not active_task.done()
                and authority.executing.get(offer.authority_owner[0])
                == offer.authority_owner[1]
                and execution
                == {
                    "authority_epoch": offer.epoch,
                    "execution_generation": offer.authority_owner[1],
                    "admission_id": offer.admission_id,
                }
            )
        outcome = row.get("outcome")
        display_outcome = offer.turn_outcome
        return row.get("status") == "terminal" and (
            outcome == "completed"
            or (outcome in {"failed", "interrupted"} and display_outcome == outcome)
        )
    except Exception:
        return False


def _live_route_matches(source: Any, route: tuple[str, ...]) -> bool:
    # A group LiveSession keeps its first sender; the current immutable row,
    # never that initial source, supplies each admission's sender identity.
    current = _route_source(source, route[-1], route[0])
    return current is not None and current[:3] == route[:3]


def _row_route_matches(row: dict[str, Any], offer: Completion) -> bool:
    try:
        native = row["payload"]["native_text_v1"]
        source = native["source"]
        platform = source["platform"]
        profile = source.get("profile_id") or source.get("profile")
        route = (
            offer.route[0],
            source["chat_id"],
            source.get("thread_id") or "",
            source["user_id"],
            native["event"]["message_id"],
        )
        return (
            platform == "feishu"
            and route == offer.route
            and (not profile or profile == offer.route[0])
            and native["route"] == offer.session_key
        )
    except (KeyError, TypeError, AttributeError):
        return False


def _route_source(source: Any, message_id: str, profile: str) -> tuple[str, ...] | None:
    from types import SimpleNamespace

    return _route(SimpleNamespace(source=source, message_id=message_id), profile)


def _source_platform(source: Any) -> str:
    platform = getattr(source, "platform", None)
    return str(getattr(platform, "value", platform) or "").lower()


def _same_source(
    source: Any, current: Any, *, canonical_message_id: str | None = None
) -> bool:
    """Accept a native dataclass copy, including fields excluded from its __eq__.

    This is only a presentation check inside the verified execute_admission
    frame. The original claim, durable row, epoch and adapter remain mandatory.
    Dynamic HFC display attributes are not native source authority.

    Feishu's rendered hook binds a per-turn ``message_id`` on its copied source;
    the admission snapshot can retain the pre-hook copy with that optional field
    absent.  Only that exact one-sided omission is tolerated, and only when the
    live source is bound to the same canonical event by HFC's turn marker and
    carries the same triggering anchor.
    """
    if source is current:
        return True
    if type(source) is not type(current) or not is_dataclass(source):
        return False
    try:
        declared = fields(source)
        has_anchor = False
        for field in declared:
            if field.name == "message_id":
                has_anchor = True
                continue
            left = getattr(source, field.name)
            right = getattr(current, field.name)
            if type(left) is not type(right) or left != right:
                return False
        if not has_anchor:
            return True
        live_anchor = getattr(source, "message_id", None)
        restored_anchor = getattr(current, "message_id", None)
        if type(live_anchor) is type(restored_anchor) and live_anchor == restored_anchor:
            return True
        canonical = _text(canonical_message_id)
        turn_id = getattr(source, "_hfc_turn_id", None)
        return bool(
            canonical is not None
            and _source_platform(source) == _source_platform(current) == "feishu"
            and restored_anchor is None
            and type(live_anchor) is str
            and live_anchor == canonical
            and type(turn_id) is str
            and turn_id == canonical
        )
    except (AttributeError, TypeError, ValueError):
        return False


def _admission_identity_matches(data: Any, route: tuple[str, ...]) -> bool:
    """Match the native admission user, retaining the old ou_ payload fallback."""
    if not isinstance(data, dict) or len(route) < 4:
        return False
    if "admission_user_id" in data:
        candidate = data.get("admission_user_id")
    else:
        candidate = data.get("sender_open_id")
    return (
        type(candidate) is str
        and _text(candidate) is not None
        and candidate == route[3]
    )


def admission_readiness_reason(values: dict[str, Any]) -> str:
    """Return only a fixed category before the first card is accepted."""
    source = values.get("source")
    event = values.get("event")
    current = getattr(event, "source", None)
    original_user = getattr(source, "user_id", None)
    current_user = getattr(current, "user_id", None)
    if not (
        type(original_user) is str
        and _text(original_user) is not None
        and type(current_user) is str
        and _text(current_user) is not None
        and current_user == original_user
    ):
        return "identity-mismatch"
    # A structured or absent ID cannot form the verified durable route.
    if _text(getattr(event, "message_id", None)) is None:
        return "route-invalid"
    return ""


def admission_identity_ready(values: dict[str, Any]) -> bool:
    """Require a representable route and matching original admission user."""
    return not admission_readiness_reason(values)


def _automation_owner(event: Any, ref: Any, row: Any, key: str | None) -> tuple[str, int] | None:
    """Borrow a native automation claim only when its durable proof agrees."""
    if getattr(event, "internal", None) is not True or not isinstance(row, dict) or key is None:
        return None
    try:
        session_id = getattr(ref, "session_id", None)
        generation = row["generation"]
        envelope = row["payload"]["native_text_v1"]
        automation = envelope["automation"]
        message_id = getattr(event, "message_id", None)
        if (
            _text(session_id) is None
            or type(generation) is not int
            or generation <= 0
            or not isinstance(automation, dict)
            or _text(message_id) is None
            or row["target_session_id"] != session_id
            or row["principal_id"] != "automation:" + key
            or row["request_id"] != message_id
            or envelope["route"] != key
            or envelope["event"]["message_id"] != message_id
            or automation["identity"] != message_id
            or automation["owner"] != session_id
            or envelope["source"].get("message_id") is not None
        ):
            return None
        return session_id, generation
    except (KeyError, TypeError, AttributeError):
        return None


def _authority_profile_matches(
    authority: Any, profile: str, *, persistence_mode: bool = False, store: Any = None
) -> bool:
    from .profile_sources import legacy_profile_identity, profile_from_hermes_home_path
    from .profile_root import ProfileRootUnavailable, native_profile_root

    try:
        authority_value = str(authority.profile_id)
        if Path(authority_value).is_absolute():
            # Absolute claims always bind to their own DB first (#512): the
            # parser must not bypass this proof for .hermes-shaped paths.
            home = Path(authority_value).resolve()
            if persistence_mode:
                if (
                    store is None
                    or Path(store.scope.profile_dir).resolve() != home
                    or store.scope.hermes_home_key != os.path.normcase(str(home))
                ):
                    return False
            else:
                if Path(authority.db.db_path).resolve().parent != home:
                    return False
            # With a verified native root, the name is root-bound: only the
            # root itself (default) or an exact <root>/profiles/<name> child
            # counts. Without the helper, keep the pre-#512 shape rule.
            try:
                root = native_profile_root()
            except ProfileRootUnavailable:
                # Failed inspection refuses the match instead of raising
                # into the native caller (uncaptured RuntimeError would
                # break the original native path).
                return False
            if root is not None:
                authority_profile = profile_from_hermes_home_path(
                    str(home), hermes_root=str(root)
                )
                if authority_profile is None:
                    return False
            else:
                authority_profile = (
                    home.name
                    if home.parent.name == "profiles" and not home.name.startswith(".")
                    else "default"
                )
        else:
            authority_profile = profile_from_hermes_home_path(authority_value)
            if authority_profile is None:
                authority_profile, authority_source = legacy_profile_identity(
                    authority_value, "authority"
                )
                if authority_source.startswith("sanitized_"):
                    return False
        return authority_profile == profile
    except (AttributeError, OSError, RuntimeError, TypeError, ValueError):
        return False


def first_card_guard(values: dict[str, Any], profile: str) -> Callable[[], bool] | None:
    """Borrow the executing claim for one policy query, without a new registry.

    The original frame is required in the producer Task. The returned check is
    short-lived and can recheck the same borrowed owner after policy I/O in a
    worker thread; it never grants a later completion or acknowledgement.
    """
    verified_info = _verified_with_mode()
    if verified_info is None:
        return None
    ingress_mod, _, persistence_mode = verified_info
    claim = _claim_frame(ingress_mod)
    if claim is None:
        return None
    try:
        authority, ref, row = claim["authority"], claim["ref"], claim["row"]
        store_or_db = _authority_store(authority, persistence_mode=persistence_mode)
        if store_or_db is None:
            return None
        event, runner, source = values.get("event"), values.get("self"), values.get("source")
        task = asyncio.current_task()
        if (task is None or event is None or runner is None or source is None
                or claim.get("event") is not event or authority.runner is not runner):
            return None
        route = _route(event, profile)
        key = _text(values.get("session_key")) or _text(values.get("_quick_key"))
        generation = values.get("run_generation")
        if (route is None or key is None or type(generation) is not int
                or generation <= 0 or not isinstance(row, dict)):
            return None
        if _route_source(source, route[-1], profile) != route:
            return None
        internal = getattr(event, "internal", False)
        if internal is True:
            owner = _automation_owner(event, ref, row, key)
            claimed = getattr(event, "_claimed_owner", None)
            if claimed is not None and claimed != owner:
                return None
        elif internal is False:
            owner = getattr(event, "_claimed_owner", None)
        else:
            return None
        if (type(owner) is not tuple or len(owner) != 2 or _text(owner[0]) is None
                or type(owner[1]) is not int or owner[1] <= 0
                or getattr(ref, "session_id", None) != owner[0]
                or row.get("generation") != owner[1]
                or not _authority_profile_matches(
                    authority, profile, persistence_mode=persistence_mode, store=store_or_db
                )):
            return None
        adapter = runner._adapter_for_source(source)
        if (adapter is None or _text(getattr(adapter, "_app_id", None)) is None
                or runner._adapter_for_source(getattr(event, "source", None)) is not adapter):
            return None
        offer = Completion(
            {}, route, weakref.ref(runner), weakref.ref(adapter), weakref.ref(task),
            weakref.ref(event), owner, generation, key, "", "", monotonic() + TTL_SECONDS,
            admission_id=row["admission_id"], authority=weakref.ref(authority),
            epoch=authority.epoch, live=weakref.ref(authority.sessions[owner[0]]),
            app_id=adapter._app_id, instance_id=authority.instance_id,
            authority_profile=authority.profile_id, db=weakref.ref(store_or_db),
            persistence_mode=persistence_mode,
            bound_store=weakref.ref(store_or_db._store) if persistence_mode else None,
            holder=weakref.ref(store_or_db._store._held) if persistence_mode else None,
        )

        def current() -> bool:
            try:
                if (monotonic() >= offer.expires or task.done()
                        or _route(event, profile) != route
                        or _route_source(source, route[-1], profile) != route
                        or runner._adapter_for_source(source) is not adapter
                        or runner._adapter_for_source(getattr(event, "source", None)) is not adapter
                        or not _authority_profile_matches(
                            authority, profile, persistence_mode=persistence_mode, store=store_or_db
                        )
                        or _base_extractor(adapter) is None
                        or not _authority_current(offer, started=True, producer_task=task)):
                    return False
                current_row = _get_admission_row(
                    store_or_db, offer.admission_id, persistence_mode=persistence_mode
                )
                if (not isinstance(current_row, dict)
                        or current_row.get("admission_id") != offer.admission_id
                        or current_row.get("target_session_id") != owner[0]
                        or current_row.get("generation") != owner[1]
                        or current_row.get("owner_epoch") != offer.epoch
                        or current_row.get("status") != "started"
                        or not _row_route_matches(current_row, offer)):
                    return False
                if internal is True:
                    return _automation_owner(event, ref, current_row, key) == owner
                return getattr(event, "_claimed_owner", None) == owner
            except Exception:
                return False

        return current if current() else None
    except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError):
        return None


def _warn_attempt(offer: Completion, reason: str) -> None:
    """One fixed-category observation per admission attempt; never identifiers or text."""
    try:
        if not isinstance(offer, Completion) or offer.diagnostic_emitted:
            return
        offer.diagnostic_emitted = True
        completion_diagnostics.attempt_failed(reason)
    except BaseException:
        pass


def diagnose_attempt(stage: Any, reason: str, *, consume: bool = True) -> None:
    """Report a Base/ACK break only when this stage owns an admission offer.

    ``consume=False`` is for a normal observation (debug output) and does not
    spend the attempt's one fault diagnostic.
    """
    try:
        if not isinstance(stage, dict):
            return
        offer = stage.get("_admission_claim")
        if isinstance(offer, Completion):
            if consume:
                _warn_attempt(offer, reason)
            else:
                completion_diagnostics.attempt_failed(reason)
    except BaseException:
        pass


def _prepare_failed(reason: str) -> Completion | None:
    try:
        completion_diagnostics.prepare_failed(reason)
    except BaseException:
        pass
    return None


def _prepare_authority_reason(offer: Completion) -> str:
    """Classify a rejected live claim without exposing its values."""
    try:
        authority = offer.authority() if offer.authority is not None else None
        live = offer.live() if offer.live is not None else None
        if authority is None or live is None:
            return "authority-owner-stale"
        persistence_mode = bool(getattr(offer, "persistence_mode", False))
        store_or_db = _authority_store(authority, persistence_mode=persistence_mode)
        if (authority.epoch != offer.epoch or authority.instance_id != offer.instance_id
                or store_or_db is None or offer.db is None or store_or_db is not offer.db()
                or (persistence_mode and (
                    offer.bound_store is None or store_or_db._store is not offer.bound_store()
                    or offer.holder is None or store_or_db._store._held is not offer.holder()
                ))
                or not _runtime_epoch_current(
                    store_or_db, offer.epoch, offer.instance_id
                )):
            return "authority-epoch-stale"
        if (authority.retiring or getattr(live, "superseded", False)
                or authority.sessions.get(offer.authority_owner[0]) is not live):
            return "authority-owner-stale"
        row = _get_admission_row(
            store_or_db, offer.admission_id, persistence_mode=persistence_mode
        )
        if isinstance(row, dict):
            if row.get("owner_epoch") != offer.epoch:
                return "authority-epoch-stale"
            if row.get("generation") != offer.authority_owner[1]:
                return "authority-generation-stale"
        if (not _current(offer) or authority.executing.get(offer.authority_owner[0])
                != offer.authority_owner[1]
                or live.event_stream.execution != {
                    "authority_epoch": offer.epoch,
                    "execution_generation": offer.authority_owner[1],
                    "admission_id": offer.admission_id,
                }):
            return "authority-generation-stale"
    except Exception:
        pass
    return "authority-unverified"


def prepare(
    values: dict[str, Any], stage: dict[str, Any], finish: Finish
) -> Completion | None:
    """Bind the existing claim and canonical payload; never infer an execution claim."""
    verified_info = _verified_with_mode()
    if verified_info is None or mode(values) != "handoff":
        return _prepare_failed("source-unverified")
    ingress_mod, _, persistence_mode = verified_info
    claim = _claim_frame(ingress_mod)
    if claim is None:
        return _prepare_failed("claim-frame-missing")
    authority: Any = claim.get("authority")
    ref, row = claim.get("ref"), claim.get("row")
    event, runner, source = (
        values.get("event"),
        values.get("self"),
        values.get("source"),
    )
    if runner is None or authority is None:
        return _prepare_failed("claim-frame-missing")
    payload = stage.get("payload", {})
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
        return _prepare_failed("payload-route-mismatch")
    data = payload.get("data", {})
    profile = data.get("profile_id")
    if str(data.get("profile_source", "")).startswith("sanitized_"):
        return _prepare_failed("profile-source-untrusted")
    route = _route(event, profile)
    generation = values.get("run_generation")
    key = _text(values.get("session_key"))
    owner = getattr(event, "_claimed_owner", None)
    internal = getattr(event, "internal", False)
    if internal is True:
        automation_owner = (
            _automation_owner(event, ref, row, key)
            if claim.get("event") is event else None
        )
        if owner is not None and owner != automation_owner:
            return _prepare_failed("claim-owner-unverified")
        owner = automation_owner
    elif internal is not False:
        return _prepare_failed("claim-owner-unverified")
    physical = _text(getattr(values.get("session_entry"), "session_id", None))
    response = values.get("response")
    if route is None:
        return _prepare_failed("route-invalid")
    if not _same_source(
        source,
        getattr(event, "source", None),
        canonical_message_id=route[-1],
    ):
        return _prepare_failed("source-mismatch")
    if (
        _route_source(source, route[-1], profile) != route
        or payload.get("turn_id") != route[-1]
        or payload.get("chat_id") != route[1]
        or (payload.get("thread_id") or "") != route[2]
    ):
        return _prepare_failed("payload-route-mismatch")
    if type(generation) is not int or generation <= 0:
        return _prepare_failed("run-generation-invalid")
    if (
        type(owner) is not tuple
        or len(owner) != 2
        or _text(owner[0]) is None
        or type(owner[1]) is not int
        or owner[1] <= 0
        or key is None
        or physical is None
        or not isinstance(response, str)
        or claim.get("event") is not event
        or not isinstance(row, dict)
        or getattr(ref, "session_id", None) != owner[0]
        or row.get("generation") != owner[1]
    ):
        return _prepare_failed("claim-owner-unverified")
    if not _admission_identity_matches(data, route):
        return _prepare_failed("identity-mismatch")
    try:
        store_or_db = _authority_store(authority, persistence_mode=persistence_mode)
        if store_or_db is None:
            return _prepare_failed("authority-unverified")
        adapter = runner._adapter_for_source(source)
        if (
            _text(getattr(adapter, "_app_id", None)) is None
            or runner._adapter_for_source(getattr(event, "source", None)) is not adapter
            or _base_extractor(adapter) is None
        ):
            return _prepare_failed("adapter-unverified")
        offer = Completion(
            dict(stage),
            route,
            weakref.ref(runner),
            weakref.ref(adapter),
            weakref.ref(asyncio.current_task()),
            weakref.ref(event),
            owner,
            generation,
            key,
            physical,
            response,
            monotonic() + TTL_SECONDS,
        )
        offer.authority = weakref.ref(authority)
        offer.live = weakref.ref(authority.sessions[owner[0]])
        offer.epoch = authority.epoch
        offer.instance_id = authority.instance_id
        offer.authority_profile = authority.profile_id
        offer.db = weakref.ref(store_or_db)
        offer.persistence_mode = persistence_mode
        if persistence_mode:
            offer.bound_store = weakref.ref(store_or_db._store)
            offer.holder = weakref.ref(store_or_db._store._held)
        offer.admission_id = row["admission_id"]
        offer.app_id = adapter._app_id
        offer.profile_source = data["profile_source"]
        offer.turn_outcome = data.get("turn_outcome")
        if not _authority_profile_matches(
            authority, profile, persistence_mode=persistence_mode, store=store_or_db
        ):
            return _prepare_failed("authority-profile-mismatch")
        if not _row_route_matches(row, offer):
            return _prepare_failed("durable-route-mismatch")
        if not _authority_current(offer, started=True):
            return _prepare_failed(_prepare_authority_reason(offer))
        previous = getattr(event, _ATTR, None)
        if isinstance(previous, Completion):
            previous.abort()
        setattr(event, _ATTR, offer)
        _install(ingress_mod, finish)
        return offer
    except (TypeError, AttributeError, KeyError, ValueError, OSError):
        return _prepare_failed("prepare-exception")


def _abort(offer: Any) -> None:
    try:
        if isinstance(offer, Completion):
            offer.abort()
    except Exception:
        pass


def _trusted_move_code(
    caller: CodeType, settled: CodeType, busy: CodeType | None
) -> bool:
    return caller is settled or (busy is not None and caller is busy)


def _install(ingress: Any, finish: Finish) -> None:
    if (
        getattr(ingress._hand_over_turn_marker, "_hfc_completion_original", None)
        is not None
    ):
        return
    original_handoff, original_move, original_deliver = (
        ingress._hand_over_turn_marker,
        ingress._move_marker,
        ingress.deliver_response,
    )

    @wraps(original_handoff)
    async def handoff(authority: Any, admission_id: str, event: Any) -> Any:
        offer = None
        valid = False
        try:
            offer = getattr(event, _ATTR, None)
            if isinstance(offer, Completion):
                valid = (
                    offer.fresh()
                    and offer.state == "prepared"
                    and offer.source_event() is event
                    and offer.producer() is asyncio.current_task()
                    and offer.runner() is authority.runner
                    and authority.executing.get(offer.authority_owner[0])
                    == offer.authority_owner[1]
                    and admission_id == offer.admission_id
                    and _authority_current(offer, started=True)
                )
        except Exception:
            _abort(offer)
        # The original native function is outside display-error handling. Its
        # return and exception (including cancellation) remain authoritative.
        try:
            result = await original_handoff(authority, admission_id, event)
        except BaseException:
            _abort(offer)
            raise
        try:
            if isinstance(offer, Completion):
                if not valid:
                    offer.abort()
                    return result
                target = getattr(authority, "marker_adopters", {}).get(admission_id)
                delivery = getattr(authority, "waiter_replies", {}).get(admission_id)
                if target is None:
                    target = event
                    delivery = authority.pending_deliveries.get(admission_id)
                if (
                    offer.fresh()
                    and _authority_current(offer, started=True)
                    and isinstance(delivery, tuple)
                    and len(delivery) == 5
                    and delivery[0] is offer.adapter()
                    and delivery[1] is event
                    and delivery[2] == offer.session_key
                    and delivery[3] == offer.native_response
                    and _route(target, offer.route[0]) == offer.route
                ):
                    offer.admission_id = admission_id
                    offer.authority = weakref.ref(authority)
                    offer.target = weakref.ref(target)
                    offer.state = "offered"
                    setattr(target, _ATTR, offer)
                else:
                    offer.abort()
        except Exception:
            _abort(offer)
        return result

    @wraps(original_move)
    def move(source: Any, target: Any) -> Any:
        result = original_move(source, target)
        offer = None
        try:
            offer = getattr(source, _ATTR, None)
            if isinstance(offer, Completion) and offer.state == "offered":
                frame = inspect.currentframe()
                caller = frame.f_back if frame is not None else None
                try:
                    busy_code = next(
                        (
                            v
                            for v in ingress.dispatch_shared_busy.__code__.co_consts
                            if isinstance(v, CodeType) and v.co_name == "observe"
                        ),
                        None,
                    )
                    settled_code = ingress.deliver_settled.__code__
                    trusted = caller is not None and _trusted_move_code(
                        caller.f_code, settled_code, busy_code
                    )
                    if caller is not None and caller.f_code is settled_code:
                        trusted = (
                            trusted
                            and caller.f_locals.get("authority") is offer.authority()
                            and caller.f_locals.get("admission_id")
                            == offer.admission_id
                        )
                finally:
                    del caller, frame
                if (
                    trusted
                    and offer.fresh()
                    and offer.target() is source
                    and _route(target, offer.route[0]) == offer.route
                    and _authority_current(offer, started=False)
                ):
                    setattr(source, _ATTR, None)
                    setattr(target, _ATTR, offer)
                    offer.target = weakref.ref(target)
                else:
                    offer.abort()
        except Exception:
            _abort(offer)
        return result

    @wraps(original_deliver)
    async def deliver(adapter: Any, event: Any, session_key: str, response: Any) -> Any:
        ok = False
        try:
            result = await original_deliver(adapter, event, session_key, response)
            # This only permits display finalization after normal return.
            # It is not a native-send ACK: preserve even an explicit False.
            ok = True
            return result
        finally:
            try:
                if not ok:
                    offer = getattr(event, _ATTR, None)
                    if isinstance(offer, Completion):
                        _warn_attempt(offer, "deliver-native-error")
            except BaseException:
                pass
            try:
                await finish(event, ok)
            except Exception:
                pass
            try:
                _abort(getattr(event, _ATTR, None))
                setattr(event, _ATTR, None)
            except Exception:
                pass

    for wrapper, original in (
        (handoff, original_handoff),
        (move, original_move),
        (deliver, original_deliver),
    ):
        wrapper.__dict__["_hfc_completion_original"] = original
    ingress._hand_over_turn_marker, ingress._move_marker, ingress.deliver_response = (
        handoff,
        move,
        deliver,
    )


def consume_extracted(values: dict[str, Any], profile: str) -> dict[str, Any] | None:
    """Consume only after the real extractor finished; no native ACK is granted here."""
    event = values.get("event")
    offer = getattr(event, _ATTR, None)
    if not isinstance(offer, Completion):
        return None
    reason = ""
    if not offer.fresh():
        reason = "consume-expired"
    elif offer.state != "offered":
        reason = "consume-state-mismatch"
    elif offer.target() is not event:
        reason = "consume-target-mismatch"
    elif _route(event, profile) != offer.route:
        reason = "consume-route-mismatch"
    elif values.get("self") is not offer.adapter():
        reason = "consume-adapter-mismatch"
    elif values.get("session_key") != offer.session_key:
        reason = "consume-session-mismatch"
    elif values.get("pre_extract") != offer.native_response:
        reason = "consume-response-mismatch"
    elif _verified() is None:
        reason = "consume-source-unverified"
    elif not _authority_current(offer, started=False):
        reason = "consume-authority-stale"
    elif not _on_stack(_base_extractor(offer.adapter())):
        reason = "consume-base-seam-unverified"
    if reason:
        _warn_attempt(offer, reason)
        offer.abort()
        setattr(event, _ATTR, None)
        return None
    stage = dict(offer.stage)
    stage["task_id"] = id(asyncio.current_task())
    stage["base_context"] = {
        name: list(values[name]) for name in ("images", "local_files", "media_files")
    }
    stage["_admission_event"] = event
    stage["_admission_text"] = values.get("text_content")
    offer.abort()
    offer.state = "consumed"
    stage["_admission_claim"] = offer
    setattr(event, _ATTR, None)
    return stage


def valid_consumed(stage: dict[str, Any]) -> bool:
    """Recheck after TTS/ledger awaits, before completion submission or suppression."""
    offer = stage.get("_admission_claim")
    event = stage.get("_admission_event")
    return (
        isinstance(offer, Completion)
        and offer.state == "consumed"
        and monotonic() < offer.expires
        and offer.target() is event
        and _route(event, offer.route[0]) == offer.route
        and _verified() is not None
        and _base_extractor(offer.adapter()) is not None
        and _authority_current(offer, started=False)
    )


def _attempt_fingerprint(stage: dict[str, Any], payload: dict[str, Any], values: dict[str, Any]) -> str:
    """Freeze the exact request and Base inputs, without retaining them in logs."""
    selected = {name: values.get(name) for name in (
        "content", "reply_to", "metadata", "obligation_id",
        "images", "local_files", "media_files",
    )}
    value = {
        "stage_payload": stage.get("payload"),
        "base_context": stage.get("base_context"),
        "event_url": stage.get("event_url"),
        "timeout": stage.get("timeout_seconds"),
        "request": payload,
        "base": selected,
    }
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def _offer_referents(offer: Completion) -> tuple[Any, ...]:
    return (
        offer.runner(), offer.adapter(), offer.producer(), offer.source_event(), offer.target(),
        offer.authority() if offer.authority is not None else None,
        offer.live() if offer.live is not None else None,
        offer.db() if offer.db is not None else None,
    )


def _offer_binding(offer: Completion, referents: tuple[Any, ...] | None = None) -> tuple[Any, ...]:
    if referents is None:
        referents = _offer_referents(offer)
    return (
        offer.route, offer.authority_owner, offer.runtime_generation, offer.session_key,
        offer.physical_session, offer.native_response, offer.expires, offer.admission_id,
        offer.epoch, offer.app_id, offer.instance_id, offer.authority_profile,
        offer.profile_source, offer.turn_outcome,
        *(id(value) for value in referents),
    )


@dataclass(repr=False)
class AppliedAttempt:
    """One prevalidated POST may acknowledge only its own native send."""

    stage: dict[str, Any]
    payload: dict[str, Any]
    values: dict[str, Any]
    offer: Completion
    event: Any
    adapter: Any
    task: Any
    binding: tuple[Any, ...]
    fingerprint: str
    referents: tuple[Any, ...]
    spent: bool = False

    def revoke(self) -> None:
        self.spent = True
        self.referents = ()
        if self.offer.state == "consumed":
            self.offer.abort()

    def matches_request(self) -> bool:
        return (
            not self.spent
            and asyncio.current_task() is self.task
            and self.stage.get("_admission_claim") is self.offer
            and self.stage.get("_admission_event") is self.event
            and self.values.get("delivery_adapter") is self.adapter
            and self.offer.state == "consumed"
            and self.offer.adapter() is self.adapter
            and getattr(self.adapter, "_app_id", None) == self.offer.app_id
            and self.offer.target() is self.event
            and _route(self.event, self.offer.route[0]) == self.offer.route
            and _offer_binding(self.offer) == self.binding
            and _attempt_fingerprint(self.stage, self.payload, self.values) == self.fingerprint
        )

    def consume(self, response: Any) -> bool:
        try:
            if (not isinstance(response, dict) or response.get("ok") is not True
                    or response.get("applied") is not True or not self.matches_request()):
                return False
            self.offer.state = "acknowledged"
            return True
        except Exception:
            return False
        finally:
            self.spent = True
            self.referents = ()


def begin_applied_attempt(stage: dict[str, Any], payload: dict[str, Any],
                          values: dict[str, Any], adapter: Any) -> AppliedAttempt | None:
    """Validate the live claim before POST and bind its possible applied ACK."""
    try:
        offer = stage.get("_admission_claim")
        event = stage.get("_admission_event")
        task = asyncio.current_task()
        if (
            not isinstance(offer, Completion)
            or task is None
            or stage.get("task_id") != id(task)
            or offer.adapter() is not adapter
            or values.get("delivery_adapter") is not adapter
            or not valid_consumed(stage)
        ):
            return None
        # Preserve weakly borrowed objects only for this one bounded request.
        # A legitimate producer may otherwise be collected while its ACK is in flight.
        referents = _offer_referents(offer)
        return AppliedAttempt(stage, payload, values, offer, event, adapter, task,
                              _offer_binding(offer, referents),
                              _attempt_fingerprint(stage, payload, values), referents)
    except Exception:
        return None


def unsupported_reason() -> str:
    """Fixed diagnostic categories only; never return filenames or identity values."""
    hashes = {}
    for name in SOURCE_HASHES:
        try:
            filename = getattr(sys.modules.get(name), "__file__", None)
            if not isinstance(filename, str):
                return "unsupported-source"
            path = Path(filename)
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size > 256 * 1024:
                return "unsupported-source"
            hashes[name] = sha256(path.read_bytes()).hexdigest()
        except OSError:
            return "unsupported-source"
    return (
        "unsupported-loaded-topology"
        if hashes in SOURCE_COHORTS
        else "unsupported-source"
    )


def extractor_available(adapter: Any) -> bool:
    return _base_extractor(adapter) is not None
