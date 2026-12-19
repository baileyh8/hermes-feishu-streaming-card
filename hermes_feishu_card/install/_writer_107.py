"""Exact v1.0.7 source hashes for the private writer and launcher."""
from __future__ import annotations

from ._writer_104 import FAMILY_SOURCES as _FAMILY_104
from ._writer_104 import LAUNCH_SOURCES as _LAUNCH_104

COMMIT = "364f6582025d4c9c85690e1030924699f175b02d"

LAUNCH_SOURCES: dict[str, str] = dict(_LAUNCH_104)
LAUNCH_SOURCES.update({
    "hermes_cli/main.py": "d6b016ca6b02fcfc29760018388f5df3f074a8cad751d9b3f952e93f3738de45",
    "hermes_cli/runtime_state.py": "de347a39ea6a07ca7d6784a5fa453e8369a3427e7c7a5dc8bdfc41188201552b",
})

FAMILY_SOURCES: dict[str, str] = dict(_FAMILY_104)
FAMILY_SOURCES.update({
    "agent/file_safety.py": "586d0f2f19c91c26dc7cef6ab85ea5e96b75ae23a7b8b7b333d571298838668e",
    "agent/skill_utils.py": "66cb697e8d3558fb1d15c79d149a9e18a24258afd4e082ed8330c7d72a14ce91",
    "gateway/session_authority.py": "c0a23e2ede27ff41b6343489a8689f49317a08ae9111fcb4ba0fdcb5271b93db",
    "hermes_cli/_subprocess_compat.py": "1ac579851cabfdeda3d0edf82103b605bf41d0a64d8fd6df84d04ebd80b3052e",
    "hermes_cli/auth.py": "6f183f9a990b09691bb7e5d5432a2d88f3ab853a775cf16bd16c2350d3410dd5",
    "hermes_cli/auth_codex.py": "67d2e26f33b3cbeab19cd970119a7fc5d95f914ba98fce5f2fb0abf156aa1768",
    "hermes_cli/auth_nous.py": "b0200b53f39e37d946148c0bbbcb5c1b808a63276e3fb99f12fa93942efc7e37",
    "hermes_cli/auth_oauth_grants.py": "5fd9e1473b2945f4a9f93e95ce2f8c3197d37f69bd2b57afcec33567ca43d647",
    "hermes_cli/config.py": "434094fb5ec2b3de3e140015c7be92f9c4143997359787a381a876f0f9f15850",
    "hermes_cli/config_backend.py": "efe1a6a185d5d1d1a31c3fba73cf8a649583164ec232c81bd26ec4ca31d2bb8c",
    "hermes_cli/config_defaults.py": "98ef70c0afddcfd592e769502d226a1dc3a9765e4e70ded7e2ee3ae1df357792",
    "hermes_cli/config_migrations.py": "02b6084d0e625bf085e4ce0cc42be5ea3e959607be48de46afae5dde5a3802e2",
    "hermes_cli/config_migrations_browser.py": "485c2d8b0b8ba9645433d4f3a30ee594ba631e125aa4e26b3b181088726ce218",
    "hermes_cli/config_providers.py": "2d9d383791b69bf27082951c1e510a25834f6f5a34f4e6ef1dcd1e6214413de3",
    "hermes_cli/config_store.py": "1e4ee035d40747e51abdfd43fd2ac000b719ef70629bd9d5b9f5690ea5ba6d6a",
    "hermes_cli/config_version_stamp.py": "9beee47e53768078dc1158ab510e256a4f0470cfecd099592e0bd63335844a43",
    "hermes_cli/env_loader.py": "6e5ea842667004a5a9f0f21a4546a42bb15577b44c8e39db0f34aa3e64f69a87",
    "hermes_cli/guest_handoff.py": "37c049527c872194f0df117ffd7b18a1abab78ee2fbf52fa6b7e92680ee63b75",
    "hermes_cli/home_layout.py": "525b6a424f789eebed9fc40f08ab457fbb7129232d25dafd2f10b5339592db18",
    "hermes_cli/left_core_migration/migrate.py": "d4677c813d2c186b6970dabc504a76f69794154a7b567dd140775ecf1b5e25c2",
    "hermes_cli/managed_scope.py": "b4aa0e8d38f71cf6a02500f991d017e4b9a0afe3e95b64e834b96c6bcedceaee",
    "hermes_cli/memory_provider_migration.py": "4284d2a2210c45e0bfd56f4fe162624d14faf80427b985bc2a6cb699fc1f6ed7",
    "hermes_cli/moa_config.py": "e737d86ae89113473c312f9647d04cd2f17a660530ccffe2bfd521c15593a213",
    "hermes_cli/plugins_cmd_install.py": "ab48144d54eb34cd0271368f97007ba75aacf513ed395fdd05a5abe8800be299",
    "hermes_cli/profiles.py": "66a4eefb62cb865bac979934f8c9ea058266147969eadf6db4047bf8924ed27f",
    "hermes_cli/terminal_env.py": "ba404620450b91d6265f4cc04e381da9c4f2dbe109cb6ca5316c1b3f3a8637c1",
    "hermes_cli/tools_config.py": "e17c5d4169ffa7a37745ca2cb2491f6b5da4c0308e4c24e82069f5d527e238df",
    "hermes_cli/tools_config_post_setup.py": "b8f322112cb6eff8784abea03c09562686873066fba9341bd2cdb485880df063",
    "hermes_cli/tools_config_providers.py": "17343a9686eb149b468751285e1a8e05c283a30c959d3a8a8d4e82753e40f9e0",
    "hermes_cli/version_info.py": "0ced1089e12bbf1fab2ead57b17906befb8e9bc0d9b4d9b99943e5fbf7f3cbab",
    "hermes_constants.py": "0c54fd6f4bd90bd5fb734f6bd20f94b7b72c2f1e2343e15d2372141d622e596f",
    "hermes_scope.py": "f4b6dbc73668f0740d134ed461c82e86f4e316828df3a3f9e6a5ca4483223059",
    "pm/plugin_eviction.py": "c3ecdb18852c897a4a48395b34a59ff05f0b401d2dc5ddc350e07b8b5cc5b6cf",
    "pm/publication.py": "3119b5b9a3f930eea8233734f22c776ff2ef819de7eac05c2c28ed7704e7da31",
    "providers/base.py": "a2729d96d34f4bc382a47b9c1c6973fec7729b60cae04fc1937a2992f6fc1735",
})
