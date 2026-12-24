"""Exact v1.1.0 source hashes for the private writer and launcher."""
from __future__ import annotations

from ._writer_108 import FAMILY_SOURCES as _FAMILY_108
from ._writer_108 import LAUNCH_SOURCES as _LAUNCH_108

COMMIT = "064c0c9df2d1df27a813b5978bcd11fd757dcb2d"

LAUNCH_SOURCES: dict[str, str] = dict(_LAUNCH_108)
LAUNCH_SOURCES.update({
    "hermes_cli/main.py": "cba24f3349e614642d26e0bc86b12372e42225d27dfdbaf80077ee9f1eccfee3",
    "hermes_cli/main_dashboard.py": "01daef30f141e47b3d169eb4a74c3047409b610bdab088efc549d6071f545821",
    "gateway/lifecycle_ledger.py": "553e5981369f8a4c92ff0e3807864e215287832e3b4bcaddcea8fa68e1ef5ea1",
})

FAMILY_SOURCES: dict[str, str] = dict(_FAMILY_108)
FAMILY_SOURCES.update({
    "agent/skill_utils.py": "e016aa51449140f68dd6be50386e66d5c742007fbc4e4c40b648cb6ddae1af1f",
    "hermes_cli/_subprocess_compat.py": "a61106bc9a7e91e18bbf01d75fc560ea94ccfa26881b3f7f8efbb129ee47f2cc",
    "hermes_cli/config.py": "f078ef880c99db5cbce12baed191a7e683a16940000d92204fc510213a859088",
    "hermes_cli/config_defaults.py": "1efb8327aca4f2c1e46ee046dd4be02ad96cc78dfd961a79888d7041d9dbc834",
    "hermes_cli/config_defaults_voice.py": "4f4a3df124afb8d192754544b70d90f85a8248f6717fcb000acbe9866cc7803a",
    "hermes_cli/config_migrations.py": "f73a68faa7203e4a22c5f27313837daeb16ded96e79114d97c4445b5d9b04446",
    "hermes_cli/config_worker_save.py": "1b3c0f24010dec866b4750e481d26b5d5867f6269d8cfed8218c136964d2e050",
    "hermes_cli/env_loader.py": "59904c516cea8d486d723c5633a73e36350463455d0da11fc8728e9b4abd43ea",
    "hermes_cli/main_dashboard.py": "01daef30f141e47b3d169eb4a74c3047409b610bdab088efc549d6071f545821",
    "hermes_cli/plugin_capabilities.py": "3a06c8b6c5df94cb3d549887f854ec82f3828016771c136b18e077d04c736a69",
    "hermes_cli/plugins_auto_update.py": "7b0fed780fa78ce1b8af823cb80523939088e7f3a89eba0aeed3719a171835c4",
    "hermes_cli/plugins_cmd.py": "7037323814ab253a37cebe4e256929d52fde5f46dc7e77ff937817f4f0e7e398",
    "hermes_cli/plugins_cmd_install.py": "8917a630c562b76c285385d2588878f52daaf0e8c528130dff45ee74a17826c8",
    "hermes_cli/plugins_cmd_listing.py": "be5b19f78c3fd868e934ef9481eb88937693310201cc4180d8ffcb7202018c08",
    "hermes_cli/plugins_cmd_remove.py": "a707a784c1b8cf02d81cf3d3d5af9653d4086e7bbe656ed3dafc37c2e7bd1332",
    "hermes_cli/plugins_cmd_toggle.py": "c03535811d544f36917a0f78a69ddc540a7157ae30510fa52b4492dc028c4a4a",
    "hermes_cli/plugins_cmd_update.py": "9cbbd91b043285ad48af1886680591fb30923b231931a7d0979026712ad9c6d2",
    "hermes_cli/process_identity.py": "637c18deaaa5b3bb4aab87c9dcd372ece4b2be953844566ca9e71b0927c23273",
    "hermes_cli/profiles.py": "e463b77cee1b73501203c7afcfe82d058415f3b4d1410269ec17bf2df97a6c72",
    "hermes_cli/profiles_run_elsewhere.py": "a8302e79b636adf8aacacc12cd4184babb5e1c90b1a08201d12e88ce603ba3fb",
    "hermes_cli/tools_config.py": "d77491911ff762c8f35dea8b7bafcc1d4c16adf5aaa3907efabbc47bebbcc6ef",
    "providers/__init__.py": "e2a3977add13687e3d55de21ff8a0b2c0c865fc0dbc3cb5bcad228a27b4887db",
    "providers/base.py": "7d0b231772db37a5ca9061a980fb538419d0de80c475e5a19634fe8da64882f4",
    "tools/managed_tool_gateway.py": "a9bc01e614ca9787708235484450c3f2cdca2fac4f15cc5375b7b8f8b586dcfe",
    "utils/files.py": "e5821fd95dccd94423f042c307cdeaa3cefc8f29b431fedd329bd5448dec57b7",
    "gateway/session_authority.py": "23379fce53f2efa497d30a3a45ec9b83fb9ed6043aa72e5e4c87556465497f6b",
    "hermes_cli/auth.py": "39eeac93d18ac9885b48b125abdc7f60f85ee28bdc2963c6b8dec68bf9cf34fd",
    "hermes_cli/auth_codex.py": "094e0aff9fb7a289cbd493c136765e0baaaf9aeb03da50572c2c4da8e1b20bf6",
    "hermes_cli/auth_constants.py": "3abeb67b40473a65b4734c80d1dacd7d0b0240612bd87f8c5577a837b31a3e3d",
    "hermes_cli/auth_device_flow.py": "8a8425cd8c4725cb52d81d96f031a351bf22e5079a07430dce503ec4da25672f",
    "hermes_cli/auth_minimax.py": "e277b4ca712a6fcc9f9c84cc3162ef8f650064945f5e2852fc7ac7057b6545d7",
    "hermes_cli/auth_xai.py": "f7472e19fab5837703298a5b50dc42739efb136c5d3f0c171b4d196056b172c0",
    "hermes_cli/config_store.py": "547c7d12e88aece3e9e5e9df57aa25ccd170a3312c5acc0429f91a61c0919a45",
    "pm/extras.py": "ab988d27e3da78f1d754a6350b5a70398272f7ededdefde2830217301fca0e21",
    "persistence/core/aio.py": "1f38c9e5ccf025ef908aa40bc7b9c59ab1833e12ef2cc3261fc947c94a19ada9",
    "storage_errors.py": "a1e68cd74eeaa6e2175fa6befe9c58dae3880e2121380b185f41f8a3969c96e0",
    "persistence/core/answering.py": "8a532bba0ede19f6c84a486f1e52bcbd7d51575eb787eb5a5f9bab026125ff43",
})
