"""Exact v0.23.5 source hashes for the private writer and launcher.

The official tag keeps the v0.23.4 writer file set and config schema 54.
The launch contract includes the additional sources loaded by the
official ``plugins enable`` command on this tag.
"""
from __future__ import annotations

from ._writer_0234 import FAMILY_SOURCES as _FAMILY_0234
from ._writer_0234 import LAUNCH_SOURCES as _LAUNCH_0234

COMMIT = "a428f5344f777ccafe389c79d5b09384abef1437"


LAUNCH_SOURCES: dict[str, str] = {
    **_LAUNCH_0234,
    "gateway/lifecycle_ledger.py": "cb2c938c7c61668c2a0d89ba67aa43fbce34169f7b8af0a60d436de1a0abb769",
    "gateway/memory_status.py": "ff3305a84947b019418e948d9f8e38e6b471af7e660dc7df7eaed05ddb219690",
    "hermes_cli/default_plugins_ensure.py": "47e9127fdd0ce4fa82a4e0c56699ea84bba772beb0d498f8a43fc0b3bf4bad9f",
    "hermes_cli/main.py": "89b443a578c40e7f365e22c320af2acda549807b94b8738ce278aac2b8bfaee1",
    "hermes_cli/main_container.py": "3951d9595b4fc52be796801fa1d4fb1d1cfe87485a44d0c6c229e15aa5d89200",
    "hermes_cli/main_dashboard.py": "96494bdce9882023879f2e554b133f84a490fd7680c851a01923d9731b63a54b",
    "hermes_cli/runtime_state.py": "3437c7604595cf7362aa54a9477e48eca0115f7685f4c80251f8a0896feecadf",
    "hermes_cli/terminal_notify.py": "9bb12eaa343843f222cf02bbae4867da05e2e2e7987340701c3e4a6873b9dbd3",
    "hermes_platform/resolver/__init__.py": "e9d9feda0b283a4ac0b5df790401516866781814a7fd86b065ccf4b755b51aba",
    "hermes_platform/resolver/base.py": "828bf9d8ea4faabb60562e139d4206197200471cdaf3090828c0b6d0070dce7e",
    "hermes_platform/resolver/core.py": "f733ac433c1e4135308d641dd5b9d9ef83b8894f64335e9edaadbeacfa1bfeac",
    "hermes_platform/resolver/git.py": "8f5fdfb9a67616ffab767a39c809162f2ce2a52d2f660a5c4b18f19a5faab1da",
}

FAMILY_SOURCES: dict[str, str] = {
    **_FAMILY_0234,
    "agent/secret_scope.py": "6dee58a02152de57f3b1147906fe8f80ec1612f5d8bda6b79fa6f439adcf4431",
    "hermes_cli/_subprocess_compat.py": "f5989d4320237a4d5e51d9398b30daf1a59ca6ec6c6ed6bc4bb648a772a17925",
    "hermes_cli/archive_safe.py": "3a11f4b18252003868c56afa3e5d0484062f398387ad4988dabec7a6d17a96b8",
    "hermes_cli/boot_bootstrap.py": "3d19233e1191672165bbadc1046e1adb0dd29d669ddefd82e131524ac2bedbe4",
    "hermes_cli/config.py": "abcf0f8fa19592eef8f9362867068b3b42ef37fd39506b150d107fa401826be1",
    "hermes_cli/config_defaults.py": "04cb39d183800d72e770cd260189edb85fa066a713de7154599d8fbbfa3562db",
    "hermes_cli/env_loader.py": "51d58a15be519730bce675b471fe540cde0263e423893eccc05fa3fe1ecf04e6",
    "hermes_cli/home_data_layout.py": "48df6c5b594356a1cd407c670ba2a289df190f3c52d98a36a39dbb99e80d0058",
    "hermes_cli/left_core_migration.py": "40627f084c0784d9f3e48c616a4fccdc9fc31b62a415ff35538e95065f5baa54",
    "hermes_cli/main_dashboard.py": "96494bdce9882023879f2e554b133f84a490fd7680c851a01923d9731b63a54b",
    "hermes_cli/memory_provider_migration.py": "26a8ab7f633a0c8678e9aa631a9fd10afc148da4fde2f7a06e7241f411678ad6",
    "hermes_cli/plugin_capabilities.py": "1e1d6435b34ead9521df4765fadce9017b930149098225b59e6109016ff27c26",
    "hermes_cli/plugins_admission.py": "dab5e07ff353cdd5ac12be8dbc835157c53716f1241cd4bbef3afcf1f38a8c45",
    "hermes_cli/plugins_cmd.py": "14bdb9fbe62d8451158945d8e1c36423eed12038ce61498aec9d1230ed334e76",
    "hermes_cli/plugins_cmd_install.py": "229b15eb7a34a478db833b7fc983b1ecbe80b74e39371c17985b575e25420cbb",
    "hermes_cli/plugins_cmd_toggle.py": "c66a306a12e6c6fc723482cf016ef1c5b835baf6a90213cd2ccb3b78ea3dc6cd",
    "hermes_cli/profiles.py": "eb3fe610730cf7f3ed524c24accfcac6cd1ad881a2fc51a69557ae82ece810d8",
    "hermes_cli/version_info.py": "62d9b3ab8c9026dab3f12e20ba20c7ac5c185bca5db925859c18c851e7d01078",
    "hermes_constants.py": "5039f39aa6519dcb8920ece46c996a2338041c3118d489abd46cccc2292ee318",
    "hermes_platform/__init__.py": "2f0cc23f7debda3353e608daca86fe7aafb02d8477f7bb840094db9ef4cd30f1",
    "pm/environments.py": "f25e57355f07e700ad4c89478d27f7b7f17638925ddf0eb7de78aefea33cc995",
    "pm/plugin_eviction.py": "d50ee7f9bd1413727665f1a7d7d7f6f6d5ab6c5d4765a7eb02c32a984763cc41",
    "pm/publication.py": "aaea5b42d7ed1edeca27b39fa3e57699845c118f852fb1edbd034cfc2ab3541f",
    "pm/workspace.py": "6814870635c567ffb17cc952e08a6908721a7b6e65b9dfba452c129176379672",
    "providers/base.py": "f6422dbf985ddb65a860e9f1779fdf208b9ecd7d4be59641adeb5780fc0fe252",
}
