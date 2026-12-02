"""Exact v0.23.6 source hashes for the private writer and launcher.

The official tag keeps the v0.23.5 writer file set and config schema 54. The
left-core migration moved from one module to a package, and three former
writer-import tools modules were removed from the enable path.
"""
from __future__ import annotations

from ._writer_0235 import FAMILY_SOURCES as _FAMILY_0235
from ._writer_0235 import LAUNCH_SOURCES as _LAUNCH_0235

COMMIT = "a6d60eda2aa6d0bf59189a79647ca8e35600a141"

_REMOVED = frozenset({
    "hermes_cli/left_core_migration.py",
    "tools/transcription_common.py",
    "tools/tts_command_provider.py",
})

LAUNCH_SOURCES: dict[str, str] = {
    **_LAUNCH_0235,
    "hermes_cli/default_plugins_ensure.py": "f9f86d0f059a2df5f946be08a411c041e72233fdc88ee237270c1be2ae732bac",
    "hermes_cli/main.py": "96e38cb198fab6029f987ba8e628cf088c9338516e79fe2fd42d1aaf927361cc",
    "hermes_cli/main_dashboard.py": "c93fdb5ad5b10bd4d8abfacfbb4ad9f1929734e24e5f5b290784232ba52529ff",
    "hermes_cli/main_resume_args.py": "bf0db1e5fa6cc7a0b0abb2e85476766eccf25f8632f479f71f0ae4746df94abc",
    "hermes_cli/runtime_state.py": "dd938467184e77063d7cba6e78efacf291cf8401a5127c6873326cfe5e4b4768",
    "hermes_platform/resolver/__init__.py": "88b861bd55263fb7dad23eef0414eb1e7b00b7afa71a72c0da7e3921842652f3",
}

FAMILY_SOURCES: dict[str, str] = {
    **{name: digest for name, digest in _FAMILY_0235.items() if name not in _REMOVED},
    "agent/file_safety.py": "373ace4ab7e5530af2dbca1bede2e8b57e1b4e6c91a221af6eb6e5ed493c4d5e",
    "agent/safe_worker_policy.py": "8ba2de2cef3d6877cd944846aae4ffbbb709437d7e842da5c2892c3423f052ae",
    "agent/secret_scope.py": "56c4aab2e9f41ebd4c7a8a8f8f0f6b89541ae1405e8f8434051135cb7baed564",
    "hermes_cli/_subprocess_compat.py": "c413ed0ae1858310a44564733d283e9ead91e6d2b8bc1c4ff883fe6fb7610042",
    "hermes_cli/config.py": "d3f9262f65b836018ae2bdb510da4fbe987a1002b114f9f3687a39c2633a0ba2",
    "hermes_cli/config_backend.py": "88b4152fcedb2d806b10a671d0885370395c342a5dd7b84eaaa21eae068090e6",
    "hermes_cli/config_credential_values.py": "46466c45e04c62a9252a1a01afc379518cdb1855c5dcdc0915d616be927ec7c4",
    "hermes_cli/config_defaults.py": "093ecbfd157845e45384dfb35a8b5a1b7e87bfb0bf6a3b7e8fe90b414ed6ea74",
    "hermes_cli/config_migrations.py": "5e11c086aabf306c14cc9f98e4bba3ae6742bde049f3988eb9cc53ec2aa6e01c",
    "hermes_cli/config_version_stamp.py": "15efece10a79448d20167df351da2f2e905fe66e29cdb90b3f7ad214a6b8e61f",
    "hermes_cli/env_loader.py": "830ed9bd37c63ffcced3e57e0e354318f150289bdb62c4cd9310f12ba64809a1",
    "hermes_cli/left_core_migration/__init__.py": "cbb5ec4d8b890ec41c941225f6248ed3b91c9f2996713ba413bf8f81f5be2eef",
    "hermes_cli/left_core_migration/feature_use.py": "a077d927383216a39115371d3a25c14caffbbbcd03488e1fe15373f5f69659a2",
    "hermes_cli/left_core_migration/hints.py": "9a3e0a5b8e6242e4a3e69ce3220b0b0e952bd48996758d8c2fc37d8d2e1bf5a2",
    "hermes_cli/left_core_migration/homes.py": "881d9d3015a2f8440166742b38f56e021e8b228fc7265cdbb3e420ffc23983a7",
    "hermes_cli/left_core_migration/locks.py": "889b2a9b3f6a79086d28144eec53ed95e1c9654a510a1970fe2cf4ebdeba53c5",
    "hermes_cli/left_core_migration/migrate.py": "082347488a1ce0588424c697ddfe43c0ff4427e2a99ca7ade89d8bc5ce4845eb",
    "hermes_cli/left_core_migration/notices.py": "1fa28ecc41be433705d9c64475f8183e28daabb906603bc2bbbe4c76078188a3",
    "hermes_cli/left_core_migration/platform_use.py": "ae99a03d4a992539ee9d434f60abefb489c01e27b2baf44ba02b71faa7fabc59",
    "hermes_cli/left_core_migration/provider_use.py": "05039490a4c82872316eb393c07e3ce38eee91cca8d6a454c7ac231bf343506e",
    "hermes_cli/left_core_migration/rows.py": "c34fa45c9086b8452e119a78ab4b04ebf933f41a1fb05fc0c95ba13d7e977b0a",
    "hermes_cli/main_dashboard.py": "c93fdb5ad5b10bd4d8abfacfbb4ad9f1929734e24e5f5b290784232ba52529ff",
    "hermes_cli/memory_provider_migration.py": "9fcebf8ab5f6c1cbb7676165bfeadcb69ece97c8c21524d9264f79bb8ea4a6cb",
    "hermes_cli/moa_config.py": "3609d528312629cb8f91fee5e0be0c8d2d40989fcea9577b05bb2612041a7784",
    "hermes_cli/nous_account.py": "ced573c3ea53cf39867ce91117227b30a6e9cf28030d2cf76dea32042f28f510",
    "hermes_cli/nous_subscription.py": "2edd19ad4b1152814ae50b4c51d73faecabf03d410a26668e4b67da799fdd32b",
    "hermes_cli/observability/shared_metrics_disabled.py": "28770823edf801945f45a5080d8e72afecdc5c90696b4ca57176b11004c482f9",
    "hermes_cli/platforms.py": "4c3d6758f6d303045f54b04aa83c21d99ff75d4e2b19e7996b88dbdef82f12a6",
    "hermes_cli/plugins_activation.py": "96ab330e1da6170becb425863fba702783f98995fe640832fa22afb992e99d6c",
    "hermes_cli/plugins_cmd.py": "0d37037bb8b27c7a9c56cf266c3360d185977028b95f81073719ad425050dbfb",
    "hermes_cli/plugins_cmd_install.py": "84aa805a3d595f973d834c286f9c8d0f1dd470f64c6d1d3c03c5c8b5b899dba8",
    "hermes_cli/post_update.py": "e347e44b336ae23ee28a158c7c675b111e4b26543d8d360a8b24e312c80ebbea",
    "hermes_cli/process_identity.py": "920cfc8b03aefe6c0e8c716e5b6529670364d59a93167dd414f8a21a5981bcbd",
    "hermes_cli/profiles.py": "bab381a4d4d207ca36267f48918efb83aebc848db22602219a8353aa68efdfe2",
    "hermes_cli/profiles_run_elsewhere.py": "b852bc84d56bf62e5a15c22564ca776170c88a2addf2d38213d93d85957f4c7f",
    "hermes_cli/route_identity.py": "60ba61debfa4dcd418006a0d7685ddaabfeed9e5fd6a6feeb147d4d6d37a4a73",
    "hermes_cli/secret_prompt.py": "8f311c70d530e4c4698d8c9eb22acf358065526bd9daa21c490ed1153ee3d877",
    "hermes_cli/tools_config.py": "5a43b1f5c2a6e4cc0557559e2c359c3dd2da24e85756e6f5eef23f3de43f0b25",
    "hermes_cli/tools_config_mcp.py": "49a716ea00561b304f89afabb604298897ba3b96ab374a23cc1c93871cc2a87b",
    "hermes_cli/tools_config_post_setup.py": "d7f5369869295b29f6695797d9d65251516668fcde6a3d62f9ea49fb578586bb",
    "hermes_cli/tools_config_providers.py": "d68abaabeeeb1194ae3a4b480fa479acd58e2363f91d1f58fa2574f4773989b7",
    "hermes_cli/toolset_validation.py": "aba56ffe51b03604e771dc68d734282960fd493f9fec6cdfe8b14bbae19f77e4",
    "hermes_cli/version_info.py": "b7d45f5300516bd114d077c255f3677a577d8d3d33093f6c856daabeadd4761d",
    "hermes_constants.py": "5aa8f687fce52589abf832960918d37a318166aa0a5da48bfb671d55dff07ea3",
    "hermes_scope.py": "1e41d57490200e87d887b0e522c04b9ad591f6ac0d42cec5d0e3a15fd75f99d0",
    "pm/environments.py": "25d4761a0b0d41e6222cbb56ac672ac2bc1493341dd6271ce8a3f50d775eac3c",
    "pm/plugin_eviction.py": "029c933cfc1bf99e8cddf4dedf3d8097cf4018a6f6c322e2a908ad5b86285e90",
    "pm/plugins_state.py": "6da3ea4af7d3662ccfe1bd91aa11b84053a7ed4ebe7a39f57d9580e76c5eecea",
    "pm/publication.py": "92d67a69d0e6122eb0a7a0ae95baeb4fea18249814c3d7fb20aab4931bd7b413",
    "pm/workspace.py": "a8c700a1bcccd8487ecd2f885c3959cd974243b36930e41a426297ae4996ecac",
    "providers/__init__.py": "eb358c00fbf4c6b5deebeb07bd8aead3d654f48df964833bb864397e9cae2f04",
    "providers/base.py": "8b969bd29368ebb7a1d7ad08cdeb27d70e59a1d9fdc9c09f66c215e36df08e14",
    "toolsets.py": "dbee0f2e69ffce9b73b3ae7a930b56d52cc5f81b96ba7ca923701ec7c1abe913",
    "utils/__init__.py": "9b031ea8af99aa5a6a722651f56d7801a01d0fe582009d367b3fa55681caa13d",
    "utils/files.py": "21e9e93a6e5a4961e61effefab028f17f5e025f1c85e3727c9428fa9609b7551",
}
