"""Exact Hermes v1.0.0 hashes for the private writer and launcher.

v1.0.0 keeps the v0.23.6 enable file set while updating the files whose
config, plugin and bootstrap paths changed. Unknown sources still refuse.
"""
from __future__ import annotations

from ._writer_0236 import FAMILY_SOURCES as _FAMILY_0236
from ._writer_0236 import LAUNCH_SOURCES as _LAUNCH_0236

COMMIT = "2e0157dd930767521e3f9ed1a7f61a7b59a0576d"

_FAMILY_CHANGES: dict[str, str] = {
    'agent/file_safety.py': '395f6229d89ff6713311b6b6342780c12694513c178f8e5d25ef61022d3af91a',
    'agent/i18n.py': 'a23592720642b24cfa95f35e122bb30238ba8a4b4e3067950feb06701df4d708',
    'agent/secret_scope.py': '3778e610a5021336ad215a380fc6afa78d48e8643847eb5c33d9d14c955f8565',
    'agent/skill_utils.py': '8c32d5754b28bef0dc059d495079bb190f61805cb5a064b4193d7c75f81bfcd5',
    'hermes_cli/_startup_fast.py': '824e05d42cba5865d3d58558a85fbc177f5b17887ad5e629f7d9c73e657d533a',
    'hermes_cli/_subprocess_compat.py': '2ea6c651467b0062f1b392b73560cdc924fbd2f606fddec6843f325916d69ca7',
    'hermes_cli/archive_safe.py': '5e8f9272d8d03a0ee816e16257a2265abfc177a1d8b107d1e80f1504c66a8501',
    'hermes_cli/boot_bootstrap.py': '0d94f903e2850dacd5c7f14b9bb10b64d38835fc9dd31d1b3d2e0bc7e4dc547a',
    'hermes_cli/config.py': '47750b51d043f9b9cc068e5ebe7101026d1e53da336b5d406f8413fb87f18e2a',
    'hermes_cli/config_backend.py': '563329be567f0001c68ddde288d9bc53374828e99ba683c524ee2a5e2574ecee',
    'hermes_cli/config_defaults.py': '780a7ffb0f0ee89b2460268e1268dbbc482c391c427215bac2dcaaa7df318673',
    'hermes_cli/config_env_refs.py': '063db8f4fd3316a4f55aa18bb4b33ee986cc9fe55a9a7612f610c32e85b5c924',
    'hermes_cli/config_migrations.py': '4b8c34294e62f8c3a503e3039eadb8baf72ccd1569ef25af6f428993460a5d8d',
    'hermes_cli/config_providers.py': 'e02bb815037c6256c90068f513f9bd5c9585fffd59c12effbd37e580493f57f2',
    'hermes_cli/config_worker_save.py': 'bc5f5b7c0b7b675da8d66e1c30b048c8ad58e55c3e620e6884d0b0e079273d64',
    'hermes_cli/env_loader.py': '7a96cdc539837f98d2d9cabd5ebf605f849e9355650b4eaa1145f13370b14ba4',
    'hermes_cli/home_data_layout.py': 'c16ddc6d32288a9f4d927c865a26722cbead0974a66372ed365561b295eae79d',
    'hermes_cli/left_core_migration/migrate.py': 'cd3bafb6b47283a48f6ae8f6771f10f557e5e8e19108c8f74ec4ece9c3ff3ffc',
    'hermes_cli/left_core_migration/provider_use.py': '4f74b31813e3d955d4424e7dd9a0394ca0a0ad849d5c4ef423eb82ecef91b738',
    'hermes_cli/left_core_migration/rows.py': 'c8ff704fba0816813aa40dff8256c2e6c0c4033e3b9bd19bdaf600a947a9ce26',
    'hermes_cli/main_dashboard.py': '8d7ac82f3b4077331c2006660556a75003c5c95ec852d7e20588124dd53895d3',
    'hermes_cli/managed_scope.py': '5c33ddc82211b0951ff03747a9741f22d04006a13d562c07d962dad1ccfb3cf1',
    'hermes_cli/plugins_activation.py': '6361abef947bd3dd4ec0284077d948523b974b1e2c141c52e586285aed11e417',
    'hermes_cli/plugins_cmd.py': '66d1a6cb651eb87913a625a39d148023a2b9196a9089cca58ec20e69aee77331',
    'hermes_cli/plugins_cmd_install.py': '001cbac0d02b3e5bb834ec42313450ef1ff610e4de49d886eba3acbe1784f579',
    'hermes_cli/plugins_cmd_remove.py': '1a32a38f71f4317bf588ab2071671cbba72a7bcaa6d28b462fd08c4eb9a259b2',
    'hermes_cli/plugins_cmd_update.py': '5faf66d13fbbd522f7a5d67444b71198c37f3e13b2566307ba4125aa5138740e',
    'hermes_cli/process_identity.py': '10e73235dbe8d3f711cf00ef53e7eb4f0c1c11c7caccbd0fecfb3d85ef690ed0',
    'hermes_cli/profiles.py': '7c46facd5214d8b37ea64d12a2cf78b084970b11d91066fd064cd78dffd5a161',
    'hermes_cli/profiles_config.py': '704e2823bd69afe2d7f9bd7cc5778e0518e0ab916f3954e98e9bc3b1540d7b33',
    'hermes_cli/profiles_remove.py': '79bb8d5eac02eb7e74cb16d5f29fc5cddf92e27e3b5a5e250da3432751da2d5b',
    'hermes_cli/tools_config.py': '51ad9282311511234701bc7a2df8eaa2cb6f18ffc465ff72c83c7cfbf8327422',
    'hermes_cli/tools_config_cua.py': 'ad5f86d7b48642219728141ae5dd652427ecd307622d3d3560adce5fde84eac3',
    'hermes_cli/tools_config_mcp.py': '18fd9a147bd9991b8b45a847cc6c7c5f95fa8e7957fa8f5221ce18286cd6a84d',
    'hermes_cli/tools_config_providers.py': '5a93aa8692c9455ea9d8d13488b9437dfadbbd6f44299b115080cfd297908591',
    'hermes_constants.py': '45a62823f40b22f22c194618e893c547b1c72cbe93c28388d27c9b9743c45350',
    'hermes_scope.py': '0f4443d9757021448658d64838a0a8477ba64a72a40269b6e24221250fc15806',
    'hermes_yaml.py': '36ac194b91b16598c35c3ae607d0b7004a0dd47c66ffbe3e18e9239c6ef9eedd',
    'pm/environments.py': '57a7aa7d84b34dc783abe1967632fbaca938fdbea3140c70f8d8c652f91623d8',
    'pm/plugin_eviction.py': '09b8e3f8d139ddfd7bd2f66037f8a1887cea252499412692d89adefbb661d387',
    'pm/workspace.py': '0f8aa2e300d28be3ad9f3c7c5631548a8fd19e9df6b3c44c5588ce6a67637aeb',
    'providers/__init__.py': '490333996eb266878f48ce98b6b98985d942fbed4194dc4bf50be9107e2a57b9',
    'providers/base.py': '07a96dd061f73973aaf6d5fa712d2c5e8527a2cea1781c066bf1912fc0dc3364',
    'tools/tool_backend_helpers.py': 'c5214c92cbd4031b90d005709a05f09bb5c705aa1c7663ddce3adbb52fd37173',
    'utils/env.py': '0b240e037dc77e8d0e7ca1152b4af5c4bc026494ec40351c5948024a1f4fca88',
    'utils/files.py': 'a1636cc120ffaf86b1fcb809e3736ee89fe16e20cdddd3744b0c7908dc374a0f',
}
_LAUNCH_CHANGES: dict[str, str] = {
    'gateway/lifecycle_ledger.py': 'fd5e81c227681719b7ae5b50e68916579edd20769a0ed3505d35347eae656e04',
    'hermes_cli/default_plugins_ensure.py': '552ae1c1f7f49e59539457215390c6b3820273f1ae8f7337ec1ac4c0c808fb43',
    'hermes_cli/main.py': 'c519451ec4ac8237289799b4ff21f233adf17117bcd85598ef5adf3649dfe0af',
    'hermes_cli/main_dashboard.py': '8d7ac82f3b4077331c2006660556a75003c5c95ec852d7e20588124dd53895d3',
    'hermes_cli/runtime_state.py': '586f18e2b93ea605d4a6dfa5536b4c5714584574a16f0d746c8c9e23c891b9bb',
}

FAMILY_SOURCES: dict[str, str] = {**_FAMILY_0236, **_FAMILY_CHANGES}
LAUNCH_SOURCES: dict[str, str] = {**_LAUNCH_0236, **_LAUNCH_CHANGES}
