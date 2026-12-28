"""Exact v1.1.2 source hashes for the private writer and launcher."""
from __future__ import annotations

from ._writer_111 import FAMILY_SOURCES as _FAMILY_111
from ._writer_111 import LAUNCH_SOURCES as _LAUNCH_111

COMMIT = "d8778557d325ba4ad5c7da02ec9717c7e7b72e66"

LAUNCH_SOURCES: dict[str, str] = dict(_LAUNCH_111)
LAUNCH_SOURCES.update({
    "hermes_cli/main.py": "2498dc2563e4a7fb8aa6f3936c8e6774a52488ab706ba66e12bf9469527608bb",
})

FAMILY_SOURCES: dict[str, str] = dict(_FAMILY_111)
FAMILY_SOURCES.update({
    "agent/file_safety.py": "1f9993037daf1738c3cac4cf84a0b106c56707cf68305df9b1de0efc51250f17",
    "agent/skill_utils.py": "b13a21c16a730f8d6dcd6515a94bb5621f88139419c2f5ccd019f84b7c13fef9",
    "hermes_cli/_startup_fast.py": "f03fc8419dfda8947926ccfe95467e405b2f137d31aec51a7ad1deeaa48a7367",
    "hermes_cli/boot_bootstrap.py": "023749c0a263d0c71c1e5e070833199b69863c584321f83f97dc6c2606a6ed90",
    "hermes_cli/config.py": "60bf742b9b53b7861a2d2215744e5a630ce5bd80271ca8b0e92a3ea8290d7472",
    "hermes_cli/config_defaults.py": "31b1d40f627ec914702a3f623ab2df3cc5697fc0b655c26c21cbcc04caef4c6c",
    "hermes_cli/config_version_stamp.py": "b516418b379a2534111fa14fedaa515d89f22e56423e34db37a238dfe23480de",
    "hermes_cli/env_loader.py": "071f2f583dafa783390ceda6eff0c6c36533f2cd7a452847ed8963009151221a",
    "hermes_cli/plugins_activation.py": "243a4ff966bdcec321b86fb70e6100f532b24494a9e6494920ed739419831a9a",
    "hermes_cli/process_identity.py": "ab2e63e6d2de8d392ee845738eb5a019be8dfee3244ff3a139c284c8a17bc706",
    "hermes_cli/profiles.py": "65ba7f51ea74debb6e19f08ad93f0dacdd58329f7ce7b5e8021832cee20476ec",
    "hermes_cli/profiles_remove.py": "808fa506d4a12e10a27eeb0e394216fba64bd3cd3155971b4dfa864037871cd7",
    "hermes_cli/version_info.py": "36ad64251a757ed5588d5d6cd44462faf9f320a719532d163ae2c33edf03008e",
    "hermes_platform/host/facts.py": "1bbf19834884f470c286eaba532c0f6085a80b2d436355c07cc6b8b99790d0ef",
    "hermes_yaml.py": "33b345aaa82cdda5c257d450556ea688ff524fed1dbc2be1885ed0f843631f91",
    "pm/paths.py": "383bfeaeb2ef9a7b66021864b083f26132d738bd0e3fd3c2e430aab4be934678",
    "providers/__init__.py": "74016c5b814ede64be83e136abbe069fe8cbfc1ee41883e5607eff8eaa9c030d",
    "utils/files.py": "72944475b23609b7dad6d9edb20c7913fcd13b2f9415bdabdb6914ad6b32e0f8",
    "hermes_cli/left_core_migration/migrate.py": "1aedd91ca1e9a03948b1f460514c4e04f42942b6b693b0d870d05b103a3f965e",
    "hermes_cli/config_env_refs.py": "57312fc2bf46dc4594fef845db98cb49a68fd7901ade936b552349fd1f242dd3",
    "hermes_cli/config_strict_read.py": "5ec6f583c9f457d6c32147dad026faf1a1eb99352ab316b2825049f987bd8531",
    "hermes_cli/profile_env.py": "86b0016555fe212836000aef816fda230ddaa57d096baa76aa5c36df7bbc9c75",
    "gateway/session_authority.py": "bad0dd53f22f341f46215bdde476b8aadd9cd0d1ffafd2feece69900cd106d7a",
    "hermes_cli/auth_plugin_providers.py": "194b4b65f9dd7065b1b4af59518e15d44154f1bde0d07750c596b24860023ffc",
    "hermes_cli/config_schema.py": "33e90aee4cf3f37e0ba4fa1c11c76ad215f448c0998bd56ff13c4337a1c4ddfc",
    "hermes_cli/release_channels.py": "33241e41367a62762306468dfbce3a0377e1e586f1e6e7795373cba2567a68a1",
    "persistence/core/context.py": "fc8d73656a48e7015e895da83d3f39808248dae4a4a28d9dd90bd25cc7c82d08",
    "persistence/core/health.py": "f6bee755f00ffe2bb41d02753d9ac904465afc796e5461e9f156c88a79050459",
    "persistence/workers/vocabulary.py": "99280063e7714654fe1c95f1e6ee8c1aeb2c16efa1de8fcac4c0c08678e314d5",
    "pm/filesystem.py": "c8e9b307fbde2148683ed65a1c6fcf8ee0db446e3237642dc2aad05f28336c5e",
    "home_retirement.py": "e8efa17112e633d3633db2255599c8b0aa8cbfc705582a4d34d010842d571cc4",
    "pm/plugin_declarations.py": "7d34b3dce0bfcd4a67f347870ffa6bdb72008179b8bc984bc1740dfc9977f207",
})
