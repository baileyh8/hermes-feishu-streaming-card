"""Exact v1.0.3 source hashes for the private writer and launcher.

The official tag keeps the writer file set and config schema 58. Every
whole-file digest is recomputed from the pinned v1.0.3 commit; the launch
contract is re-verified before the official enable command runs.
"""
from __future__ import annotations

from ._writer_0236 import FAMILY_SOURCES as _FAMILY_0236
from ._writer_0236 import LAUNCH_SOURCES as _LAUNCH_0236

COMMIT = "0d1146454c1f98757ec420f14ab480c29dc8367e"

LAUNCH_SOURCES: dict[str, str] = {
    **{name: _digest for name, _digest in _LAUNCH_0236.items()},
}

LAUNCH_SOURCES.update({
    "gateway/lifecycle_ledger.py": "fd5e81c227681719b7ae5b50e68916579edd20769a0ed3505d35347eae656e04",
    "hermes_cli/default_plugins_ensure.py": "488ac24a542f789f27e7c1a62756efe4766ab1d5f0b6d07ac2829b966bd2a6ff",
    "hermes_cli/main.py": "f2e6cfa74592e97b9ca668c13b8280194bc58647e75ed70b3efcb958b8c85c8c",
    "hermes_cli/main_container.py": "50c4d18d85c4ab1fe45930de5cb9f78cbbecf87c067e5efaa41f268b636621de",
    "hermes_cli/main_dashboard.py": "523ce5d782eb9a1a4ba5f5142f3d1188661a9d505e2e65661b9c7e20546f1317",
    "hermes_cli/runtime_state.py": "86860fdc8e97763d2253af1a4eca57fb270de00c74fd10c7b11ccba931a7d8f1",
})

FAMILY_SOURCES: dict[str, str] = {
    **{name: _digest for name, _digest in _FAMILY_0236.items()},
}

FAMILY_SOURCES.update({
    "agent/file_safety.py": "57cea6fef67d835693f37f81f0da8ac0f77bf8af9ced5a0038ffedb841c210ec",
    "agent/i18n.py": "a23592720642b24cfa95f35e122bb30238ba8a4b4e3067950feb06701df4d708",
    "agent/secret_scope.py": "22e8babaab649da78404eadc36f2eb209693568fdca27ad3baee134cd237218d",
    "agent/skill_utils.py": "3d6c51f791fd97c4ccc327609af3cacff5c0917e31d8508d52cec0eb21d6cdd7",
    "hermes_cli/_startup_fast.py": "5c794b3273216777b9c8705eb8adad3f35d50b697c756c6ca3d4bec6f3676cbd",
    "hermes_cli/_subprocess_compat.py": "8d4549e683b3a5ed1053ba14f18d34ebe086c1d0f34cefa23230c59b7734c7ed",
    "hermes_cli/archive_safe.py": "6aa76cf6b110b1162ca69975ec2faf3d751ca04d392db67389ad4e0f4fff11e0",
    "hermes_cli/boot_bootstrap.py": "0d94f903e2850dacd5c7f14b9bb10b64d38835fc9dd31d1b3d2e0bc7e4dc547a",
    "hermes_cli/config.py": "7cf70f432df07a776094216f7e90dc2ece2f0eb3b7c403a51134977f52b50be1",
    "hermes_cli/config_backend.py": "59c6efc182db9cec84503ef5feac9a203e5c0a64227fad3dfa45a0798bc2e100",
    "hermes_cli/config_backups.py": "87dd0cb38adc24b2702a3e8bfda390a96e7e14c97e02f0f8b8b16849886c5c30",
    "hermes_cli/config_defaults.py": "a71123e15c18b25a5f58f548f4b69ed60874a38d76d266e33a434e8311ffcc61",
    "hermes_cli/config_defaults_voice.py": "52382fc9e96abcc9f5534f0643dbac493b26e8b57729a8d375a8b190e3fb982f",
    "hermes_cli/config_env_refs.py": "74c5fef4022c24fe2219bcf7349db43a7464a48c717db21aad3fd1dd035cafd4",
    "hermes_cli/config_migrations.py": "65a61243e7dc48701d80eb3a389f7268a94e7b4006ec64c9328703e59b8e098e",
    "hermes_cli/config_migrations_browser.py": "a39664cf78a338c10432e920d991c77dbbf8f6d71fec51a51e15e3345dcf5876",
    "hermes_cli/config_providers.py": "5d372513be1c15205d61b5efd94345281339585856eb5d2b2e9ec91cce1c2be5",
    "hermes_cli/config_strict_read.py": "4741141d815eec0a4ad539c83a0b83ff9c51c382e4ab62f469971f20ae239ce2",
    "hermes_cli/config_read_errors.py": "91025e479f8432a216b50e4732c3e1fa89505db45a2208eb604b00e664d1a823",
    "hermes_cli/config_set_scalars.py": "f8a7b52b70eaef07acb3ebc59d3083ddff05dabd4fe15d8c5bcd33582d308f61",
    "hermes_cli/config_version_stamp.py": "c1eb1ab9294a651a970030b44bd840b4de3eb24890183fd9474da030e47d38e7",
    "hermes_cli/config_worker_save.py": "bc5f5b7c0b7b675da8d66e1c30b048c8ad58e55c3e620e6884d0b0e079273d64",
    "hermes_cli/dotenv_parser.py": "8dfd9a325a845ed852092a5e1c2fab44d8139088ae4de61ce2e798795534a571",
    "hermes_cli/env_loader.py": "dbca9b2c5003928f776e19eab504674f184909dff2232b7b86ffd3f17b661828",
    "hermes_cli/home_data_layout.py": "cd64d13c807029960f30d2e99dc5106fa96f4665a26cab5e01391d31f9d7df40",
    "hermes_cli/left_core_migration/migrate.py": "c9b7482b9937e266886a8f34624b7747ac170bacddd93ba2d06cf14ebddd7c1c",
    "hermes_cli/left_core_migration/notices.py": "8b4439a3dfea704ee631dd6a0a38ae8586a136db4862732c5b329be58ca1c575",
    "hermes_cli/left_core_migration/platform_use.py": "7a9ce537f88a6be6015a1d824c6313cb8ed1c60b3ba47301f278d6c4710ae655",
    "hermes_cli/left_core_migration/provider_use.py": "4f74b31813e3d955d4424e7dd9a0394ca0a0ad849d5c4ef423eb82ecef91b738",
    "hermes_cli/left_core_migration/rows.py": "c8ff704fba0816813aa40dff8256c2e6c0c4033e3b9bd19bdaf600a947a9ce26",
    "hermes_cli/main_dashboard.py": "523ce5d782eb9a1a4ba5f5142f3d1188661a9d505e2e65661b9c7e20546f1317",
    "hermes_cli/managed_scope.py": "110d1e432159bf58c51e08d4fc6081284ebea8401e603f9841e88914da5eb1d2",
    "hermes_cli/nous_account.py": "a59f5f25010b997831514ac6318bd7d9f2db24fe2dda057877b69cbad07b77ca",
    "hermes_cli/plugin_capabilities.py": "3a2c22f9ff6b17c88ccdba0524093f369b055ad51150ae713d641d98c4ed7ebf",
    "hermes_cli/plugins_activation.py": "c2df1413be0549187246c186ebc9cf26e38af57e79fcd02f0ecce263e78c2e0b",
    "hermes_cli/plugins_auto_update.py": "a8ac8ce282a4b76ee3b07701c8af604ce7a177d0d63c38e857b00e5be2ce49e6",
    "hermes_cli/plugins_cmd.py": "35d3a195f863779468716d0d66cc41ef5889f8363695f2dc564b1d711c46f54a",
    "hermes_cli/plugins_cmd_git.py": "bb718e10d235f02502efc3809e336af5bffc417df6cb3016309e7b344aff0155",
    "hermes_cli/plugins_cmd_install.py": "35e44142003b4dacf5704d6e85aada26ae84551f27aeb7401d9a2311d4248090",
    "hermes_cli/plugins_cmd_listing.py": "e24d825ca600884bbd88b0bc63ae6ba2db2b94109e502811493c94c3331c8f5c",
    "hermes_cli/plugins_cmd_remove.py": "1a32a38f71f4317bf588ab2071671cbba72a7bcaa6d28b462fd08c4eb9a259b2",
    "hermes_cli/plugins_cmd_update.py": "126fdb38b4f1a7c4cdca6de61859f432f345e4df5a6aa8d569703b03be2daa32",
    "hermes_cli/post_update.py": "3a02c4cf8a221ae1d36ae5d141f8550cce0d91285458ad14961429771b41f5ee",
    "hermes_cli/process_identity.py": "10e73235dbe8d3f711cf00ef53e7eb4f0c1c11c7caccbd0fecfb3d85ef690ed0",
    "hermes_cli/profile_env.py": "73020fdf9279ce77b6af1dbc93b6b124316caa7117b4d87505624f242a2bc7da",
    "hermes_cli/profile_identity.py": "da00aa230d489cd192bee95ec11e968a0c78b2e37f29cae380ae760de69d00f9",
    "hermes_cli/profiles.py": "5fcc87837b3f385d3b4ce691ac4ed2dc806ed6adcb6afc1f002e855dd72c0bee",
    "hermes_cli/profiles_config.py": "59d249933bc93e65a6588b03ec3447f572301b8fb57a42f1629c7581065b9669",
    "hermes_cli/profiles_remove.py": "3fada376a5cffb013e648208112acf57206aa24fe7af4ee8d92933806ab9dd9a",
    "hermes_cli/profiles_run_elsewhere.py": "bec7a11b648daa70ea2a58361586807ab554585627b1585060577869f1592244",
    "hermes_cli/route_identity.py": "4b4991873b02e9a986b518e0e173764adebe84d182d1316e56855da69385bd14",
    "hermes_cli/terminal_env.py": "5a4a3ce89793de90d35a8b67a4003a5776f4a7cacadb9627bfe5fdf5bdf29528",
    "hermes_cli/tools_config.py": "a09174004d449ccc86aee76b11a906ab4428c0660a02b9931ee84433525a0e15",
    "hermes_cli/tools_config_cua.py": "ad5f86d7b48642219728141ae5dd652427ecd307622d3d3560adce5fde84eac3",
    "hermes_cli/tools_config_mcp.py": "7c9f0cfb1b0e8d3f23e27376322cf7e8250fd6c0abfef71d3c0adf247cc38d1c",
    "hermes_cli/tools_config_post_setup.py": "c2def7a00c383b13d98540b9ded480cb7bc2fb472633e6680cf08d6b397dbc8f",
    "hermes_cli/tools_config_providers.py": "30ca5751b87a68d71b05d0e35ea273710091a079cb0e19010097ddafcfa8823c",
    "hermes_cli/version_info.py": "cf9153bf1b94a761640fd20eef6050afec78c1aa5efe0453a47537adc386e816",
    "hermes_constants.py": "e0fbe71b115b995c6bc9f7dbbac004438a1bccd86d3be6a8a7120567ef5a615e",
    "hermes_platform/host/__init__.py": "978c336047ea21ff2c06a23c2f3b24f84b448cff216b516f87895f700186454d",
    "hermes_platform/host/facts.py": "e34ec9ce346262e7b58bc4f847fbcc94bfa43b4da68294f355d0b4b74336d116",
    "hermes_platform/host/runtime.py": "cad7e8ce67fec8a9c898e695d5457f973b02501e5166f2f0a7dad6d1940c2b83",
    "hermes_scope.py": "0f4443d9757021448658d64838a0a8477ba64a72a40269b6e24221250fc15806",
    "hermes_yaml.py": "8dc63642ee5ba39a4650ce8fa6e11e993385e583dc12947387f9e59987724981",
    "pm/__init__.py": "4935f39e7aeac690bb55d59f3954f38d28afcebed8d87b1071c380320d8e6f78",
    "pm/environments.py": "00cd40e8b12ff02d4a7ae2cd626620aebd07856389df794d332729ecac519945",
    "pm/plugin_eviction.py": "14da98cb254cb6b2bcd05b39431c1dd437d15bcfc2d65c007886d82e969d6d84",
    "pm/plugins_state.py": "1d90db3f783cb4e5e7eeed545b946921a80f5a5043c7351f5409cd309fa0ae24",
    "pm/publication.py": "dd05eb410221e83a6bdddcbeff98b413d99d18ee7eef066e732392276667c7cf",
    "pm/workspace.py": "c7bba58b30feef3bfd35f612eefc37ff3714290cb7121f8c8472ed6caa36bc35",
    "providers/__init__.py": "52c3f03097f95684f5a4168b3a3cf7733ddf6ed0dae00ef7a829465356b99e2c",
    "providers/base.py": "9c083ec3e19ea501bec932a8d84960214c8e6f0b1061e9bd9406fa3e49a080a5",
    "tools/tool_backend_helpers.py": "467a06a7e405b565d14d539c51928c7168107b269e02b03da2c190bfeb64d77b",
    "utils/env.py": "0b240e037dc77e8d0e7ca1152b4af5c4bc026494ec40351c5948024a1f4fca88",
    "utils/files.py": "1c5c31a1b2ddd8d60d699aa6e1cab9ff3ab49665f0f1907645171276fb8c26b6",
})
