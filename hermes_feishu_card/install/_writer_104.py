"""Exact v1.0.4 source hashes for the private writer and launcher."""
from __future__ import annotations

from ._writer_103 import FAMILY_SOURCES as _FAMILY_103
from ._writer_103 import LAUNCH_SOURCES as _LAUNCH_103

COMMIT = "3158e0779add50282a6fa69e16e4eb2a26a9a623"

LAUNCH_SOURCES: dict[str, str] = dict(_LAUNCH_103)
LAUNCH_SOURCES.update({
    "hermes_cli/default_plugins_ensure.py": "b0d6ef850a2fec216587eff005d6437f37ec46b24e84c9db4a8c1348cdb64336",
    "hermes_cli/main.py": "8c90ca0f742ec4062c904d31bc12dd92695fa821f8ecc1e00c5d8b6152ede9f4",
})

FAMILY_SOURCES: dict[str, str] = dict(_FAMILY_103)
FAMILY_SOURCES.update({
    "agent/auxiliary_unavailable.py": "b7cf0a48a207c7ecc65f8bbb9dda59972f4e0d00bcde5b8f2e646798acb8a161",
    "agent/credential_persistence.py": "380f51afe1cdf9f27f78335d49072cfd81620478ff8cd06433d7610c238cea67",
    "agent/deadline.py": "f99e77bd663dd773e3c98b87d26f74b780ca38eb3099ce32cfbc8fc2012264e8",
    "agent/secret_scope.py": "c0b30c06a133481e6b5e07bdcb15b638f5f8e7cd4390471ef3a083a9c9957088",
    "gateway/session_authority.py": "2ad2568a1dd0f627cda888949729eabb8de31d4d110d5700d54e1ef23cc27531",
    "hermes_cli/_subprocess_compat.py": "ffd9e996d168e1cf539da91fd5f762a8766df4e319b7ee842276bc22eb2abfc5",
    "hermes_cli/auth.py": "f7e0eec8ed54162da76355eed8b2a6d993e3e4f588e43525a179c122a54482f2",
    "hermes_cli/auth_codex.py": "8908a243e9d58ac2adb4750f90ef2e5d01d4a59b9d39bbd8f270db8b5171507b",
    "hermes_cli/auth_constants.py": "946d1d3e42b1044f4edca1a60838759b89acc68a3206ff934ef09fb36e17678d",
    "hermes_cli/auth_declared_providers.py": "63d52fa724cf820e5bafb56115840e981bfbd44ecdb8fddce24c68b59231c858",
    "hermes_cli/auth_device_flow.py": "0513cb0780f043f7774b00c67522afa75160890f5fd4a9d760b7325a6bcde48a",
    "hermes_cli/auth_error_copy.py": "33db04c1db3a0177df4a68591e6b7d9f5bfb4fbe476869542e669fbf2e3b29ff",
    "hermes_cli/auth_minimax.py": "ec9ef14a0b356759fb1b71366ea9ed6033c544272d43a3add0c9d3f7c118b101",
    "hermes_cli/auth_model_picker.py": "b67bfbd952c6986b253a40926cdcbabf648c2aa92aa784f06fe54b77701a9dbe",
    "hermes_cli/auth_nous.py": "02e53941ac4724924d3da2532e85ab5a780782fe54b5958af729dd8375cecead",
    "hermes_cli/auth_oauth_grants.py": "49c19b089d97499ed0bc7560cd0246d49af95e71304f27010bf174370a0ea4f9",
    "hermes_cli/auth_openrouter.py": "75e2258bd2113fdfc5b4daff114190cd52a80bbdbc0c0085b1031c0d37e665ab",
    "hermes_cli/auth_plugin_providers.py": "9801bea02788bed66f1ccebe364a5f9bd572c82adac123b195185505d9340f1f",
    "hermes_cli/auth_qwen.py": "191cc0ff766d79ab746554720b4238b8289d0153ae1890bd9b545b474dc722e8",
    "hermes_cli/auth_store_paths.py": "cf2b10ebde6e7fdd8843283b70cd264a399c1b2a5f7c18b0e0e0280552ed7a47",
    "hermes_cli/auth_store_read.py": "226cd7943c930f3f31fb96ef15ea59c33b6b7385cd82026636051ddcb300f45b",
    "hermes_cli/auth_xai.py": "16b53f907370136cc569b5696a15ded6a81dfb103ceac82106213ed6339da884",
    "hermes_cli/auth_zai_kimi.py": "31c13a5c5da5edef8e18b01fb2dd9d16be5ecff40be289089322357a79d1b76d",
    "hermes_cli/config.py": "f661e0a5f79e8d6bd5f0d8b2ec4ddfbf284be7ae448659c54e4c44e40dc79384",
    "hermes_cli/config_backend.py": "174e3bd824a9e8832ee5e2cb895a65f92c60dfda47883c45ed07dc0f33d2b71b",
    "hermes_cli/config_backups.py": "9d750cc89427567bebbafb5912d980306ef9b45dd3966a720f3d2656e21d360e",
    "hermes_cli/config_defaults.py": "6dcabc3c23037b4aa69ac03fdca581fb935ecdf4d7f49575a40137b9674df677",
    "hermes_cli/config_defaults_voice.py": "0b00a5442de3e56ce06ec6ed3a9cd755bf5c636dfaf85ebcb8d640a9c93d5246",
    "hermes_cli/config_home.py": "b9dba3840902b5339649311949a5232011545eaf106e35bdfeab0e8dd23fd666",
    "hermes_cli/config_migrations.py": "13cd9c4ce4c771e3884b38424b50e3b8f337dd52ffb20c7ca3e87161492595f0",
    "hermes_cli/config_migrations_browser.py": "197d92636950bc897c68e04bf731d986cd2f1323f21483843abada1241c7838b",
    "hermes_cli/config_read_errors.py": "d256631e4ce91c4e0a39a0e6521e8f2245920154ac9338850765cac08112cf7c",
    "hermes_cli/config_env_refs.py": "0063f443b690cde7fcbf4f6450bd95ec17fa2da59bfecef19e55cc0000208b12",
    "hermes_cli/config_schema.py": "3aff23e970bba74e520ade21aacb6a850227b9c4471172d3ec2c246a3b91e317",
    "hermes_cli/config_store.py": "d03c2ccb6646db43ae0aaa6a154d33c44461846903b3321aa7b9369d4414e242",
    "hermes_cli/config_strict_read.py": "b2ebe8690dc03eac9dc05879fc5b804617772fdae10362fa9e23db0288f15883",
    "hermes_cli/guest_handoff.py": "ad167f0a8394a5bad8cbc138691303505168c30cef926ff73adbb42d2c0ca1f9",
    "hermes_cli/home_layout.py": "739f094c43c1311878a7e1573ea043ff81ba0d48186c8b712c02082b239c7ed7",
    "hermes_cli/left_core_migration/__init__.py": "cdd1e9a1479c35f59d979fca0ea0eae5179c95d2da8a459883533c4aafe0b11b",
    "hermes_cli/left_core_migration/notices.py": "ffb3a5b0c6fb258d94e0dd33240bf12ddc2c7b9339e71f37101b37c933906cb6",
    "hermes_cli/managed_scope.py": "0f34db88f88605153a1a38c5d758c8253e540a7a29656ead1544f8aae16384d7",
    "hermes_cli/nous_account.py": "4585185834c138bd236945da8dce99e240fdc6d23f815461a318aa2ed3a59158",
    "hermes_cli/nous_subscription.py": "862bf84b635e23a99f21ac51d20fef3785dc758ec15842ec76e7a2e3249bb20b",
    "hermes_cli/oauth_callback_page.py": "c522ae4a2852a540c88c8e7278be30fad2f0b2186bbbdb8815df478eadc3ca3b",
    "hermes_cli/observability/shared_metrics_disabled.py": "6d8660f00d7b829414d0c20d8f8ec4edf56d4cc6ce50417638150ea5b645d795",
    "hermes_cli/plugins_auto_update.py": "b6dd626d1c74e9de0c8804b04a790e4a00b9c77f0b498c43f907868371fade72",
    "hermes_cli/plugins_cmd.py": "afd3ee9710eb5b9b1a416ca02f8840ce4a03788bff781629db84ae42a54892cb",
    "hermes_cli/profile_env.py": "9481d9af651af5f8e464ab8c060d94f3816ad756b43088176db091cd7c3665d0",
    "hermes_cli/release_channels.py": "e6684f8a24348e450c6ac61524625e4b86bd9d24fe08883379ac21898dbc2936",
    "hermes_cli/tools_config_providers.py": "49f946240b23b7b16c8fdc94ad1ad6ca22beca55ec591275d805d808dcca5af8",
    "hermes_cli/update_channel.py": "43b12b64fb3c26592349633ad22b7c0bfea87d444eb593ba1b16116cbf0bd30c",
    "hermes_constants.py": "afdbf22f61c17504b6b70c10412dc0f2e732539e23d786a1d7a925719c17c134",
    "hermes_time.py": "489fa9d1ec3dcd5b62357602ed08e2ab7396ab7df613a9e28404dd6b8ffad100",
    "pm/extras.py": "24f449e1a9ec7f464326872569e55d622936b205ae0caa450a143a1d02645ba0",
    "providers/__init__.py": "f01a237ddbf3da99e287834eca1e9f8ba049772e8c43be6238a1ee9988df47da",
    "providers/base.py": "151c6ce817c6c222453fd2ef9d503affabcd90543df3843a16408ea11cb7ef7a",
    "tools/managed_tool_gateway.py": "ece822c9374a2ff538e66348dd01c8a2114c6e247bcbd44bd48043bf2182fe12",
    "utils/files.py": "60cf6c04a73d11509fedb38e2604b6bf646e4b2f42e3dc004ded5ca9e0248b15",
})
